"""Telegram bot (long polling)."""
from __future__ import annotations

import html
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from .config import Config, load_config
from .heroes import HeroIndex
from .opendota import OpenDotaClient, OpenDotaError
from .picks import Pick
from .service import DraftResult, load_player_data, resolve_account, run_draft
from .steam_id import InvalidPlayerId, normalize_account_id
from .storage import Storage

log = logging.getLogger(__name__)
esc = html.escape

HELP = (
    "<b>Dota draft helper</b>\n"
    "Send the draft, e.g.:\n"
    "<code>enemy: am, pudge, lina; ally: grim, cm; pos 2</code>\n"
    "Cyrillic works too: <code>ворог: ам, пудж, лина; союз: грим; поз 2</code>\n\n"
    "/draft &lt;text&gt; - suggest picks (plain text works too)\n"
    "/pos N - save default position (1-5)\n"
    "/setid ID - your account id / SteamID64 / profile URL\n"
    "/refresh - ask OpenDota to refresh your matches\n"
    "/mystats [N] - your top N heroes\n"
    "/help - this message"
)

COMMANDS = """draft - suggest picks
pos - set default position
setid - set OpenDota account id
refresh - refresh my OpenDota data
mystats - my hero stats
help - usage"""


def _pick_lines(picks: list[Pick]) -> str:
    lines = []
    for i, p in enumerate(picks, 1):
        expl = f" - {esc(p.explanation)}" if p.explanation else ""
        lines.append(f"{i}. <b>{esc(p.name)}</b>{expl}")
    return "\n".join(lines) or "(no candidates)"


def format_result(r: DraftResult) -> str:
    out: list[str] = []
    if r.enemies:
        out.append("Enemies: " + ", ".join(esc(m.hero.name) + ("?" if m.confidence < 0.9 else "") for m in r.enemies))
    if r.allies:
        out.append("Allies: " + ", ".join(esc(m.hero.name) + ("?" if m.confidence < 0.9 else "") for m in r.allies))
    out.append(f"Position: {r.position}")
    if r.unknown:
        out.append("Didn't recognize: " + ", ".join(esc(u) for u in r.unknown))
    if r.rec is None:
        out.append("\nNo heroes recognized. Example: <code>enemy: am, pudge; ally: grim; pos 2</code>")
    else:
        rec = r.rec
        out.append("")
        if rec.agree:
            out.append("<b>Top picks</b> (meta and your stats agree)\n" + _pick_lines(rec.meta))
        else:
            out.append("<b>Best by meta</b>\n" + _pick_lines(rec.meta))
            if rec.personal_available:
                out.append("\n<b>Best for you</b>\n" + _pick_lines(rec.personal))
    for n in r.notes:
        out.append(f"<i>{esc(n)}</i>")
    return "\n".join(out)


def _deps(context: ContextTypes.DEFAULT_TYPE) -> tuple[OpenDotaClient, Config, Storage]:
    d = context.application.bot_data
    return d["client"], d["cfg"], d["storage"]


async def _typing(update: Update) -> None:
    try:
        await update.effective_chat.send_action(ChatAction.TYPING)
    except Exception:  # cosmetic only
        pass


async def _reply(update: Update, text: str) -> None:
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, HELP)


