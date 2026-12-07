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
