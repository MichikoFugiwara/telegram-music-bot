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
- YOUTUBE_COOKIES      (optional) Netscape cookies.txt ka content —
                       sirf Render env mein, kabhi code/GitHub/chat mein nahi
- YOUTUBE_COOKIES_FILE (optional) cookies.txt file ka path (agar file maujood ho)
- YOUTUBE_COOKIES_B64  (optional) cookies.txt ka base64 version —
                       Render env mein multiline paste toot sakta hai,
                       isliye base64 sabse safe hai

Secrets kabhi code mein mat likho — sirf host (Render) ke env mein daalo.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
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
# YouTube cookies (optional)
# --------------------------------------------------------------------------
# Cookies bina bhi zyadaatar song chalte hain, lekin Render jaise server
# IPs se YouTube kabhi-kabhi "not a bot" bol kar block kar deta hai.
# Cookies daalne se wo block kam hota hai. HAMESHA dummy/secondary Google
# account ki cookies use karo — main account ban/restrict ho sakta hai.
# Content kabhi log nahi hota.
COOKIEFILE: str | None = None
_cookie_tmp_path: str | None = None
_cookies_prepared = False


def _decode_cookies_b64(raw: str) -> str:
    """Base64 cookies decode karo. Galat ho toh khaali string."""
    cleaned = "".join((raw or "").split())
    if not cleaned:
        return ""
    try:
        return base64.b64decode(cleaned, validate=True).decode(
            "utf-8", errors="strict")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        log.warning("YOUTUBE_COOKIES_B64 sahi base64 nahi hai, "
                    "ignore kar raha hoon.")
        return ""


def prepare_cookiefile(cookies_content: str | None = None,
                       cookies_file: str | None = None,
                       cookies_b64: str | None = None) -> str | None:
    """Cookies env se taiyaar karo. Content kabhi log mat karo.

    Order: YOUTUBE_COOKIES_FILE > YOUTUBE_COOKIES_B64 > YOUTUBE_COOKIES.
    """
    global COOKIEFILE, _cookie_tmp_path, _cookies_prepared
    if cookies_content is None:
        cookies_content = os.getenv("YOUTUBE_COOKIES") or ""
    if cookies_file is None:
        cookies_file = (os.getenv("YOUTUBE_COOKIES_FILE") or "").strip()
    if cookies_b64 is None:
        cookies_b64 = os.getenv("YOUTUBE_COOKIES_B64") or "" 
    _cookies_prepared = True

    if cookies_file:
        if Path(cookies_file).is_file():
            COOKIEFILE = cookies_file
            log.info("YouTube cookies file use ho rahi hai (path env se).")
            return COOKIEFILE
        log.warning("YOUTUBE_COOKIES_FILE diya hai lekin file nahi mili, "
                    "bina cookies ke chalega.")

    content = _decode_cookies_b64(cookies_b64).strip() \
        or cookies_content.strip()
    if not content:
        COOKIEFILE = None
        return None
    # Kuch jagah multiline paste literal \n ban jaata hai — asli newline karo
    if "\\n" in content and "\n" not in content:
        content = content.replace("\\n", "\n")
    try:
        fd, path = tempfile.mkstemp(prefix="nina_cookies_", suffix=".txt")
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
                if not content.endswith("\n"):
                    fh.write("\n")
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise
        COOKIEFILE = path
        _cookie_tmp_path = path
        log.info("YouTube cookies env se load ho gayi (content log nahi hota).")
        return COOKIEFILE
    except Exception as exc:  # noqa: BLE001
        log.warning("Cookies file nahi ban payi (%s), bina cookies chalega.",
                    type(exc).__name__)
        COOKIEFILE = None
        return None


def cleanup_cookies() -> None:
    global COOKIEFILE, _cookie_tmp_path
    if _cookie_tmp_path:
        try:
            os.unlink(_cookie_tmp_path)
        except OSError:
            pass
        _cookie_tmp_path = None
    COOKIEFILE = None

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


MAX_DOWNLOAD_ATTEMPTS = 6   # kul kitne candidate download try honge
SEARCH_RESULTS = 5          # har search mein top 5 results
OVERALL_TIMEOUT = 270       # seconds — isse zyada user ko wait nahi karana

_YT_URL_RE = re.compile(
    r"(?:https?://)?(?:www\.|m\.|music\.)?"
    r"(?:youtube\.com/(?:watch\?[^\s]*v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{6,})", re.IGNORECASE)


def is_youtube_url(text: str) -> bool:
    return bool(_YT_URL_RE.search((text or "").strip()))


def youtube_video_id(text: str) -> str | None:
    m = _YT_URL_RE.search((text or "").strip())
    return m.group(1) if m else None