async def _draft(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    client, cfg, storage = _deps(context)
    await _typing(update)
    try:
        result = await run_draft(client, cfg, storage, update.effective_user.id, text)
        await _reply(update, format_result(result))
    except OpenDotaError as e:
        await _reply(update, f"OpenDota problem: {esc(str(e))}\nTry again in a minute.")
    except Exception:
        log.exception("draft failed")
        await _reply(update, "Something went wrong. Try again in a minute.")


async def cmd_draft(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = " ".join(context.args or [])
    if not text.strip():
        await _reply(update, HELP)
        return
    await _draft(update, context, update.effective_message.text.split(None, 1)[1])


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message and update.effective_message.text:
        await _draft(update, context, update.effective_message.text)


async def cmd_pos(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _, _, storage = _deps(context)
    arg = (context.args or [""])[0]
    if arg not in {"1", "2", "3", "4", "5"}:
        await _reply(update, "Usage: /pos 1-5")
        return
    storage.set(update.effective_user.id, position=int(arg))
    await _reply(update, f"Default position set to {arg}.")


async def cmd_setid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _, _, storage = _deps(context)
    if not context.args:
        await _reply(update, "Usage: /setid &lt;account id | SteamID64 | profile URL&gt;")
        return
    try:
        acc = normalize_account_id(" ".join(context.args))
    except InvalidPlayerId as e:
        await _reply(update, esc(str(e)))
        return
    storage.set(update.effective_user.id, account_id=acc)
    await _reply(update, f"Account id saved: <code>{acc}</code>")


async def _need_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int | None:
    _, cfg, storage = _deps(context)
    acc = resolve_account(cfg, storage, update.effective_user.id)
    if not acc:
        await _reply(update, "No account id yet. Use /setid first.")
    return acc


async def cmd_refresh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    client, _, _ = _deps(context)
    acc = await _need_account(update, context)
    if not acc:
        return
    await _typing(update)
    try:
        await client.refresh_player(acc)
        data = await load_player_data(client, acc, 0, force=True)
        total = sum(g for g, _ in data.all_time.values())
        await _reply(update, f"Refresh requested. Counted {total} games on {len(data.all_time)} heroes. "
                             "New matches can take a few minutes to appear.")
    except OpenDotaError as e:
        await _reply(update, f"OpenDota problem: {esc(str(e))}")
    except Exception:
        log.exception("refresh failed")
        await _reply(update, "Something went wrong. Try again in a minute.")


async def cmd_mystats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    client, _, _ = _deps(context)
    acc = await _need_account(update, context)
    if not acc:
        return
    n = 15
    if context.args and context.args[0].isdigit():
        n = max(1, min(50, int(context.args[0])))
    await _typing(update)
    try:
        index = HeroIndex(await client.hero_stats())
        rows = await client.player_heroes(acc)
        rows = sorted(rows, key=lambda r: -int(r.get("games") or 0))
        rows = [r for r in rows if int(r.get("games") or 0) > 0][:n]
        if not rows:
            await _reply(update, "No hero data. Is 'Expose Public Match Data' on? Try /refresh.")
            return
        lines = [f"{'Hero':<18}{'G':>5}{'Win%':>6}  Last"]
        for r in rows:
            hero = index.heroes.get(int(r["hero_id"]))
            g, w = int(r["games"]), int(r.get("win") or 0)
            last = int(r.get("last_played") or 0)
            day = datetime.fromtimestamp(last, timezone.utc).strftime("%Y-%m-%d") if last else "-"
            lines.append(f"{(hero.name if hero else r['hero_id'])[:17]:<18}{g:>5}{100 * w / g:>5.0f}%  {day}")
        await _reply(update, "<pre>" + esc("\n".join(lines)) + "</pre>")
    except OpenDotaError as e:
        await _reply(update, f"OpenDota problem: {esc(str(e))}")
    except Exception:
        log.exception("mystats failed")
        await _reply(update, "Something went wrong. Try again in a minute.")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Unhandled error", exc_info=context.error)


def build_application(cfg: Config) -> Application:
    async def post_shutdown(app: Application) -> None:
        await app.bot_data["client"].aclose()

    app = Application.builder().token(cfg.telegram_token).post_shutdown(post_shutdown).build()
    app.bot_data["cfg"] = cfg
    app.bot_data["client"] = OpenDotaClient(cfg.cache_dir, cfg.api_key)
    app.bot_data["storage"] = Storage(cfg.data_dir / "users.json")
    app.add_handler(CommandHandler(["start", "help"], cmd_help))
    app.add_handler(CommandHandler("draft", cmd_draft))
    app.add_handler(CommandHandler("pos", cmd_pos))
    app.add_handler(CommandHandler("setid", cmd_setid))
    app.add_handler(CommandHandler("refresh", cmd_refresh))
    app.add_handler(CommandHandler("mystats", cmd_mystats))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    return app


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    cfg = load_config()
    build_application(cfg).run_polling()
