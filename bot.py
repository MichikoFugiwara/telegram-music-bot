#!/usr/bin/env python3
"""
Nina Music Bot 💚 (Telegram version, Ben 10 Omnitrix theme)

WhatsApp wale Rishu Music Bot ka Telegram version:
- /start, /menu  -> Omnitrix animation + menu
- /play <song>   -> bass boosted mp3
- /playn <song>  -> normal mp3
- /alien         -> random Ben 10 alien
- /ping, /alive, /help
- Dot commands bhi chalte hain: .play, .menu, .alien ...

Config sirf environment variables se:
- BOT_TOKEN     (zaroori)  @BotFather wala token
- OWNER_ID      (optional) owner ki Telegram numeric ID (/stats ke liye)
- MONGO_URI     (optional) MongoDB connection string (DB_URI bhi chalega)
- DATABASE_NAME (optional) default: nina_music_bot
- PORT          (optional) health server port, default 10000 (Render khud deta hai)

Secrets kabhi code mein mat likho — sirf host (Render) ke env mein daalo.
"""

from __future__ import annotations

import asyncio
import html
import logging
import os
import random
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import web
from telegram import InputFile, Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("nina-music-bot")

BOT = "Nina Music Bot"
START_TIME = time.time()
MAX_SECONDS = 900  # 15 minute se bada song nahi

# --------------------------------------------------------------------------
# Config (sirf env se)
# --------------------------------------------------------------------------
BOT_TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
MONGO_URI = (os.getenv("MONGO_URI") or os.getenv("DB_URI") or "").strip()
DATABASE_NAME = (os.getenv("DATABASE_NAME") or "").strip() or "nina_music_bot"


def _env_int(name: str, default: int | None = None) -> int | None:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        log.warning("%s ki value number nahi hai, ignore kar raha hoon.", name)
        return default


OWNER_ID = _env_int("OWNER_ID")
PORT = _env_int("PORT", 10000) or 10000
if not (1 <= PORT <= 65535):
    log.warning("PORT galat hai (%s), 10000 use kar raha hoon.", PORT)
    PORT = 10000

# --------------------------------------------------------------------------
# Ben 10 theme
# --------------------------------------------------------------------------
ALIENS = [
    ("🔥", "HEATBLAST"), ("💪", "FOUR ARMS"), ("⚡", "XLR8"),
    ("💎", "DIAMONDHEAD"), ("👻", "GHOSTFREAK"), ("🐝", "STINKFLY"),
    ("🌀", "WILDMUTT"), ("🕷️", "SPIDERMONKEY"),
]


def bar(n: int) -> str:
    return "▰" * n + "▱" * (10 - n)


def menu_text() -> str:
    return (
        f"╭━━━〔 💚 <b>{BOT.upper()}</b> 💚 〕━━━╮\n"
        "┃ ⌚ <i>Powered by Omnitrix</i>\n"
        "┃\n"
        "┃ 🎵 <b>MUSIC</b>\n"
        "┃ ➤ /play &lt;song name&gt;  → 🔊 bass boosted\n"
        "┃ ➤ /playn &lt;song name&gt; → normal audio\n"
        "┃\n"
        "┃ 👽 <b>FUN / INFO</b>\n"
        "┃ ➤ /alien  → random alien\n"
        "┃ ➤ /ping   → speed check\n"
        "┃ ➤ /alive  → bot status\n"
        "┃ ➤ /menu   → ye menu\n"
        "┃\n"
        "╰━━━━━━━━━━━━━━━━━━━━╯\n"
        "<i>It's Hero Time! 💚</i>\n"
        "<i>Dot commands bhi chalte hain: .play, .menu, .alien</i>"
    )


def alien_text() -> str:
    emoji, name = random.choice(ALIENS)
    return f"⌚ Omnitrix ne chuna:\n{emoji} <b>{name}</b>"