def query_variations(query: str) -> list[str]:
    """Pehle asli query, phir madadgaar variations (duplicate hata kar)."""
    q = " ".join((query or "").split())
    out = []
    for cand in (q, f"{q} official audio", f"{q} song"):
        if cand and cand.lower() not in [x.lower() for x in out]:
            out.append(cand)
    return out


def _candidate_from_entry(entry: dict) -> dict | None:
    if not isinstance(entry, dict):
        return None
    vid = entry.get("id") or youtube_video_id(
        entry.get("webpage_url") or entry.get("url") or "")
    url = entry.get("webpage_url") or entry.get("url") or ""
    if vid and ("youtube" not in url):
        url = f"https://www.youtube.com/watch?v={vid}"
    if not url:
        return None
    thumb = entry.get("thumbnail") or ""
    if not thumb and entry.get("thumbnails"):
        thumbs = [t for t in entry["thumbnails"] if t.get("url")]
        if thumbs:
            thumb = thumbs[-1]["url"]
    return {
        "id": vid or url,
        "url": url,
        "title": entry.get("title") or "",
        "duration": int(entry.get("duration") or 0),
        "uploader": entry.get("uploader") or entry.get("channel") or "",
        "thumbnail": thumb,
        "is_live": bool(entry.get("is_live")),
    }


def filter_candidates(entries, seen_ids: set,
                      max_seconds: int = MAX_SECONDS) -> list[dict]:
    """Duration limit + dedupe + live skip. seen_ids update hota hai."""
    out = []
    for entry in entries or []:
        cand = _candidate_from_entry(entry)
        if cand is None or cand["id"] in seen_ids:
            continue
        seen_ids.add(cand["id"])
        if cand["is_live"]:
            continue
        if cand["duration"] and cand["duration"] > max_seconds:
            continue
        out.append(cand)
    return out


def _yt_base_opts(use_cookies: bool = True) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 2,
        "fragment_retries": 2,
    }
    if not _cookies_prepared:
        prepare_cookiefile()
    if use_cookies and COOKIEFILE:
        opts["cookiefile"] = COOKIEFILE
    return opts


def _search_candidates(query: str, use_cookies: bool = True) -> list[dict]:
    """Top 5 search results (blocking — executor mein chalao)."""
    import yt_dlp
    with yt_dlp.YoutubeDL({**_yt_base_opts(use_cookies),
                           "skip_download": True,
                           "extract_flat": "in_playlist"}) as ydl:
        info = ydl.extract_info(
            f"ytsearch{SEARCH_RESULTS}:{query}", download=False)
    return (info or {}).get("entries") or []


