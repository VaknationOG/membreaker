"""Pick scoring: pure functions, no I/O."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .positions import MIN_FITNESS, position_fitness

W_COUNTER, W_SYNERGY, W_META = 0.45, 0.30, 0.25
K_PAIR = 30          # shrink strength for matchup / synergy win rates
K_META = 100         # shrink strength for pub win rate (per-bracket sample)
K_PERSONAL = 10
MIN_PERSONAL_GAMES = 3
COMFORT_SCALE = 0.01
MAIN_BONUS = 0.01


def shrink(winrate: float, games: float, k: float) -> float:
    """Advantage over 50% shrunk toward 0 by games/(games+k)."""
    if games <= 0:
        return 0.0
    return (winrate - 0.5) * games / (games + k)


def rank_bracket(rank_tier: int | None) -> int:
    if not rank_tier:
        return 5
    return max(1, min(8, int(rank_tier) // 10))


@dataclass
class PlayerData:
    """hero_id -> (games, wins). `recent` is the last ~180 days."""
    all_time: dict[int, tuple[int, int]] = field(default_factory=dict)
    recent: dict[int, tuple[int, int]] = field(default_factory=dict)

    @staticmethod
    def _index(rows: list[dict]) -> dict[int, tuple[int, int]]:
        out: dict[int, tuple[int, int]] = {}
        for r in rows or []:
            try:
                out[int(r["hero_id"])] = (int(r.get("games") or 0), int(r.get("win") or 0))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    @classmethod
    def from_api(cls, all_rows: list[dict], recent_rows: list[dict] | None = None) -> "PlayerData":
        return cls(cls._index(all_rows), cls._index(recent_rows or []))


@dataclass
class Pick:
    hero_id: int
    name: str
    counter: float = 0.0
    synergy: float = 0.0
    meta: float = 0.0
    fitness: float = 1.0
    meta_total: float = 0.0
    personal_total: float | None = None
    counter_parts: list[tuple[str, float]] = field(default_factory=list)
    synergy_parts: list[tuple[str, float]] = field(default_factory=list)
    pub_wr: float | None = None
    bracket: int = 5
    rank_known: bool = True
    games: int = 0
    player_wr: float | None = None
    explanation: str = ""


@dataclass
class Recommendation:
    meta: list[Pick]
    personal: list[Pick]
    agree: bool           # both lists exist and are identical in order
    personal_available: bool


def _index_pairs(rows: list[dict]) -> dict[int, tuple[int, int]]:
    out: dict[int, tuple[int, int]] = {}
    for r in rows or []:
        try:
            g = int(r.get("games_played", r.get("games")) or 0)
            out[int(r["hero_id"])] = (g, int(r.get("wins") or 0))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _explain(p: Pick) -> str:
    parts: list[str] = []
    counters = sorted((c for c in p.counter_parts if c[1] > 0), key=lambda c: -c[1])[:2]
    if counters:
        parts.append(", ".join(f"{v * 100:+.1f}% vs {n}" for n, v in counters))
    syn = sorted((s for s in p.synergy_parts if s[1] > 0), key=lambda s: -s[1])[:1]
    if syn:
        parts.append(f"good with {syn[0][0]} ({syn[0][1] * 100:+.1f}%)")
    if p.pub_wr is not None:
        where = "at your rank" if p.rank_known else f"at rank bracket {p.bracket} (default)"
        parts.append(f"{p.pub_wr * 100:.1f}% pub WR {where}")
    if p.games and p.player_wr is not None:
        parts.append(f"you: {p.games} games, {p.player_wr * 100:.0f}% WR")
    return "; ".join(parts)


def recommend(
    hero_stats: list[dict],
    allies: list[int],
    enemies: list[int],
    position: int,
    matchups: dict[int, list[dict]],
    synergy: dict[int, list[dict]] | None = None,
    player: PlayerData | None = None,
    rank_tier: int | None = None,
    main_heroes: list[str] | tuple = (),
    top_n: int = 3,
) -> Recommendation:
    """matchups[E] = rows of /heroes/E/matchups (wins = E's wins vs that hero).
    synergy[A] = rows {hero_id, games, wins} for teammates of A (win = same team)."""
    synergy = synergy or {}
    names = {int(h["id"]): h["localized_name"] for h in hero_stats}
    bracket = rank_bracket(rank_tier)
    mains = {m.lower() for m in main_heroes}
    taken = set(allies) | set(enemies)
    match_idx = {e: _index_pairs(matchups.get(e, [])) for e in enemies}
    syn_idx = {a: _index_pairs(synergy.get(a, [])) for a in allies}

    picks: list[Pick] = []
    for h in hero_stats:
        hid = int(h["id"])
        if hid in taken:
            continue
        fit = position_fitness(h["localized_name"], h.get("roles") or [], position)
        if fit < MIN_FITNESS:
            continue
        p = Pick(hid, h["localized_name"], fitness=fit, bracket=bracket, rank_known=bool(rank_tier))

        for e in enemies:
            g, wins_e = match_idx[e].get(hid, (0, 0))
            adv = shrink(1 - wins_e / g, g, K_PAIR) if g else 0.0
            p.counter_parts.append((names.get(e, str(e)), adv))
        n_data = sum(1 for e in enemies if match_idx[e])  # enemies whose matchup data loaded
        p.counter = sum(a for _, a in p.counter_parts) / n_data if n_data else 0.0

        for a in allies:
            g, w = syn_idx[a].get(hid, (0, 0))
            adv = shrink(w / g, g, K_PAIR) if g else 0.0
            p.synergy_parts.append((names.get(a, str(a)), adv))
        p.synergy = sum(a for _, a in p.synergy_parts) / len(allies) if allies else 0.0

        try:
            pick_n, win_n = float(h.get(f"{bracket}_pick") or 0), float(h.get(f"{bracket}_win") or 0)
        except (TypeError, ValueError):
            pick_n = win_n = 0.0
        if pick_n > 0:
            p.pub_wr = win_n / pick_n
            p.meta = shrink(p.pub_wr, pick_n, K_META)

        p.meta_total = (W_COUNTER * p.counter + W_SYNERGY * p.synergy + W_META * p.meta) * fit

        if player:
            g, w = player.all_time.get(hid, (0, 0))
            if g > 0:
                p.games, p.player_wr = g, w / g
            if g >= MIN_PERSONAL_GAMES:
                comp = shrink(w / g, g, K_PERSONAL)
                rg, rw = player.recent.get(hid, (0, 0))
                if rg > 0:
                    comp = 0.5 * comp + 0.5 * shrink(rw / rg, rg, K_PERSONAL)
                comp += COMFORT_SCALE * math.log(1 + g)
                if p.name.lower() in mains:
                    comp += MAIN_BONUS
                p.personal_total = 0.5 * p.meta_total + 0.5 * comp
        p.explanation = _explain(p)
        picks.append(p)

    meta = sorted(picks, key=lambda p: -p.meta_total)[:top_n]
    personal = sorted((p for p in picks if p.personal_total is not None), key=lambda p: -p.personal_total)[:top_n]
    agree = bool(personal) and [p.hero_id for p in meta] == [p.hero_id for p in personal]
    return Recommendation(meta, personal, agree, bool(personal))