async def ben10_animation(update: Update, context: ContextTypes.DEFAULT_TYPE,
                          final_text: str) -> None:
    """Ek hi message ko frames mein edit karke Omnitrix animation dikhao."""
    emoji, name = random.choice(ALIENS)
    frames = [
        f"⌚ <b>OMNITRIX</b>\n{bar(0)} 0%\n<i>Dial upar aa raha hai...</i>",
        f"⌚ <b>OMNITRIX</b>\n{bar(3)} 30%\n<i>Alien DNA scan ho raha hai...</i> 🧬",
        f"⌚ <b>OMNITRIX</b>\n{bar(6)} 60%\n💚 <i>Dial ghoom raha hai...</i>\n🔥 ⚡ 💎 💪 👻",
        f"⌚ <b>OMNITRIX</b>\n{bar(9)} 90%\n💚💚 <b>SELECTED</b> 💚💚\n{emoji} <b>{name}</b>",
        f"💥 <b>SLAM!</b> 💥\n{bar(10)} 100%\n{emoji} <b>{name}</b> {emoji}\n\n💚 <b>IT'S HERO TIME!</b> 💚",
    ]
    chat_id = update.effective_chat.id
    msg = await context.bot.send_message(
        chat_id, frames[0], parse_mode=ParseMode.HTML)
    for frame in frames[1:]:
        await asyncio.sleep(0.8)
        try:
            await msg.edit_text(frame, parse_mode=ParseMode.HTML)
        except (BadRequest, TelegramError):
            pass  # edit fail ho toh animation rukna nahi chahiye
    await asyncio.sleep(0.9)
    try:
        await msg.edit_text(final_text, parse_mode=ParseMode.HTML)
    except (BadRequest, TelegramError):
        await context.bot.send_message(
            chat_id, final_text, parse_mode=ParseMode.HTML)


# --------------------------------------------------------------------------
# MongoDB (optional — na ho toh bot normal chalta hai)
# --------------------------------------------------------------------------
class UserDB:
    """Optional MongoDB user store. MONGO_URI na ho / Mongo down ho toh
    sab operations chup-chaap skip ho jaate hain, bot rukta nahi."""

    def __init__(self, uri: str, db_name: str) -> None:
        self.uri = uri
        self.db_name = db_name
        self.client = None
        self.users = None
        self.ready = False

    async def connect(self) -> None:
        if not self.uri:
            log.info("MONGO_URI set nahi hai — user data save nahi hoga, "
                     "bot normal chalega.")
            return
        try:
            from motor.motor_asyncio import AsyncIOMotorClient
            self.client = AsyncIOMotorClient(
                self.uri, serverSelectionTimeoutMS=5000)
            await asyncio.wait_for(self.client.admin.command("ping"), 6)
            self.users = self.client[self.db_name]["users"]
            await self.users.create_index("user_id", unique=True)
            self.ready = True
            log.info("MongoDB connect ho gaya (database: %s).", self.db_name)
        except Exception as exc:  # noqa: BLE001 - DB optional hai
            log.warning("MongoDB connect nahi hua (%s) — bot bina DB ke "
                        "chalega.", exc)
            self.ready = False
            self.users = None

    async def close(self) -> None:
        if self.client is not None:
            self.client.close()

    async def track(self, user, *, command: bool = True,
                    play_success: bool = False) -> None:
        if not self.ready or user is None:
            return
        now = datetime.now(timezone.utc)
        inc: dict[str, int] = {}
        if command:
            inc["total_commands"] = 1
        if play_success:
            inc["play_count"] = 1
        update_doc: dict = {
            "$set": {
                "user_id": user.id,
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "language_code": user.language_code,
                "last_seen": now,
            },
            "$setOnInsert": {"first_seen": now},
        }
        if inc:
            update_doc["$inc"] = inc
        try:
            await asyncio.wait_for(
                self.users.update_one(
                    {"user_id": user.id}, update_doc, upsert=True), 4)
        except Exception as exc:  # noqa: BLE001
            log.warning("User save nahi hua: %s", exc)

    async def stats(self) -> tuple[int, int] | None:
        if not self.ready:
            return None
        try:
            total_users = await asyncio.wait_for(
                self.users.count_documents({}), 4)
            cursor = self.users.aggregate(
                [{"$group": {"_id": None,
                             "plays": {"$sum": "$play_count"}}}])
            rows = await asyncio.wait_for(cursor.to_list(length=1), 4)
            total_plays = int(rows[0]["plays"]) if rows else 0
            return total_users, total_plays
        except Exception as exc:  # noqa: BLE001
            log.warning("Stats nahi mile: %s", exc)
            return None


db = UserDB(MONGO_URI, DATABASE_NAME)


async def track(update: Update, **kwargs) -> None:
    await db.track(update.effective_user, **kwargs)


# --------------------------------------------------------------------------
# Health server (Render free Web Service ko jagaye rakhne ke liye)
# --------------------------------------------------------------------------
async def _health(_request: web.Request) -> web.Response:
    return web.Response(text=f"OK - {BOT} chal raha hai 💚")


async def start_health_server(app: Application) -> None:
    http = web.Application()
    http.router.add_get("/", _health)
    http.router.add_get("/health", _health)
    runner = web.AppRunner(http)
    try:
        await runner.setup()
        await web.TCPSite(runner, "0.0.0.0", PORT).start()
        app.bot_data["health_runner"] = runner
        log.info("Health server port %s par chal raha hai.", PORT)
    except OSError as exc:
        log.warning("Health server start nahi hua (port %s): %s", PORT, exc)


