"""Async OpenDota client with disk cache, rate limiting and retries."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://api.opendota.com/api"
H = 3600
TTL_HERO_STATS = 24 * H
TTL_CONSTANTS = 24 * H
TTL_MATCHUPS = 24 * H
TTL_EXPLORER = 24 * H
TTL_PLAYER = 6 * H


class OpenDotaError(Exception):
    """Any OpenDota failure (network, HTTP status, bad payload)."""


class OpenDotaClient:
    def __init__(
        self,
        cache_dir: str | Path = "./cache",
        api_key: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        min_interval: float = 1.1,
        max_retries: int = 3,
        backoff_base: float = 1.0,
        sleep=asyncio.sleep,
        timeout: float = 20.0,
    ):
        self.cache_dir = Path(cache_dir)
        self.api_key = api_key
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._last_request = 0.0
        self._client = httpx.AsyncClient(transport=transport, timeout=timeout)

    async def aclose(self) -> None:
        await self._client.aclose()

    # ---- cache -------------------------------------------------------
    def _cache_path(self, method: str, url: str, params: dict | None) -> Path:
        raw = json.dumps([method, url, sorted((params or {}).items())], default=str)
        return self.cache_dir / (hashlib.sha256(raw.encode()).hexdigest() + ".json")

    def _cache_read(self, path: Path, ttl: float) -> tuple[bool, Any]:
        try:
            blob = json.loads(path.read_text("utf-8"))
            if time.time() - blob["ts"] <= ttl:
                return True, blob["data"]
        except (OSError, ValueError, KeyError):
            pass
        return False, None

    def _cache_write(self, path: Path, data: Any, path_tag: str = "") -> None:
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"ts": time.time(), "path": path_tag, "data": data}), "utf-8")
        except OSError as e:  # cache is best effort
            log.warning("cache write failed: %s", e)

    def invalidate_player(self, account_id: int) -> int:
        """Drop every cached entry for /players/{id}[/...]; returns number removed."""
        base = f"/players/{int(account_id)}"
        removed = 0
        for f in self.cache_dir.glob("*.json") if self.cache_dir.exists() else []:
            try:
                tag = json.loads(f.read_text("utf-8")).get("path", "")
                if tag == base or tag.startswith(base + "/"):
                    f.unlink()
                    removed += 1
            except (OSError, ValueError):
                continue
        return removed

    # ---- http --------------------------------------------------------
    async def _send(self, method: str, url: str, params: dict, timeout: float | None) -> httpx.Response:
        """One rate-limited request attempt."""
        async with self._lock:  # only spaces request *start* times
            wait = self._last_request + self.min_interval - time.monotonic()
            if wait > 0:
                await self._sleep(wait)
            self._last_request = time.monotonic()
        return await self._client.request(method, url, params=params, timeout=timeout)

    async def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        ttl: float = 0,
        force_refresh: bool = False,
        timeout: float | None = None,
    ) -> Any:
        url = BASE_URL + path
        cache_path = self._cache_path(method, url, params)
        use_cache = method == "GET" and ttl > 0
        if use_cache and not force_refresh:
            hit, data = self._cache_read(cache_path, ttl)
            if hit:
                return data
        send_params = dict(params or {})
        if self.api_key:
            send_params["api_key"] = self.api_key
        last_err = "unknown error"
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._send(method, url, send_params, timeout)
            except httpx.HTTPError as e:
                last_err = f"network error: {type(e).__name__}"
            else:
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_err = f"HTTP {resp.status_code}"
                    retry_after = resp.headers.get("Retry-After", "")
                    if attempt < self.max_retries:
                        delay = float(retry_after) if retry_after.isdigit() else self.backoff_base * 2**attempt
                        await self._sleep(delay)
                    continue
                if resp.status_code >= 400:
                    raise OpenDotaError(f"OpenDota returned HTTP {resp.status_code} for {path}")
                try:
                    data = resp.json()
                except ValueError as e:
                    raise OpenDotaError(f"OpenDota returned invalid JSON for {path}") from e
                if use_cache:
                    self._cache_write(cache_path, data, path)
                return data
            if attempt < self.max_retries:
                await self._sleep(self.backoff_base * 2**attempt)
        raise OpenDotaError(f"OpenDota unavailable ({last_err}) for {path}")

    # ---- endpoints ---------------------------------------------------
    async def hero_stats(self, force_refresh: bool = False) -> list[dict]:
        return await self._request("GET", "/heroStats", ttl=TTL_HERO_STATS, force_refresh=force_refresh)

    async def hero_matchups(self, hero_id: int, force_refresh: bool = False) -> list[dict]:
        """Rows {hero_id, games_played, wins}: `wins` are wins of `hero_id` (path) vs that opponent."""
        return await self._request(
            "GET", f"/heroes/{int(hero_id)}/matchups", ttl=TTL_MATCHUPS, force_refresh=force_refresh
        )

    async def patches(self, force_refresh: bool = False) -> list[dict]:
        return await self._request("GET", "/constants/patch", ttl=TTL_CONSTANTS, force_refresh=force_refresh)

    async def current_patch(self) -> str | None:
        rows = await self.patches()
        return rows[-1].get("name") if rows else None

    async def explorer(self, sql: str, force_refresh: bool = False) -> list[dict]:
        """Run a SQL query; errors/timeouts are treated as 'no data' (empty list)."""
        try:
            data = await self._request(
                "GET", "/explorer", params={"sql": sql}, ttl=TTL_EXPLORER,
                force_refresh=force_refresh, timeout=60.0,
            )
        except OpenDotaError as e:
            log.warning("explorer failed: %s", e)
            return []
        if not isinstance(data, dict) or data.get("err"):
            return []
        return data.get("rows") or []

    async def player(self, account_id: int, force_refresh: bool = False) -> dict:
        return await self._request("GET", f"/players/{int(account_id)}", ttl=TTL_PLAYER, force_refresh=force_refresh)

    async def player_heroes(
        self,
        account_id: int,
        lane_role: int | None = None,
        date: int | None = None,
        force_refresh: bool = False,
    ) -> list[dict]:
        params: dict[str, Any] = {}
        if lane_role:
            params["lane_role"] = int(lane_role)
        if date:
            params["date"] = int(date)
        return await self._request(
            "GET", f"/players/{int(account_id)}/heroes", params=params, ttl=TTL_PLAYER, force_refresh=force_refresh
        )

    async def refresh_player(self, account_id: int) -> Any:
        return await self._request("POST", f"/players/{int(account_id)}/refresh")
