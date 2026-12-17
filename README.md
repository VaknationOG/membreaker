# MemBreaker

A number-memory box-smashing game that runs as a Telegram Mini App on Cloudflare Workers.

- `public/` is the game page and its icons.
- `_worker.js` serves the game and the `/api` for leaderboards, daily prizes and the shop.
- `wrangler.jsonc` is the Cloudflare config; Cloudflare deploys it with `npx wrangler deploy`.

Built and deployed by Cloudflare Workers Builds on each push to `main`.

## Test copy (branch `test`)
The `test` branch is a test copy: worker `membraker-test`, its own KV namespace `membreaker-test`, test tools on, no Stars sales, no bot webhook. It is built from the same game file as main (`tools/testbuild.py` instead of `tools/notest.py`). Nothing on this branch goes live.