async def stop_health_server(app: Application) -> None:
    runner = app.bot_data.get("health_runner")
    if runner is not None:
        await runner.cleanup()


# --------------------------------------------------------------------------
# YouTube download + ffmpeg conversion (executor / subprocess mein)
# --------------------------------------------------------------------------
def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return shutil.which("ffmpeg") or "ffmpeg"


def _search_and_download(query: str, tmpdir: str) -> dict:
    """yt-dlp se search + bestaudio download. Blocking hai — executor mein chalao."""
    import yt_dlp

    base_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
    }
    with yt_dlp.YoutubeDL({**base_opts, "skip_download": True}) as ydl:
        info = ydl.extract_info(f"ytsearch1:{query}", download=False)
    entries = (info or {}).get("entries") or []
    if not entries:
        raise LookupError("song nahi mila")
    video = entries[0]
    duration = video.get("duration") or 0
    if duration > MAX_SECONDS:
        raise ValueError("song 15 min se bada hai")

    outtmpl = str(Path(tmpdir) / "raw.%(ext)s")
    with yt_dlp.YoutubeDL({
        **base_opts,
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
    }) as ydl:
        ydl.download([video["webpage_url"]])

    files = [p for p in Path(tmpdir).glob("raw.*") if p.is_file()]
    if not files:
        raise RuntimeError("download file nahi bani")
    return {
        "path": str(files[0]),
        "title": video.get("title") or query,
        "duration": int(duration),
        "uploader": video.get("uploader") or video.get("channel") or "",
        "thumbnail": video.get("thumbnail") or "",
        "url": video.get("webpage_url") or "",
    }


async def convert_to_mp3(raw_path: str, out_path: str, bass: bool) -> None:
    cmd = [ffmpeg_exe(), "-y", "-i", raw_path, "-vn"]
    if bass:
        cmd += ["-af",
                "bass=g=14:f=90:w=0.6,"
                "equalizer=f=50:width_type=h:width=60:g=10,"
                "volume=1.3"]
    cmd += ["-b:a", "192k", "-f", "mp3", out_path]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE)
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
    except asyncio.TimeoutError:
        proc.kill()
        raise RuntimeError("ffmpeg timeout")
    if proc.returncode != 0 or not Path(out_path).is_file():
        raise RuntimeError(
            f"ffmpeg fail: {stderr.decode(errors='ignore')[-300:]}")


def fmt_duration(seconds: int) -> str:
    m, s = divmod(max(0, seconds), 60)
    return f"{m}:{s:02d}"


# Ek chat mein ek time par ek hi download (spam / RAM bachane ke liye)
_busy_chats: set[int] = set()
_download_sem = asyncio.Semaphore(2)


async def react(update: Update, emoji: str) -> None:
    try:
        await update.message.set_reaction(emoji)
    except (BadRequest, TelegramError, AttributeError):
        pass


async def do_play(update: Update, context: ContextTypes.DEFAULT_TYPE,
                  query: str, bass: bool) -> None:
    msg = update.message
    chat_id = update.effective_chat.id
    await track(update)
    if not query.strip():
        example = "/play" if bass else "/playn"
        await msg.reply_text(
            f"❌ Song ka naam likho.\nExample: <b>{example} kesariya</b>",
            parse_mode=ParseMode.HTML)
        return
    if chat_id in _busy_chats:
        await msg.reply_text(
            "⏳ Ek song pehle se ban raha hai, thoda ruko phir try karo.")
        return

    _busy_chats.add(chat_id)
    tmpdir = tempfile.mkdtemp(prefix="nina_")
    try:
        await react(update, "🎧")
        await context.bot.send_chat_action(chat_id, ChatAction.UPLOAD_AUDIO)
        async with _download_sem:
            loop = asyncio.get_running_loop()
            try:
                info = await loop.run_in_executor(
                    None, _search_and_download, query.strip(), tmpdir)
            except LookupError:
                await msg.reply_text("❌ Song nahi mila.")
                return
            except ValueError:
                await msg.reply_text("❌ Song 15 min se bada hai.")
                return

            title = html.escape(info["title"])
            caption = (
                f"💚 <b>{BOT}</b>\n\n"
                f"🎵 <b>{title}</b>\n"
                f"⏱️ {fmt_duration(info['duration'])}\n"
                f"👤 {html.escape(info['uploader'])}\n\n"
                f"⏳ {'Bass boost' if bass else 'Audio'} ho raha hai, ruko.."
            )
            if info["thumbnail"]:
                try:
                    await msg.reply_photo(
                        info["thumbnail"], caption=caption,
                        parse_mode=ParseMode.HTML)
                except TelegramError:
                    await msg.reply_text(caption, parse_mode=ParseMode.HTML)
            else:
                await msg.reply_text(caption, parse_mode=ParseMode.HTML)

            out_mp3 = str(Path(tmpdir) / "song.mp3")
            await convert_to_mp3(info["path"], out_mp3, bass)

        safe_name = re.sub(r'[\\/:*?"<>|]+', "", info["title"]).strip()[:80] \
            or "song"
        with open(out_mp3, "rb") as fh:
            await msg.reply_audio(
                audio=InputFile(fh, filename=f"{safe_name}.mp3"),
                title=info["title"][:64],
                performer=(info["uploader"] or BOT)[:64],
                duration=info["duration"] or None,
                caption=f"💚 {BOT} — <i>It's Hero Time!</i>",
                parse_mode=ParseMode.HTML,
            )
        await react(update, "✅")
        await track(update, command=False, play_success=True)
    except Exception as exc:  # noqa: BLE001
        log.exception("play error: %s", exc)
        await msg.reply_text(
            "❌ Audio download fail hua. Thodi der baad dobara try karo.")
    finally:
        _busy_chats.discard(chat_id)
        shutil.rmtree(tmpdir, ignore_errors=True)


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    await ben10_animation(update, context, menu_text())


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    await ben10_animation(update, context, menu_text())


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    await update.message.reply_text(menu_text(), parse_mode=ParseMode.HTML)


