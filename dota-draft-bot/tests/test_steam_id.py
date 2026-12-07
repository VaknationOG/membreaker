import pytest

from draftbot.steam_id import InvalidPlayerId, normalize_account_id

ID32 = 123456789
ID64 = 76561198083722517  # ID32 + 76561197960265728


def test_32bit():
    assert normalize_account_id("123456789") == ID32
    assert normalize_account_id(ID32) == ID32


def test_64bit():
    assert normalize_account_id(str(ID64)) == ID32


@pytest.mark.parametrize("url", [
    "https://www.dotabuff.com/players/123456789",
    "https://www.opendota.com/players/123456789/matches",
    f"https://steamcommunity.com/profiles/{ID64}",
    f"steamcommunity.com/profiles/{ID64}?x=1",
])
def test_urls(url):
    assert normalize_account_id(url) == ID32


def test_name_raises():
    with pytest.raises(InvalidPlayerId, match="find_account"):
        normalize_account_id("GOD_Xn9txn")


def test_empty_and_zero():
    for bad in ("", "0"):
        with pytest.raises(InvalidPlayerId):
            normalize_account_id(bad)


@pytest.mark.parametrize("url", [
    "https://steamcommunity.com/id/gamer12345",
    "https://steamcommunity.com/id/9999",
    "https://example.com/foo/12345",
])
def test_vanity_urls_rejected(url):
    with pytest.raises(InvalidPlayerId, match="find_account"):
        normalize_account_id(url)
