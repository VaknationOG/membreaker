# Dota Draft Bot

A Telegram bot that suggests Dota 2 picks. You type the enemy and ally heroes (manual text input) and your position; it returns the top 3 picks by meta/counters and the top 3 for you, based on your own OpenDota stats. Free only, long polling, no game client access.

## Setup

1. Install Python 3.11+.
2. Create a venv and install dependencies:
   ```
   cd dota-draft-bot
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Create the bot in Telegram with @BotFather: `/newbot`, choose a name and a username ending in `bot`, copy the token. Optionally send `/setcommands` and paste:
   ```
   draft - suggest picks
   pos - set default position
   setid - set OpenDota account id
   refresh - refresh my OpenDota data
   mystats - my hero stats
   help - usage
   ```
4. `cp .env.example .env` and put the token in `TELEGRAM_BOT_TOKEN`. Never commit `.env`.
5. Find your numeric OpenDota account id (32-bit):
   - the "Friend ID" in your Dota client profile, or
   - the number in your dotabuff / opendota profile URL, or
   - `python scripts/find_account.py YOUR_NAME` (lists candidates with account_id, name, last match).

   Put it in `.env` as `OPENDOTA_ACCOUNT_ID`, or send `/setid <id>` to the bot (SteamID64 and profile URLs also work).
6. In Dota: Settings > Options > Social > enable **Expose Public Match Data**, otherwise OpenDota has no data for you.
7. Run: `python -m draftbot`

Tests: `pytest` (all HTTP is mocked).

## Usage

```
enemy: am, pudge, lina; ally: grim, cm; pos 2
e: am pudge lina; a: grim cm; p2
ворог: ам, пудж, лина; союз: грим, цм; поз 2
```
Plain text messages work as `/draft`. Max 5 enemies and 4 allies. English abbreviations and Ukrainian/Russian nicknames are understood (arc, aw, арк, грим, квопа, виндра, ...); typos are fuzzy-matched. The bot echoes the heroes it recognized (a `?` marks a low-confidence guess) and lists tokens it did not recognize.

Commands: `/pos N`, `/setid ID`, `/refresh`, `/mystats [N]`, `/help`. Position order: message, then your saved `/pos`, then 2.

## How scores work

For each candidate hero that fits the position (not already picked):
- **Counter** (0.45): win rate vs each enemy from OpenDota hero matchups, minus 50%, shrunk toward 0 by games/(games+30), averaged over enemies.
- **Synergy** (0.30): win rate together with each ally in pro matches of the current patch (OpenDota explorer), shrunk the same way; 0 if no data.
- **Meta** (0.25): public win rate at your rank bracket minus 50% (slightly shrunk by pick count).
- Total = weighted sum x position fitness.
- **Personal**: your win rate on the hero (all-time and last 180 days, filtered by lane for pos 1-3, shrunk by games/(games+10)) + a small comfort bonus (log of games; extra for `MAIN_HEROES`). Only heroes with at least 3 games. Personal total = 50% meta total + 50% personal.

If the meta and personal top 3 are identical, one list is shown.

## Caching and rate limits

OpenDota responses are cached on disk in `CACHE_DIR` (hero stats, constants, matchups, explorer: 24h; player data: 6h). Real requests are spaced at least 1.1s apart (free tier is about 60/min) and retried with backoff on 429/5xx. `/refresh` asks OpenDota to re-import your matches and clears your cached player entries, so the next request fetches fresh data (new matches can take a few minutes to appear). The first draft of the day can take a while (one matchups call per enemy, one explorer call per ally).

## Limitations

- Synergy comes from pro matches only, so samples are small and noisy.
- Counter data (hero matchups) is a pro-match based sample, not filtered by patch or by your rank.
- Position fitness is heuristic (roles from heroStats plus a hand-curated list).
- Personal lane filtering needs parsed matches; if it finds nothing the bot falls back to all roles.
- Advice only: manual input, no game client integration.
