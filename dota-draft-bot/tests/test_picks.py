from conftest import make_stats
from draftbot.picks import PlayerData, recommend, shrink

PUDGE, LINA, AM, ARC, GRIM, CM, SF, STORM, INVO = 14, 25, 1, 113, 129, 5, 11, 17, 74


def matchups_pudge_countered_by_storm():
    # wins are Pudge's wins vs that opponent: Pudge loses to Storm a lot, beats Invoker
    return {PUDGE: [
        {"hero_id": STORM, "games_played": 1000, "wins": 400},
        {"hero_id": INVO, "games_played": 1000, "wins": 600},
        {"hero_id": SF, "games_played": 1000, "wins": 500},
    ]}


def ids(picks):
    return [p.hero_id for p in picks]


def test_shrink():
    assert shrink(0.6, 0, 30) == 0
    assert abs(shrink(0.6, 30, 30) - 0.05) < 1e-9


def test_counter_ranks_higher_and_picked_excluded():
    rec = recommend(make_stats(), [], [PUDGE], 2, matchups_pudge_countered_by_storm())
    order = ids(rec.meta)
    assert order[0] == STORM
    assert PUDGE not in ids(rec.meta)
    assert "vs Pudge" in rec.meta[0].explanation


def test_picked_heroes_excluded():
    rec = recommend(make_stats(), [STORM], [PUDGE], 2, matchups_pudge_countered_by_storm(), top_n=20)
    assert STORM not in ids(rec.meta) and PUDGE not in ids(rec.meta)


def test_position_filter():
    # Crystal Maiden is not a pos 2 hero; Arc Warden is
    rec = recommend(make_stats(), [], [], 2, {}, top_n=50)
    assert CM not in ids(rec.meta) and ARC in ids(rec.meta)
    rec5 = recommend(make_stats(), [], [], 5, {}, top_n=50)
    assert CM in ids(rec5.meta) and AM not in ids(rec5.meta)
    # Grimstroke allowed mid at moderate fitness
    assert GRIM in ids(rec.meta)


def test_synergy_boosts():
    syn = {CM: [{"hero_id": ARC, "games": 100, "wins": 70}]}
    rec = recommend(make_stats(), [CM], [], 2, {}, syn, top_n=1)
    assert rec.meta[0].hero_id == ARC
    assert "good with Crystal Maiden" in rec.meta[0].explanation


def test_meta_winrate():
    rec = recommend(make_stats({SF: 0.56}), [], [], 2, {}, rank_tier=52, top_n=1)
    assert rec.meta[0].hero_id == SF
    assert "56.0% pub WR" in rec.meta[0].explanation


def test_personal_lists_differ():
    player = PlayerData.from_api(
        [{"hero_id": "113", "games": 40, "win": 28}, {"hero_id": 1, "games": 2, "win": 2}],
        [{"hero_id": 113, "games": 10, "win": 7}],
    )
    rec = recommend(make_stats({SF: 0.56}), [], [], 2, {}, None, player, None, ["Arc Warden"])
    assert rec.personal_available and not rec.agree
    assert rec.personal[0].hero_id == ARC          # AM has <3 games, excluded
    assert ids(rec.personal) == [ARC]
    assert "you: 40 games, 70% WR" in rec.personal[0].explanation


def test_lists_agree():
    player = PlayerData.from_api([{"hero_id": STORM, "games": 30, "win": 20}])
    rec = recommend(make_stats(), [], [PUDGE], 2, matchups_pudge_countered_by_storm(), None, player, top_n=1)
    assert rec.agree and ids(rec.meta) == ids(rec.personal) == [STORM]


def test_no_player_data():
    rec = recommend(make_stats(), [], [PUDGE], 2, matchups_pudge_countered_by_storm())
    assert not rec.personal_available and not rec.agree and rec.personal == []


def test_counter_averaged_over_enemies_with_data():
    m = matchups_pudge_countered_by_storm()
    full = recommend(make_stats(), [], [PUDGE], 2, m, top_n=20)
    partial = recommend(make_stats(), [], [PUDGE, LINA], 2, m, top_n=20)  # Lina's matchups missing
    a = next(p for p in full.meta if p.hero_id == STORM)
    b = next(p for p in partial.meta if p.hero_id == STORM)
    assert abs(a.counter - b.counter) < 1e-9
