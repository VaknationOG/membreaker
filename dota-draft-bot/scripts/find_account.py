"""Look up OpenDota account ids by persona name: python scripts/find_account.py NAME"""
import sys
from datetime import datetime

import httpx


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python scripts/find_account.py NAME")
        return 1
    name = " ".join(sys.argv[1:])
    r = httpx.get("https://api.opendota.com/api/search", params={"q": name}, timeout=30)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        print("No candidates found.")
        return 0
    print(f"{'account_id':<12} {'personaname':<30} last_match_time")
    for row in rows:
        last = row.get("last_match_time") or ""
        if last:
            try:
                last = datetime.fromisoformat(last.replace("Z", "+00:00")).date().isoformat()
            except ValueError:
                pass
        print(f"{row.get('account_id'):<12} {str(row.get('personaname')):<30} {last}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
