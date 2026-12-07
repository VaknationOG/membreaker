"""Normalize player ids to the 32-bit account id OpenDota uses."""
from __future__ import annotations

import re

STEAM64_BASE = 76561197960265728


class InvalidPlayerId(ValueError):
    pass


_NAME_HELP = (
    "'{}' is not a numeric id. Run `python scripts/find_account.py NAME` to look up your "
    "numeric account id, then use that number."
)


def normalize_account_id(value: str | int) -> int:
    """Accept a 32-bit id, a SteamID64, or a URL containing either."""
    s = str(value).strip()
    if not s:
        raise InvalidPlayerId("Empty player id.")
    if "/" in s:
        path = re.sub(r"^[a-z]+://", "", s, flags=re.I).split("?")[0].split("#")[0]
        m = re.search(r"/(?:profiles|players)/(\d+)(?:/|$)", "/" + path.split("/", 1)[1] if "/" in path else "")
        if not m:  # e.g. steamcommunity.com/id/<vanity>
            raise InvalidPlayerId(_NAME_HELP.format(s))
        s = m.group(1)
    if not s.isdigit():
        raise InvalidPlayerId(_NAME_HELP.format(s))
    n = int(s)
    if n >= STEAM64_BASE:
        n -= STEAM64_BASE
    if n <= 0 or n > 0xFFFFFFFF:
        raise InvalidPlayerId(f"'{value}' is not a valid Dota/Steam id.")
    return n
