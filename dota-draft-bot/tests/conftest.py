import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# id, localized, roles
_H = [
    (1, "Anti-Mage", ["Carry", "Escape", "Nuker"]),
    (14, "Pudge", ["Disabler", "Initiator", "Durable", "Nuker"]),
    (25, "Lina", ["Support", "Carry", "Nuker", "Disabler"]),
    (86, "Rubick", ["Support", "Disabler", "Nuker"]),
    (113, "Arc Warden", ["Carry", "Escape", "Nuker"]),
    (129, "Grimstroke", ["Support", "Nuker", "Disabler"]),
    (5, "Crystal Maiden", ["Support", "Disabler", "Nuker"]),
    (17, "Storm Spirit", ["Carry", "Escape", "Nuker", "Initiator"]),
    (11, "Shadow Fiend", ["Carry", "Nuker"]),
    (74, "Invoker", ["Carry", "Nuker", "Disabler", "Escape"]),
    (39, "Queen of Pain", ["Carry", "Nuker", "Escape"]),
    (7, "Earthshaker", ["Support", "Initiator", "Disabler", "Nuker"]),
    (107, "Earth Spirit", ["Nuker", "Initiator", "Escape", "Disabler"]),
    (21, "Windranger", ["Carry", "Support", "Disabler", "Escape", "Nuker"]),
    (38, "Beastmaster", ["Initiator", "Durable", "Disabler", "Nuker"]),
]


def make_stats(pub_wr=None):
    """pub_wr: {hero_id: win_rate} at bracket 5 (default 0.5)."""
    pub_wr = pub_wr or {}
    out = []
    for hid, name, roles in _H:
        short = name.lower().replace(" ", "_").replace("-", "")
        d = {"id": hid, "localized_name": name, "name": f"npc_dota_hero_{short}", "roles": roles,
             "pub_pick": 100000, "pub_win": 50000}
        for b in range(1, 9):
            d[f"{b}_pick"] = 10000
            d[f"{b}_win"] = int(10000 * pub_wr.get(hid, 0.5))
        out.append(d)
    return out
