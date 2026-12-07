import httpx
import pytest

from draftbot.opendota import OpenDotaClient, OpenDotaError
from draftbot.service import build_synergy_sql


def make_client(tmp_path, handler, **kw):
    async def nosleep(_):
        pass
    return OpenDotaClient(tmp_path, transport=httpx.MockTransport(handler), min_interval=0,
                          sleep=nosleep, **kw)


async def test_cache_hits_transport_once(tmp_path):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=[{"id": 1}])

    c = make_client(tmp_path, handler)
    assert await c.hero_stats() == [{"id": 1}]
    assert await c.hero_stats() == [{"id": 1}]
    assert len(calls) == 1
    await c.hero_stats(force_refresh=True)
    assert len(calls) == 2
    # cache survives a new client instance
    c2 = make_client(tmp_path, handler)
    await c2.hero_stats()
    assert len(calls) == 2


async def test_retry_on_429(tmp_path):
    codes = iter([429, 500, 200])

    def handler(req):
        code = next(codes)
        return httpx.Response(code, json={"ok": 1} if code == 200 else {})

    c = make_client(tmp_path, handler)
    assert await c.patches() == {"ok": 1}


async def test_gives_up(tmp_path):
    c = make_client(tmp_path, lambda r: httpx.Response(503), max_retries=2)
    with pytest.raises(OpenDotaError):
        await c.hero_stats()


async def test_explorer_error_is_empty(tmp_path):
    c = make_client(tmp_path, lambda r: httpx.Response(500), max_retries=0)
    assert await c.explorer("select 1") == []
    c = make_client(tmp_path / "b", lambda r: httpx.Response(200, json={"err": "timeout", "rows": None}))
    assert await c.explorer("select 1") == []
    c = make_client(tmp_path / "c", lambda r: httpx.Response(200, json={"rows": [{"hero_id": 1}]}))
    assert await c.explorer("select 1") == [{"hero_id": 1}]


async def test_api_key_param_and_player_heroes_params(tmp_path):
    seen = []

    def handler(req):
        seen.append(req.url)
        return httpx.Response(200, json=[])

    c = make_client(tmp_path, handler, api_key="SECRET")
    await c.player_heroes(5, lane_role=2, date=180)
    u = seen[0]
    assert u.params["api_key"] == "SECRET" and u.params["lane_role"] == "2" and u.params["date"] == "180"
    # api key is not part of the cache key: another client without a key hits the same cache
    c2 = make_client(tmp_path, lambda r: (_ for _ in ()).throw(AssertionError("should be cached")))
    await c2.player_heroes(5, lane_role=2, date=180)


async def test_refresh_is_post_and_uncached(tmp_path):
    methods = []

    def handler(req):
        methods.append(req.method)
        return httpx.Response(200, json={})

    c = make_client(tmp_path, handler)
    await c.refresh_player(5)
    await c.refresh_player(5)
    assert methods == ["POST", "POST"]


def test_synergy_sql_validation():
    assert "'7.35'" in build_synergy_sql(5, "7.35")
    assert "'7.35b'" in build_synergy_sql(5, "7.35b")
    with pytest.raises(ValueError):
        build_synergy_sql(5, "7.35' OR 1=1 --")


async def test_invalidate_player(tmp_path):
    calls = []

    def handler(req):
        calls.append(req.url.path)
        return httpx.Response(200, json=[])

    c = make_client(tmp_path, handler)
    await c.player(5)
    await c.player_heroes(5)
    await c.player_heroes(5, lane_role=2, date=180)
    await c.player_heroes(55)
    await c.hero_stats()
    assert len(calls) == 5
    assert c.invalidate_player(5) == 3
    await c.player(5)
    await c.player_heroes(55)   # other account and hero_stats still cached
    await c.hero_stats()
    assert len(calls) == 6


async def test_lock_not_held_during_request(tmp_path):
    import asyncio
    active = 0
    peak = 0
    gate = asyncio.Event()

    class T(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await gate.wait()
            active -= 1
            return httpx.Response(200, json=[], request=request)

    c = OpenDotaClient(tmp_path, transport=T(), min_interval=0)
    tasks = [asyncio.create_task(c.hero_matchups(i)) for i in (1, 2, 3)]
    for _ in range(20):
        await asyncio.sleep(0.01)
    assert peak == 3
    gate.set()
    await asyncio.gather(*tasks)
