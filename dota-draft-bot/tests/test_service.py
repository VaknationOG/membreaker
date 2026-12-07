import json

import httpx

from conftest import make_stats
from draftbot.bot import format_result
from draftbot.config import Config
from draftbot.opendota import OpenDotaClient
from draftbot.service import run_draft
from draftbot.storage import Storage


async def test_run_draft_end_to_end(tmp_path):
    stats = make_stats()

    def handler(req: httpx.Request):
        path = req.url.path
        if path.endswith("/heroStats"):
            return httpx.Response(200, json=stats)
        if path.endswith("/constants/patch"):
            return httpx.Response(200, json=[{"name": "7.34", "id": 1}, {"name": "7.35", "id": 2}])
        if path.endswith("/heroes/14/matchups"):
            return httpx.Response(200, json=[{"hero_id": 17, "games_played": 1000, "wins": 400}])
        if path.endswith("/explorer"):
            return httpx.Response(200, json={"rows": [{"hero_id": 113, "games": "50", "wins": "35"}]})
        if "/players/" in path and path.endswith("/heroes"):
            return httpx.Response(200, json=[{"hero_id": "113", "games": 20, "win": 12}])
        if "/players/" in path:
            return httpx.Response(200, json={"rank_tier": 52})
        return httpx.Response(404)

    async def nosleep(_):
        pass

    client = OpenDotaClient(tmp_path / "c", transport=httpx.MockTransport(handler), min_interval=0, sleep=nosleep)
    storage = Storage(tmp_path / "u.json")
    storage.set(1, position=2, account_id=42)
    cfg = Config("tok", main_heroes=["Arc Warden"], cache_dir=tmp_path / "c", data_dir=tmp_path)
    res = await run_draft(client, cfg, storage, 1, "enemy: pudge, qqqq; ally: cm")
    assert res.unknown == ["qqqq"] and res.position == 2
    assert res.rec.meta and res.rec.personal_available
    text = format_result(res)
    assert "Didn't recognize: qqqq" in text and "Pudge" in text
    json.dumps(text)
    await client.aclose()


async def test_matchup_failure_degrades(tmp_path):
    stats = make_stats()

    def handler(req: httpx.Request):
        path = req.url.path
        if path.endswith("/heroStats"):
            return httpx.Response(200, json=stats)
        if path.endswith("/heroes/14/matchups"):
            return httpx.Response(500)
        if path.endswith("/heroes/25/matchups"):
            return httpx.Response(200, json=[{"hero_id": 17, "games_played": 100, "wins": 40}])
        return httpx.Response(404)

    async def nosleep(_):
        pass

    client = OpenDotaClient(tmp_path / "c", transport=httpx.MockTransport(handler), min_interval=0,
                            sleep=nosleep, max_retries=0)
    cfg = Config("tok", cache_dir=tmp_path / "c", data_dir=tmp_path)
    res = await run_draft(client, cfg, Storage(tmp_path / "u.json"), 1, "enemy: pudge, lina")
    assert res.rec is not None
    assert any("Pudge" in n for n in res.notes)
    assert "rank bracket 5 (default)" in res.rec.meta[0].explanation
    await client.aclose()
