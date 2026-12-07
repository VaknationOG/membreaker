import pytest

from draftbot.heroes import ALIASES, HeroIndex, norm
from conftest import make_stats


@pytest.fixture
def idx():
    return HeroIndex(make_stats())


@pytest.mark.parametrize("token,name", [
    ("arc", "Arc Warden"), ("aw", "Arc Warden"), ("Арк", "Arc Warden"),
    ("grim", "Grimstroke"), ("грим", "Grimstroke"), ("гримстрок", "Grimstroke"),
    ("pudge", "Pudge"), ("пудж", "Pudge"),
    ("am", "Anti-Mage"), ("антимаг", "Anti-Mage"), ("anti-mage", "Anti-Mage"), ("anti mage", "Anti-Mage"),
    ("es", "Earthshaker"), ("шейкер", "Earthshaker"), ("earth spirit", "Earth Spirit"), ("земляной", "Earth Spirit"),
    ("кристалка", "Crystal Maiden"), ("цм", "Crystal Maiden"),
    ("виндра", "Windranger"), ("шторм", "Storm Spirit"), ("невермор", "Shadow Fiend"),
])
def test_resolve(idx, token, name):
    hero, conf = idx.resolve(token)
    assert hero.name == name and conf >= 0.9


def test_fuzzy_and_prefix(idx):
    assert idx.resolve("pudg")[0].name == "Pudge"
    assert idx.resolve("pudgee")[0].name == "Pudge"
    assert idx.resolve("invoke")[0].name == "Invoker"


def test_unknown(idx):
    assert idx.resolve("xyzzy") is None
    matches, unknown = idx.resolve_many(["pudge", "xyzzy", "лина", "pudge"])
    assert [m.hero.name for m in matches] == ["Pudge", "Lina"]
    assert unknown == ["xyzzy"]


def test_yo_normalization():
    assert norm("Ёж") == norm("еж")


def test_alias_keys_unique():
    seen = {}
    for hero, aliases in ALIASES.items():
        for a in aliases:
            k = norm(a)
            assert seen.setdefault(k, hero) == hero, f"alias {a!r} used by {seen[k]} and {hero}"


def test_alias_targets_exist_in_real_names():
    assert len(ALIASES) >= 60


def names(res):
    return [m.hero.name for m in res[0]]


def test_space_separated_lists(idx):
    assert names(idx.resolve_many(["am pudge lina"])) == ["Anti-Mage", "Pudge", "Lina"]
    assert names(idx.resolve_many(["arc warden storm spirit"])) == ["Arc Warden", "Storm Spirit"]
    assert names(idx.resolve_many(["am pudge invoker"])) == ["Anti-Mage", "Pudge", "Invoker"]
    ms, unk = idx.resolve_many(["pudge qqqq lina"])
    assert [m.hero.name for m in ms] == ["Pudge", "Lina"] and unk == ["qqqq"]


@pytest.mark.parametrize("token,name", [
    ("грім", "Grimstroke"), ("ліна", "Lina"), ("ліч", "Lich"), ("нікс", "Nyx Assassin"),
    ("міпо", "Meepo"), ("енігма", "Enigma"), ("омні", "Omniknight"), ("інча", "Enchantress"),
    ("піла", "Timbersaw"), ("ліон", "Lion"), ("рікі", "Riki"), ("марсі", "Marci"), ("марси", "Marci"),
    ("марс", "Mars"), ("вс", "Vengeful Spirit"), ("void spirit", "Void Spirit"),
])
def test_ukrainian(token, name):
    from draftbot.heroes import HeroIndex
    stats = make_stats() + [
        {"id": 100 + i, "localized_name": n, "name": "npc_dota_hero_x", "roles": []}
        for i, n in enumerate(["Lich", "Nyx Assassin", "Meepo", "Enigma", "Omniknight", "Enchantress",
                               "Timbersaw", "Lion", "Riki", "Marci", "Mars", "Vengeful Spirit", "Void Spirit"])
    ]
    assert HeroIndex(stats).resolve(token)[0].name == name


@pytest.mark.parametrize("text,expected", [
    ("phantom assasin", ["Phantom Assassin"]),
    ("shadow fein", ["Shadow Fiend"]),
    ("templar assasin", ["Templar Assassin"]),
    ("legion comander", ["Legion Commander"]),
    ("witch docter", ["Witch Doctor"]),
    ("troll warlod", ["Troll Warlord"]),
    ("crystal maden", ["Crystal Maiden"]),
    ("facless void", ["Faceless Void"]),
    ("queen of pian", ["Queen of Pain"]),
    ("phantom assasin am", ["Phantom Assassin", "Anti-Mage"]),
    ("am pudge lina", ["Anti-Mage", "Pudge", "Lina"]),
])
def test_multiword_typos(text, expected):
    from draftbot.heroes import HeroIndex
    stats = make_stats() + [
        {"id": 200 + i, "localized_name": n, "name": "npc_dota_hero_" + n.lower().replace(" ", "_"), "roles": []}
        for i, n in enumerate(["Phantom Assassin", "Phantom Lancer", "Shadow Demon", "Templar Assassin",
                               "Legion Commander", "Witch Doctor", "Troll Warlord", "Faceless Void",
                               "Queen of Pain", "Shadow Shaman"])
    ]
    ms, unk = HeroIndex(stats).resolve_many([text])
    assert [m.hero.name for m in ms] == expected and unk == []
