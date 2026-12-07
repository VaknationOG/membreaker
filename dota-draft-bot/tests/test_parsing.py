from draftbot.parsing import parse_draft


def test_english():
    p = parse_draft("enemy: am, pudge, lina; ally: grim, cm; pos 2")
    assert p.enemies == ["am", "pudge", "lina"]
    assert p.allies == ["grim", "cm"]
    assert p.position == 2


def test_shortcuts():
    p = parse_draft("e: am pudge; a: grim; p3")
    assert p.enemies == ["am pudge"] and p.allies == ["grim"] and p.position == 3


def test_cyrillic():
    p = parse_draft("ворог: ам, пудж; союзники: грим, цм; поз 4")
    assert p.enemies == ["ам", "пудж"]
    assert p.allies == ["грим", "цм"]
    assert p.position == 4
    p = parse_draft("враги: ам\nмы: грим")
    assert p.enemies == ["ам"] and p.allies == ["грим"] and p.position is None


def test_pos_attached_and_missing():
    assert parse_draft("enemy: am pos2").position == 2
    assert parse_draft("enemy: am").position is None


def test_allies_first_order():
    p = parse_draft("ally: grim; enemy: am, lina")
    assert p.enemies == ["am", "lina"] and p.allies == ["grim"]


def test_bare_list_is_enemies():
    assert parse_draft("am, pudge").enemies == ["am", "pudge"]


def test_readme_example_resolves():
    from conftest import make_stats
    from draftbot.heroes import HeroIndex
    p = parse_draft("e: am pudge lina; a: grim cm; p2")
    idx = HeroIndex(make_stats())
    assert [m.hero.name for m in idx.resolve_many(p.enemies)[0]] == ["Anti-Mage", "Pudge", "Lina"]
    assert [m.hero.name for m in idx.resolve_many(p.allies)[0]] == ["Grimstroke", "Crystal Maiden"]
    assert p.position == 2