async def cmd_play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await do_play(update, context, " ".join(context.args or []), bass=True)


async def cmd_playn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await do_play(update, context, " ".join(context.args or []), bass=False)


async def cmd_alien(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    await update.message.reply_text(alien_text(), parse_mode=ParseMode.HTML)


async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    t0 = time.time()
    msg = await update.message.reply_text("⚡ Testing...")
    ms = int((time.time() - t0) * 1000)
    await msg.edit_text(f"⚡ <b>XLR8 Speed:</b> {ms} ms",
                        parse_mode=ParseMode.HTML)


async def cmd_alive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    uptime_min = int((time.time() - START_TIME) // 60)
    await update.message.reply_text(
        f"💚 <b>{BOT}</b> zinda hai!\n"
        "⌚ Omnitrix: ONLINE\n"
        f"⏱️ Uptime: {uptime_min} min",
        parse_mode=ParseMode.HTML)


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await track(update)
    user = update.effective_user
    if OWNER_ID is None or user is None or user.id != OWNER_ID:
        return  # owner-only, baakiyon ko chup-chaap ignore
    result = await db.stats()
    if result is None:
        await update.message.reply_text(
            "📊 MongoDB set nahi hai ya connect nahi hua — stats nahi mil "
            "sakte. Render env mein MONGO_URI check karo.")
        return
    total_users, total_plays = result
    await update.message.reply_text(
        f"📊 <b>{BOT} Stats</b>\n"
        f"👥 Total users: <b>{total_users}</b>\n"
        f"🎵 Total plays: <b>{total_plays}</b>",
        parse_mode=ParseMode.HTML)


# Dot-prefix commands (.play, .menu ...) — WhatsApp wale style ke liye
DOT_RE = re.compile(
    r"^\.(playn|play|menu|help|start|alien|ping|alive)\b\s*(.*)$",
    re.IGNORECASE | re.DOTALL)


def parse_dot_command(text: str) -> tuple[str, str] | None:
    match = DOT_RE.match((text or "").strip())
    if not match:
        return None
    return match.group(1).lower(), match.group(2).strip()


async def dot_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    parsed = parse_dot_command(update.message.text or "")
    if not parsed:
        return
    cmd, arg = parsed
    if cmd in ("menu", "help", "start"):
        await cmd_menu(update, context)
    elif cmd == "play":
        await do_play(update, context, arg, bass=True)
    elif cmd == "playn":
        await do_play(update, context, arg, bass=False)
    elif cmd == "alien":
        await cmd_alien(update, context)
    elif cmd == "ping":
        await cmd_ping(update, context)
    elif cmd == "alive":
        await cmd_alive(update, context)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Update handle karte time error: %s", context.error)


async def post_init(app: Application) -> None:
    await start_health_server(app)
    await db.connect()
    log.info("%s start ho gaya 💚", BOT)


async def post_shutdown(app: Application) -> None:
    await stop_health_server(app)
    await db.close()


def main() -> None:
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN set nahi hai!\n"
              "Render Dashboard > Environment mein BOT_TOKEN add karo "
              "(@BotFather wala token). Token chat/code mein mat daalo.",
              file=sys.stderr)
        sys.exit(1)

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("play", cmd_play))
    app.add_handler(CommandHandler("playn", cmd_playn))
    app.add_handler(CommandHandler("alien", cmd_alien))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("alive", cmd_alive))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, dot_handler))
    app.add_error_handler(on_error)

    log.info("Polling start...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
