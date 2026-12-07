"""Orchestration: parse -> fetch data from OpenDota -> score."""
from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field

from .config import Config
from .heroes import HeroIndex, Match
from .opendota import OpenDotaClient, OpenDotaError
from .parsing import parse_draft
from .picks import PlayerData, Recommendation, recommend
from .storage import Storage

log = logging.getLogger(__name__)

MAX_ENEMIES, MAX_ALLIES = 5, 4
PATCH_RE = re.compile(r"^\d+\.\d+[a-z]?$")

SYNERGY_SQL = (
    "SELECT pm2.hero_id AS hero_id, count(*) AS games, "
    "sum(CASE WHEN (pm1.player_slot < 128) = m.radiant_win THEN 1 ELSE 0 END) AS wins "
    "FROM matches m JOIN match_patch mp ON mp.match_id = m.match_id "
    "JOIN player_matches pm1 ON pm1.match_id = m.match_id "
    "JOIN player_matches pm2 ON pm2.match_id = m.match_id "
    "AND (pm1.player_slot < 128) = (pm2.player_slot < 128) AND pm2.hero_id <> pm1.hero_id "
    "WHERE pm1.hero_id = {hero} AND mp.patch = '{patch}' GROUP BY pm2.hero_id"
)


def build_synergy_sql(hero_id: int, patch: str) -> str:
    if not PATCH_RE.match(patch):
        raise ValueError(f"bad patch string: {patch!r}")
    return SYNERGY_SQL.format(hero=int(hero_id), patch=patch)


@dataclass
class DraftResult:
    enemies: list[Match]
    allies: list[Match]
    unknown: list[str]
    position: int
    rec: Recommendation | None
    notes: list[str] = field(default_factory=list)


def resolve_account(cfg: Config, storage: Storage, user_id: int) -> int | None:
    return storage.get(user_id).get("account_id") or cfg.account_id


async def load_player_data(client: OpenDotaClient, account_id: int, position: int, force: bool = False) -> PlayerData:
    lane = position if position in (1, 2, 3) else None
    all_rows = await client.player_heroes(account_id, lane, force_refresh=force)
    recent_rows = await client.player_heroes(account_id, lane, date=180, force_refresh=force)
    data = PlayerData.from_api(all_rows, recent_rows)
    if lane and not any(g >= 3 for g, _ in data.all_time.values()):
        # lane data too thin (lane_role needs parsed matches): fall back to all roles
        data = PlayerData.from_api(
            await client.player_heroes(account_id, None, force_refresh=force),
            await client.player_heroes(account_id, None, date=180, force_refresh=force),
        )
    return data


async def run_draft(client: OpenDotaClient, cfg: Config, storage: Storage, user_id: int, text: str) -> DraftResult:
    parsed = parse_draft(text)
    stats = await client.hero_stats()
    index = HeroIndex(stats)
    enemies, unk_e = index.resolve_many(parsed.enemies)
    allies, unk_a = index.resolve_many(parsed.allies)
    notes: list[str] = []
    if len(enemies) > MAX_ENEMIES:
        notes.append(f"Only the first {MAX_ENEMIES} enemies are used.")
        enemies = enemies[:MAX_ENEMIES]
    if len(allies) > MAX_ALLIES:
        notes.append(f"Only the first {MAX_ALLIES} allies are used.")
        allies = allies[:MAX_ALLIES]
    position = parsed.position or storage.get(user_id).get("position") or 2
    result = DraftResult(enemies, allies, unk_e + unk_a, position, None, notes)
    if not enemies and not allies:
        return result

    async def safe(coro, what):
        try:
            return await coro
        except OpenDotaError as e:
            log.warning("%s failed: %s", what, e)
            notes.append(f"{what} unavailable.")
            return None

    # matchups (concurrent, rate-limited inside the client)
    m_results = await asyncio.gather(*(client.hero_matchups(m.hero.id) for m in enemies), return_exceptions=True)
    matchups = {}
    for m, rows in zip(enemies, m_results):
        if isinstance(rows, OpenDotaError):
            log.warning("matchups for %s failed: %s", m.hero.name, rows)
            notes.append(f"Counter data for {m.hero.name} unavailable (skipped).")
        elif isinstance(rows, BaseException):
            raise rows
        else:
            matchups[m.hero.id] = rows

    # synergy from pro matches in the current patch (optional)
    synergy: dict[int, list[dict]] = {}
    if allies:
        patches = await safe(client.patches(), "Patch info")
        patch = patches[-1].get("name") if patches else None
        if patch and PATCH_RE.match(str(patch)):
            rows = await asyncio.gather(*(client.explorer(build_synergy_sql(m.hero.id, patch)) for m in allies))
            synergy = {m.hero.id: r for m, r in zip(allies, rows)}
            if not any(synergy.values()):
                notes.append("No pro-match synergy data for this patch.")

    # personal data
    player = None
    rank_tier = None
    account = resolve_account(cfg, storage, user_id)
    if account:
        profile = await safe(client.player(account), "Player profile")
        rank_tier = (profile or {}).get("rank_tier")
        player = await safe(load_player_data(client, account, position), "Personal stats")
    else:
        notes.append("No account id set: use /setid to get personal picks.")

    result.rec = recommend(
        stats, [m.hero.id for m in allies], [m.hero.id for m in enemies], position, matchups,
        synergy, player, rank_tier, cfg.main_heroes,
    )
    return result
