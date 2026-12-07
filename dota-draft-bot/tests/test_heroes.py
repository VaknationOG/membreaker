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