def _extract_url_info(url: str, use_cookies: bool = True) -> dict:
    """Direct URL ki jaankari (title/duration) — blocking, executor mein."""
    import yt_dlp
    with yt_dlp.YoutubeDL({**_yt_base_opts(use_cookies),
                           "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    if info and info.get("entries"):
        info = next((e for e in info["entries"] if e), info)
    cand = _candidate_from_entry(info or {})
    if cand is None:
        raise LookupError("url se video nahi mila")
    return cand


def _download_candidate(cand: dict, tmpdir: str, attempt: int,
                        use_cookies: bool = True) -> dict:
    """Ek candidate download karo (blocking — executor mein chalao)."""
    import yt_dlp
    stem = f"raw_{attempt}"
    outtmpl = str(Path(tmpdir) / f"{stem}.%(ext)s")
    with yt_dlp.YoutubeDL({
        **_yt_base_opts(use_cookies),
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
    }) as ydl:
        info = ydl.extract_info(cand["url"], download=True)
    files = [p for p in Path(tmpdir).glob(f"{stem}.*")
             if p.is_file() and p.suffix != ".part"]
    if not files:
        raise RuntimeError("download file nahi bani")
    merged = dict(cand)
    if isinstance(info, dict):
        fresh = _candidate_from_entry(info)
        if fresh:
            for key in ("title", "duration", "uploader", "thumbnail"):
                if fresh.get(key):
                    merged[key] = fresh[key]
    if merged["duration"] and merged["duration"] > MAX_SECONDS:
        raise ValueError("song 15 min se bada hai")
    merged["path"] = str(files[0])
    return merged


def _cleanup_attempt(tmpdir: str, attempt: int) -> None:
    for p in Path(tmpdir).glob(f"raw_{attempt}.*"):
        try:
            p.unlink()
        except OSError:
            pass



async def _safe_edit(msg, text: str) -> None:
    if msg is None:
        return
    try:
        await msg.edit_text(text)
    except (BadRequest, TelegramError, AttributeError):
        pass


async def _find_once(query: str, tmpdir: str, status_msg,
                     deadline: float, use_cookies: bool) -> dict:
    loop = asyncio.get_running_loop()
    seen_ids: set = set()
    attempts = 0
    saw_too_long = False
    last_error: Exception | None = None

    async def try_candidates(candidates: list[dict]) -> dict | None:
        nonlocal attempts, last_error
        for cand in candidates:
            if attempts >= MAX_DOWNLOAD_ATTEMPTS:
                return None
            remaining = deadline - time.time()
            if remaining <= 5:
                return None
            attempts += 1
            if attempts > 1:
                await _safe_edit(
                    status_msg,
                    "🔍 Pehla wala nahi chala, doosra try kar raha hoon...")
            try:
                return await asyncio.wait_for(
                    loop.run_in_executor(
                        None, _download_candidate, cand, tmpdir, attempts,
                        use_cookies),
                    timeout=min(150, remaining))
            except Exception as exc:  # noqa: BLE001 - agla candidate try karo
                last_error = exc
                log.info("Candidate fail (%s), agla try: %s",
                         cand.get("id"), type(exc).__name__)
                _cleanup_attempt(tmpdir, attempts)
        return None

    query = query.strip()

    # 1) Direct YouTube URL
    if is_youtube_url(query):
        title = ""
        try:
            cand = await asyncio.wait_for(
                loop.run_in_executor(None, _extract_url_info, query,
                                     use_cookies),
                timeout=60)
            title = cand.get("title") or ""
            if cand["duration"] and cand["duration"] > MAX_SECONDS:
                raise ValueError("song 15 min se bada hai")
            seen_ids.add(cand["id"])
            result = await try_candidates([cand])
            if result:
                return result
        except ValueError:
            raise
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.info("URL direct fail (%s), title se search karunga.",
                     type(exc).__name__)
        if not title:
            raise RuntimeError("link wala song download nahi hua") from last_error
        await _safe_edit(status_msg,
                         "🔍 Link nahi chala, naam se dhoondh raha hoon...")
        query = title  # neeche title se search hoga

    # 2) Search variations, har baar top 5, dedupe ke saath
    for variation in query_variations(query):
        if attempts >= MAX_DOWNLOAD_ATTEMPTS or time.time() >= deadline - 5:
            break
        try:
            entries = await asyncio.wait_for(
                loop.run_in_executor(None, _search_candidates, variation,
                                     use_cookies),
                timeout=min(60, max(5, deadline - time.time())))
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.info("Search fail (%r): %s", variation, type(exc).__name__)
            continue
        if any((e or {}).get("duration") and
               e["duration"] > MAX_SECONDS for e in entries or []):
            saw_too_long = True
        candidates = filter_candidates(entries, seen_ids)
        result = await try_candidates(candidates)
        if result:
            return result

    if attempts == 0 and saw_too_long:
        raise ValueError("song 15 min se bada hai")
    if attempts == 0:
        raise LookupError("song nahi mila")
    raise RuntimeError("sab candidate fail ho gaye") from last_error


async def find_and_download(query: str, tmpdir: str, status_msg=None) -> dict:
    """Song dhoondho aur download karo — ek fail ho toh agla candidate.

    Cookies set hain aur unke saath sab fail ho jaaye (expire/galat
    cookies), toh ek baar BINA cookies ke bhi try hota hai, taaki
    kharab cookies poora bot na rok dein.

    LookupError: kuch nahi mila. ValueError: sab 15 min se bade.
    RuntimeError: sab download fail / time khatm.
    """
    deadline = time.time() + OVERALL_TIMEOUT
    if not _cookies_prepared:
        prepare_cookiefile()
    try:
        return await _find_once(query, tmpdir, status_msg, deadline,
                                use_cookies=True)
    except (LookupError, RuntimeError):
        if not COOKIEFILE or time.time() >= deadline - 10:
            raise
        log.info("Cookies ke saath nahi chala, bina cookies retry.")
        await _safe_edit(
            status_msg,
            "🔍 Cookies se nahi chala, bina cookies try kar raha hoon...")
        return await _find_once(query, tmpdir, status_msg, deadline,
                                use_cookies=False)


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
        status_msg = await msg.reply_text("🔍 Song dhoondh raha hoon...")
        async with _download_sem:
            try:
                info = await find_and_download(
                    query.strip(), tmpdir, status_msg)
            except LookupError:
                await _safe_edit(status_msg, "❌ Song nahi mila.")
                return
            except ValueError:
                await _safe_edit(status_msg, "❌ Song 15 min se bada hai.")
                return
            except RuntimeError:
                await _safe_edit(
                    status_msg,
                    "❌ Song mil toh gaya lekin download nahi ho paya "
                    "(YouTube ne block kiya hoga). Thodi der baad dobara "
                    "try karo, ya doosra naam/link bhejo.")
                return
            try:
                await status_msg.delete()
            except (BadRequest, TelegramError, AttributeError):
                pass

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
    prepare_cookiefile()
    await start_health_server(app)
    await db.connect()
    log.info("%s start ho gaya 💚", BOT)


async def post_shutdown(app: Application) -> None:
    await stop_health_server(app)
    await db.close()
    cleanup_cookies()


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
