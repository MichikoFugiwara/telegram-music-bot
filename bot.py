"""
Telegram Group Voice Chat Music Bot
====================================
Commands group mein chalenge:
  /play <gaana ya YouTube link>     - voice chat mein audio chalao
  /vplay <video ya YouTube link>    - voice chat mein video (audio ke saath)
  /pause /resume /skip /stop /end   - playback control
  /seek <seconds>                   - aage jump (default 10s, jaise /seek 60)
  /seekback <seconds>               - peeche jump (default 10s)
  /queue /ping /start /help

Config sirf environment variables se aati hai (koi secret code mein nahi):
  API_ID, API_HASH, BOT_TOKEN, SESSION_STRING (assistant account)
  OWNER_ID (optional), VIDEO_QUALITY (optional: 360 / 480 / 720),
  MAX_FILE_MB (optional, reply-file size limit, default 200)
  AI chat (optional): AI_PROVIDER (gemini / grok), GEMINI_API_KEY,
  XAI_API_KEY (ya GROK_API_KEY), GEMINI_MODEL, GROK_MODEL
  PORT (optional, default 10000) — health server ke liye. Render free tier
  par Web Service bana kar UptimeRobot se ping karne par bot 15 minute
  idle spin-down se bachta hai. README mein "Render par deploy" dekho.

Poora setup README.md mein Hindi/Hinglish mein samjhaya gaya hai.
"""

import asyncio
import html
import logging
import os
import re
import sys
import time
from collections import deque
from dataclasses import dataclass, field

import aiohttp
import yt_dlp
from aiohttp import web
from pyrogram import Client, filters, idle
from pyrogram.enums import ChatMemberStatus, ChatType, ParseMode
from pyrogram.types import Message
from pytgcalls import PyTgCalls
from pytgcalls.exceptions import NoActiveGroupCall, NotInCallError
from pytgcalls.types import AudioQuality, MediaStream, StreamEnded, VideoQuality

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("music-bot")

# --------------------------------------------------------------------------
# Config (environment variables only)
# --------------------------------------------------------------------------

def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        print(f"ERROR: environment variable {name} set nahi hai. README.md dekho.")
        sys.exit(1)
    return value


API_ID_RAW = _require_env("API_ID")
try:
    API_ID = int(API_ID_RAW)
except ValueError:
    print("ERROR: API_ID number hona chahiye (my.telegram.org se milta hai).")
    sys.exit(1)

API_HASH = _require_env("API_HASH")
BOT_TOKEN = _require_env("BOT_TOKEN")
SESSION_STRING = _require_env("SESSION_STRING")

OWNER_ID_RAW = os.getenv("OWNER_ID", "").strip()
OWNER_ID = int(OWNER_ID_RAW) if OWNER_ID_RAW.isdigit() else None

_VIDEO_QUALITY_MAP = {
    "360": VideoQuality.SD_360p,
    "480": VideoQuality.SD_480p,
    "720": VideoQuality.HD_720p,
}
VIDEO_QUALITY = _VIDEO_QUALITY_MAP.get(
    os.getenv("VIDEO_QUALITY", "720").strip(), VideoQuality.HD_720p
)
VIDEO_HEIGHT = {"360": 360, "480": 480, "720": 720}.get(
    os.getenv("VIDEO_QUALITY", "720").strip(), 720
)

# Reply kiye hue Telegram file ki max size (MB). Zyada badi file host ki
# disk/bandwidth kha jayegi, isliye limit rakhi hai.
try:
    MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "200").strip() or "200")
except ValueError:
    MAX_FILE_MB = 200
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")

# Health server ka port. Render khud PORT env set karta hai; local par
# default 10000 chalega. Galat value ho to bhi bot crash nahi hoga.
try:
    PORT = int(os.getenv("PORT", "10000").strip() or "10000")
    if not 1 <= PORT <= 65535:
        PORT = 10000
except ValueError:
    PORT = 10000

# Optional AI chat — do provider support hain: Google Gemini aur Grok (xAI).
# Dono ki key ho to /ai command se chat-wise switch kar sakte ho, aur ek
# provider fail ho (limit/error) to doosra apne aap try ho jata hai.
# Koi key na ho to AI chat band rahega, music commands phir bhi chalenge.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"
# Grok ki key XAI_API_KEY naam se rakho; GROK_API_KEY bhi chalega (alias).
XAI_API_KEY = (
    os.getenv("XAI_API_KEY", "").strip()
    or os.getenv("GROK_API_KEY", "").strip()
)
GROK_MODEL = os.getenv("GROK_MODEL", "").strip() or "grok-4.3"
# Default provider: AI_PROVIDER env se, warna Gemini (agar key hai), warna Grok.
_ai_provider_env = os.getenv("AI_PROVIDER", "").strip().lower()
if _ai_provider_env in ("gemini", "grok"):
    AI_PROVIDER = _ai_provider_env
elif GEMINI_API_KEY:
    AI_PROVIDER = "gemini"
else:
    AI_PROVIDER = "grok"
BOT_ID: int | None = None
BOT_USERNAME: str | None = None

# --------------------------------------------------------------------------
# Clients: bot (commands ke liye) + assistant user account (VC stream ke liye)
# Bot account akela voice chat mein stream nahi kar sakta, isliye assistant
# ek alag (secondary) Telegram account hota hai. README mein details hain.
# --------------------------------------------------------------------------

bot = Client(
    "music_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    in_memory=True,
)
assistant = Client(
    "music_assistant",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
)
calls = PyTgCalls(assistant)

# --------------------------------------------------------------------------
# Queue state (har group ki apni queue, audio + video mixed chal sakte hain)
# --------------------------------------------------------------------------

@dataclass
class Track:
    query: str                 # user ne jo likha (naam ya link)
    title: str
    stream_url: str            # yt-dlp se mila direct stream URL
    duration: int | None       # seconds, None agar pata nahi
    webpage_url: str
    is_video: bool
    requested_by: str
    local_path: str | None = None  # Telegram se download ki hui file ka path
    resolved_at: float = field(default_factory=time.monotonic)
    # Seek/position tracking ke liye:
    offset: float = 0.0        # stream jis position se start hua (seconds)
    started_at: float = 0.0    # monotonic time jab stream start/resume hua
    paused_pos: float | None = None  # pause ke time ki position

    def position(self) -> float:
        if self.paused_pos is not None:
            return self.paused_pos
        if self.started_at:
            return self.offset + (time.monotonic() - self.started_at)
        return self.offset


queues: dict[int, deque[Track]] = {}
current: dict[int, Track] = {}
locks: dict[int, asyncio.Lock] = {}
# Manual skip/seek/stop par purane stream ka StreamEnded event aa sakta hai;
# use ek baar ignore karne ke liye timestamp note kar lete hain.
suppress_end_until: dict[int, float] = {}


def chat_lock(chat_id: int) -> asyncio.Lock:
    return locks.setdefault(chat_id, asyncio.Lock())


def fmt_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "?:??"
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def track_line(track: Track) -> str:
    icon = "🎬" if track.is_video else "🎵"
    title = html.escape(track.title)
    if track.webpage_url:
        title = f'<a href="{html.escape(track.webpage_url)}">{title}</a>'
    return f"{icon} {title} ({fmt_duration(track.duration)})"


# --------------------------------------------------------------------------
# YouTube search / stream URL (yt-dlp)
# --------------------------------------------------------------------------

_YT_URL_RE = re.compile(
    r"(youtube\.com/watch|youtu\.be/|youtube\.com/shorts/|music\.youtube\.com/)"
)


def _extract_sync(query: str, is_video: bool) -> dict | None:
    if is_video:
        fmt = (
            f"best[height<={VIDEO_HEIGHT}][ext=mp4]/"
            f"best[height<={VIDEO_HEIGHT}]/best"
        )
    else:
        fmt = "bestaudio/best"
    opts = {
        "format": fmt,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "default_search": "ytsearch1",
    }
    target = query if _YT_URL_RE.search(query) else f"ytsearch1:{query}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=False)
    if not info:
        return None
    if info.get("entries"):
        entries = [e for e in info["entries"] if e]
        if not entries:
            return None
        info = entries[0]
    stream_url = info.get("url")
    if not stream_url:
        return None
    return {
        "title": info.get("title") or query,
        "stream_url": stream_url,
        "duration": info.get("duration"),
        "webpage_url": info.get("webpage_url") or query,
    }


async def extract_track(query: str, is_video: bool, requested_by: str) -> Track | None:
    try:
        data = await asyncio.to_thread(_extract_sync, query, is_video)
    except Exception:
        log.exception("yt-dlp extract fail: %r", query)
        return None
    if not data:
        return None
    return Track(
        query=query,
        title=data["title"],
        stream_url=data["stream_url"],
        duration=data["duration"],
        webpage_url=data["webpage_url"],
        is_video=is_video,
        requested_by=requested_by,
    )


async def refresh_stream_url(track: Track) -> None:
    """Queue mein der tak pada track ka stream URL expire ho sakta hai,
    isliye 30 minute se purana ho to dobara extract kar lo."""
    if track.local_path:
        return
    if time.monotonic() - track.resolved_at < 30 * 60:
        return
    fresh = await extract_track(track.query, track.is_video, track.requested_by)
    if fresh:
        track.stream_url = fresh.stream_url
        track.resolved_at = time.monotonic()


# --------------------------------------------------------------------------
# Playback core
# --------------------------------------------------------------------------

def build_stream(track: Track, seek_to: float = 0.0) -> MediaStream:
    # PyTgCalls mein direct seek() nahi hai; ffmpeg ko -ss dekar stream ko
    # nayi position se restart karte hain (input seeking, tez hota hai).
    ffmpeg_params = f"-ss {int(seek_to)}" if seek_to > 0 else None
    if track.is_video:
        return MediaStream(
            track.stream_url,
            audio_parameters=AudioQuality.HIGH,
            video_parameters=VIDEO_QUALITY,
            video_flags=MediaStream.Flags.REQUIRED,
            ffmpeg_parameters=ffmpeg_params,
        )
    return MediaStream(
        track.stream_url,
        audio_parameters=AudioQuality.HIGH,
        video_flags=MediaStream.Flags.IGNORE,
        ffmpeg_parameters=ffmpeg_params,
    )


async def start_track(chat_id: int, track: Track, seek_to: float = 0.0) -> None:
    await refresh_stream_url(track)
    await calls.play(chat_id, build_stream(track, seek_to))
    track.offset = seek_to
    track.started_at = time.monotonic()
    track.paused_pos = None
    current[chat_id] = track


def cleanup_track_file(track: Track | None) -> None:
    """Download ki hui temp file delete karo (playback khatam/skip/stop par)."""
    if track and track.local_path:
        try:
            os.remove(track.local_path)
        except OSError:
            pass
        track.local_path = None


async def play_next(chat_id: int) -> Track | None:
    """Queue se agla track chalao; queue khaali ho to VC chhod do."""
    cleanup_track_file(current.get(chat_id))
    queue = queues.get(chat_id)
    if queue:
        track = queue.popleft()
        try:
            await start_track(chat_id, track)
            return track
        except Exception:
            log.exception("Agla track start nahi hua (chat %s)", chat_id)
            current.pop(chat_id, None)
            return await play_next(chat_id)
    current.pop(chat_id, None)
    try:
        await calls.leave_call(chat_id)
    except Exception:
        pass
    return None


@calls.on_update()
async def on_stream_ended(_, update) -> None:
    if not isinstance(update, StreamEnded):
        return
    if update.stream_type != StreamEnded.Type.AUDIO:
        return
    chat_id = update.chat_id
    if time.monotonic() < suppress_end_until.get(chat_id, 0):
        return  # manual skip/seek/stop ka purana event, ignore karo
    async with chat_lock(chat_id):
        if chat_id not in current:
            return
        track = await play_next(chat_id)
    if track:
        try:
            await bot.send_message(
                chat_id,
                f"▶️ Ab baj raha hai:\n{track_line(track)}\n"
                f"Requested by: {html.escape(track.requested_by)}",
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        except Exception:
            log.exception("Now-playing message nahi gaya (chat %s)", chat_id)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

HELP_TEXT = (
    "🎧 <b>Music Bot Commands</b> (group voice chat ke liye)\n\n"
    "/play &lt;gaana ya YouTube link&gt; — audio chalao\n"
    "/vplay &lt;video ya YouTube link&gt; — video chalao (audio ke saath)\n"
    "Kisi audio file ko reply karke /play, ya video file ko reply karke "
    "/vplay likho to woh file voice chat mein chalegi.\n"
    "/pause — roko\n"
    "/resume — phir se chalao\n"
    "/skip — agla track\n"
    "/stop ya /end — band karke voice chat chhodo\n"
    "/seek &lt;seconds&gt; — aage jump karo (jaise /seek 60, bina number ke 10s)\n"
    "/seekback &lt;seconds&gt; — peeche jump karo (jaise /seekback 30)\n"
    "/queue — abhi kya baj raha hai + queue\n"
    "/ask &lt;sawaal&gt; — AI se baat karo (private chat mein seedha message "
    "bhejo, group mein mujhe mention ya reply karo)\n"
    "/ai — abhi kaunsa AI provider chal raha hai (Gemini / Grok)\n"
    "/ai gemini ya /ai grok — is chat ke liye AI provider badlo\n"
    "/ping — bot zinda hai ya nahi\n"
    "/help — ye message\n\n"
    "Note: pehle group mein voice chat start karo aur assistant account ko "
    "group mein add rakho, tabhi gaana bajega. /pause, /resume, /skip, "
    "/stop, /seek, /seekback sirf group admins (ya owner) use kar sakte hain."
)


async def is_admin(message: Message) -> bool:
    if OWNER_ID and message.from_user and message.from_user.id == OWNER_ID:
        return True
    if not message.from_user:
        return False
    try:
        member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    except Exception:
        return False
    return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)


async def require_admin(message: Message) -> bool:
    if await is_admin(message):
        return True
    await message.reply_text(
        "⛔ Ye command sirf group admins use kar sakte hain."
    )
    return False


async def assistant_in_group(chat_id: int) -> bool:
    try:
        me = await assistant.get_me()
        member = await assistant.get_chat_member(chat_id, me.id)
        return member.status not in (
            ChatMemberStatus.LEFT,
            ChatMemberStatus.BANNED,
        )
    except Exception:
        return False


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

@bot.on_message(filters.command(["start", "help"]))
async def start_help(_, message: Message) -> None:
    await message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)


@bot.on_message(filters.command("ping"))
async def ping(_, message: Message) -> None:
    start = time.monotonic()
    sent = await message.reply_text("🏓 Ping...")
    ms = int((time.monotonic() - start) * 1000)
    await sent.edit_text(f"🏓 Pong! {ms} ms")


def replied_media(reply: Message | None):
    """Reply kiye hue message se media nikalo.
    Return: (media_object, kind) jahan kind 'audio' ya 'video' hai, ya (None, None).
    Audio, voice, video, video_note aur audio/video document support hai."""
    if not reply:
        return None, None
    if reply.audio:
        return reply.audio, "audio"
    if reply.voice:
        return reply.voice, "audio"
    if reply.video:
        return reply.video, "video"
    if reply.video_note:
        return reply.video_note, "video"
    if reply.document and reply.document.mime_type:
        mime = reply.document.mime_type
        if mime.startswith("audio/"):
            return reply.document, "audio"
        if mime.startswith("video/"):
            return reply.document, "video"
    return None, None


async def download_replied_track(
    message: Message, is_video: bool, requested_by: str, status: Message
) -> Track | None:
    """Reply ki hui Telegram file download karke Track banao (ya error batao)."""
    media, kind = replied_media(message.reply_to_message)
    if media is None:
        return None
    if is_video and kind == "audio":
        await status.edit_text(
            "ℹ️ Ye audio file hai, video nahi. Ise /play se chalao."
        )
        return None
    # /play par video file reply ho to sirf uska audio bajega, ye theek hai.
    file_size = getattr(media, "file_size", 0) or 0
    if file_size > MAX_FILE_MB * 1024 * 1024:
        await status.edit_text(
            f"❌ File bahut badi hai ({file_size // (1024 * 1024)} MB). "
            f"Limit {MAX_FILE_MB} MB hai (host par MAX_FILE_MB se badal sakte ho)."
        )
        return None
    await status.edit_text("⬇️ File download ho rahi hai...")
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    try:
        path = await bot.download_media(
            message.reply_to_message, file_name=DOWNLOAD_DIR + "/"
        )
    except Exception:
        log.exception("Telegram file download fail")
        path = None
    if not path:
        await status.edit_text("❌ File download nahi ho payi, dobara try karo.")
        return None
    title = (
        getattr(media, "file_name", None)
        or getattr(media, "title", None)
        or os.path.basename(path)
    )
    return Track(
        query="",
        title=title,
        stream_url=path,
        duration=getattr(media, "duration", None),
        webpage_url="",
        is_video=is_video,
        requested_by=requested_by,
        local_path=path,
    )


async def handle_play(message: Message, is_video: bool) -> None:
    chat = message.chat
    if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await message.reply_text(
            "ℹ️ Ye command group mein use karo, jahan voice chat chal raha ho."
        )
        return
    query = " ".join(message.command[1:]).strip()
    has_replied_file = replied_media(message.reply_to_message)[0] is not None
    if not query and not has_replied_file:
        cmd = "/vplay" if is_video else "/play"
        await message.reply_text(
            f"ℹ️ Naam ya YouTube link do, jaise:\n{cmd} kesariya song\n"
            f"Ya kisi audio/video file ko reply karke {cmd} likho."
        )
        return

    status = await message.reply_text("🔎 Dhoondh raha hoon...")
    requested_by = (
        message.from_user.first_name if message.from_user else "Unknown"
    )
    if has_replied_file:
        # Reply ki hui file ko pehle priority milegi.
        track = await download_replied_track(
            message, is_video, requested_by, status
        )
        if not track:
            return  # error message download function ne bhej diya hai
    else:
        track = await extract_track(query, is_video, requested_by)
        if not track:
            await status.edit_text(
                "❌ Kuch nahi mila. Naam theek se likho ya YouTube link do."
            )
            return

    chat_id = chat.id
    async with chat_lock(chat_id):
        if chat_id in current:
            queue = queues.setdefault(chat_id, deque())
            queue.append(track)
            await status.edit_text(
                f"➕ Queue mein add ho gaya (position {len(queue)}):\n"
                f"{track_line(track)}",
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
            return
        # Pehla track: assistant group mein hai ya nahi, pehle check karo.
        if not await assistant_in_group(chat_id):
            cleanup_track_file(track)
            await status.edit_text(
                "❌ Assistant account is group mein nahi hai.\n"
                "Pehle assistant account ko group mein add karo, phir "
                "voice chat start karke dobara try karo."
            )
            return
        try:
            await start_track(chat_id, track)
        except NoActiveGroupCall:
            cleanup_track_file(track)
            current.pop(chat_id, None)
            await status.edit_text(
                "❌ Voice chat start nahi hai.\n"
                "Pehle group mein voice chat start karo, phir /play karo. "
                "Assistant ko voice chat mein unmute bhi rakhna."
            )
            return
        except Exception:
            log.exception("Play fail (chat %s)", chat_id)
            cleanup_track_file(track)
            current.pop(chat_id, None)
            await status.edit_text(
                "❌ Chal nahi paya. Voice chat start hai aur assistant "
                "group mein hai, ye check karke dobara try karo."
            )
            return
    await status.edit_text(
        f"▶️ Ab baj raha hai:\n{track_line(track)}\n"
        f"Requested by: {html.escape(requested_by)}",
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


@bot.on_message(filters.command("play") & filters.group)
async def play_cmd(_, message: Message) -> None:
    await handle_play(message, is_video=False)


@bot.on_message(filters.command("vplay") & filters.group)
async def vplay_cmd(_, message: Message) -> None:
    await handle_play(message, is_video=True)


@bot.on_message(filters.command(["play", "vplay"]) & filters.private)
async def play_private(_, message: Message) -> None:
    await message.reply_text(
        "ℹ️ Gaana group voice chat mein bajta hai. Mujhe group mein add "
        "karke wahan /play karo."
    )


@bot.on_message(filters.command("pause") & filters.group)
async def pause_cmd(_, message: Message) -> None:
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    track = current.get(chat_id)
    if not track:
        await message.reply_text("ℹ️ Abhi kuch baj hi nahi raha.")
        return
    try:
        ok = await calls.pause(chat_id)
    except NotInCallError:
        ok = False
    if ok:
        track.paused_pos = track.position()
        await message.reply_text("⏸️ Pause kar diya. /resume se phir chalega.")
    else:
        await message.reply_text("ℹ️ Pause nahi ho paya (shayad pehle se paused hai).")


@bot.on_message(filters.command("resume") & filters.group)
async def resume_cmd(_, message: Message) -> None:
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    track = current.get(chat_id)
    if not track:
        await message.reply_text("ℹ️ Abhi kuch baj hi nahi raha.")
        return
    try:
        ok = await calls.resume(chat_id)
    except NotInCallError:
        ok = False
    if ok:
        if track.paused_pos is not None:
            track.offset = track.paused_pos
            track.started_at = time.monotonic()
            track.paused_pos = None
        await message.reply_text("▶️ Resume kar diya.")
    else:
        await message.reply_text("ℹ️ Resume nahi ho paya (shayad pehle se chal raha hai).")


@bot.on_message(filters.command("skip") & filters.group)
async def skip_cmd(_, message: Message) -> None:
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    if chat_id not in current:
        await message.reply_text("ℹ️ Abhi kuch baj hi nahi raha.")
        return
    suppress_end_until[chat_id] = time.monotonic() + 5
    async with chat_lock(chat_id):
        track = await play_next(chat_id)
    if track:
        await message.reply_text(
            f"⏭️ Skip! Ab baj raha hai:\n{track_line(track)}",
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    else:
        await message.reply_text("⏭️ Skip! Queue khaali hai, voice chat chhod diya.")


@bot.on_message(filters.command(["stop", "end"]) & filters.group)
async def stop_cmd(_, message: Message) -> None:
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    suppress_end_until[chat_id] = time.monotonic() + 5
    async with chat_lock(chat_id):
        cleanup_track_file(current.get(chat_id))
        for queued in queues.get(chat_id, []):
            cleanup_track_file(queued)
        queues.pop(chat_id, None)
        current.pop(chat_id, None)
        try:
            await calls.leave_call(chat_id)
        except Exception:
            pass
    await message.reply_text("⏹️ Band kar diya, voice chat chhod diya.")


def parse_seek_seconds(message: Message) -> int | None:
    """Bina number ke default 10 second. Galat input par None."""
    args = message.command[1:]
    if not args:
        return 10
    try:
        seconds = int(args[0])
    except ValueError:
        return None
    if seconds <= 0 or seconds > 3600:
        return None
    return seconds


async def handle_seek(message: Message, direction: int) -> None:
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    track = current.get(chat_id)
    if not track:
        await message.reply_text("ℹ️ Abhi kuch baj hi nahi raha, seek kya karoon?")
        return
    seconds = parse_seek_seconds(message)
    if seconds is None:
        cmd = "/seek" if direction > 0 else "/seekback"
        await message.reply_text(
            f"ℹ️ Seconds number mein do (1-3600), jaise {cmd} 60. "
            f"Bina number ke {cmd} matlab 10 second."
        )
        return
    target = track.position() + direction * seconds
    target = max(0.0, target)
    if track.duration:
        # End se 2 second pehle tak hi seek karo, warna gaana khatam ho jayega.
        target = min(target, max(0.0, track.duration - 2))
    was_paused = track.paused_pos is not None
    suppress_end_until[chat_id] = time.monotonic() + 5
    async with chat_lock(chat_id):
        try:
            await start_track(chat_id, track, seek_to=target)
            if was_paused:
                await calls.pause(chat_id)
                track.paused_pos = target
        except Exception:
            log.exception("Seek fail (chat %s)", chat_id)
            await message.reply_text(
                "❌ Seek nahi ho paya. Kuch streams (jaise live) seek "
                "support nahi karte. Gaana dobara /play karke dekho."
            )
            return
    arrow = "⏩" if direction > 0 else "⏪"
    await message.reply_text(
        f"{arrow} {seconds} second {'aage' if direction > 0 else 'peeche'} — "
        f"ab position {fmt_duration(target)} / {fmt_duration(track.duration)}"
    )


@bot.on_message(filters.command("seek") & filters.group)
async def seek_cmd(_, message: Message) -> None:
    await handle_seek(message, direction=+1)


@bot.on_message(filters.command("seekback") & filters.group)
async def seekback_cmd(_, message: Message) -> None:
    await handle_seek(message, direction=-1)


@bot.on_message(filters.command("queue") & filters.group)
async def queue_cmd(_, message: Message) -> None:
    chat_id = message.chat.id
    track = current.get(chat_id)
    if not track:
        await message.reply_text("ℹ️ Queue khaali hai. /play se gaana lagao.")
        return
    lines = [
        "▶️ <b>Ab baj raha hai:</b>",
        f"{track_line(track)} — {fmt_duration(track.position())} / "
        f"{fmt_duration(track.duration)}",
    ]
    queue = queues.get(chat_id, deque())
    if queue:
        lines.append("\n📜 <b>Queue:</b>")
        for i, item in enumerate(list(queue)[:10], start=1):
            lines.append(f"{i}. {track_line(item)}")
        if len(queue) > 10:
            lines.append(f"...aur {len(queue) - 10} track")
    await message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


# --------------------------------------------------------------------------
# AI chat (optional) — do provider: Google Gemini aur Grok (xAI)
# Private chat mein har normal message ka jawab, group mein sirf mention
# ya bot ko reply karne par (spam rokne ke liye). /ask kahin bhi chalega.
# /ai gemini | /ai grok se har chat apna provider chun sakti hai.
# Ek provider fail ho (limit/quota/error/timeout) aur doosre ki key set ho
# to jawab doosre se apne aap aa jata hai (fallback).
# --------------------------------------------------------------------------

AI_SYSTEM_PROMPT = (
    "Tumhara naam Baka hai. Tum ek friendly AI assistant ho jo ek Telegram "
    "music bot ke andar rehte ho. User jis language mein baat kare — Hindi, "
    "Hinglish ya English — usi language mein jawab do. Jawab chhota, saaf "
    "aur dostana rakho. Gaane chalane ke commands (/play, /vplay, /skip, "
    "/seek waghera) ke baare mein poochhe to bata do."
)
# Har chat ki chhoti memory: last 10 turns (user + assistant = 20 entries).
# Format provider-neutral hai: {"role": "user"/"assistant", "text": ...}
ai_history: dict[int, deque] = {}
# Har chat ka chuna hua provider (/ai se badla ja sakta hai).
ai_provider_by_chat: dict[int, str] = {}

AI_PROVIDER_LABEL = {"gemini": "Gemini", "grok": "Grok"}


def _provider_key(provider: str) -> str:
    return GEMINI_API_KEY if provider == "gemini" else XAI_API_KEY


def _current_provider(chat_id: int) -> str:
    """Is chat ka provider: /ai se chuna hua, warna default.
    Chune hue provider ki key na ho aur doosre ki ho, to doosra use karo."""
    provider = ai_provider_by_chat.get(chat_id, AI_PROVIDER)
    if not _provider_key(provider):
        other = "grok" if provider == "gemini" else "gemini"
        if _provider_key(other):
            return other
    return provider


class AIProviderError(Exception):
    """Provider se jawab nahi aaya (HTTP error / quota / timeout / khaali)."""


async def _ask_gemini(history: list, user_text: str) -> str:
    contents = [
        {
            "role": "model" if turn["role"] == "assistant" else "user",
            "parts": [{"text": turn["text"]}],
        }
        for turn in history
    ] + [{"role": "user", "parts": [{"text": user_text}]}]
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": AI_SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"maxOutputTokens": 1024, "temperature": 0.7},
    }
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            url, json=payload, headers={"x-goog-api-key": GEMINI_API_KEY}
        ) as resp:
            data = await resp.json(content_type=None)
            if resp.status != 200:
                log.warning("Gemini API error %s: %s", resp.status, data)
                raise AIProviderError(f"Gemini HTTP {resp.status}")
    try:
        parts = data["candidates"][0]["content"]["parts"]
        answer = "".join(part.get("text", "") for part in parts).strip()
    except (KeyError, IndexError, TypeError):
        answer = ""
    if not answer:
        raise AIProviderError("Gemini ne khaali jawab diya")
    return answer


async def _ask_grok(history: list, user_text: str) -> str:
    # xAI ka API OpenAI-compatible hai: /v1/chat/completions + Bearer key.
    messages = [{"role": "system", "content": AI_SYSTEM_PROMPT}]
    messages += [
        {"role": turn["role"], "content": turn["text"]} for turn in history
    ]
    messages.append({"role": "user", "content": user_text})
    payload = {
        "model": GROK_MODEL,
        "messages": messages,
        "max_tokens": 1024,
        "temperature": 0.7,
    }
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            "https://api.x.ai/v1/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {XAI_API_KEY}"},
        ) as resp:
            data = await resp.json(content_type=None)
            if resp.status != 200:
                log.warning("Grok (xAI) API error %s: %s", resp.status, data)
                raise AIProviderError(f"Grok HTTP {resp.status}")
    try:
        answer = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        answer = ""
    if not answer:
        raise AIProviderError("Grok ne khaali jawab diya")
    return answer


async def ai_reply(chat_id: int, user_text: str) -> str:
    if not GEMINI_API_KEY and not XAI_API_KEY:
        return (
            "🤖 AI chat abhi band hai. Bot ke owner ko host ke Environment "
            "Variables mein GEMINI_API_KEY (free key aistudio.google.com se) "
            "ya XAI_API_KEY (console.x.ai se) set karna hoga. Music commands "
            "waise hi chalenge — /play try karo!"
        )
    history = ai_history.setdefault(chat_id, deque(maxlen=20))
    provider = _current_provider(chat_id)
    other = "grok" if provider == "gemini" else "gemini"
    ask = {"gemini": _ask_gemini, "grok": _ask_grok}
    note = ""
    try:
        answer = await ask[provider](list(history), user_text)
    except Exception:
        log.exception("%s API call fail", AI_PROVIDER_LABEL[provider])
        if not _provider_key(other):
            return (
                f"❌ {AI_PROVIDER_LABEL[provider]} se jawab nahi aaya "
                "(limit khatam ya koi error). Thodi der baad phir try karo; "
                "owner ko API key/model bhi check karna chahiye."
            )
        # Fallback: doosre provider se try karo.
        try:
            answer = await ask[other](list(history), user_text)
        except Exception:
            log.exception("%s API call bhi fail", AI_PROVIDER_LABEL[other])
            return (
                "❌ Dono AI provider (Gemini aur Grok) se jawab nahi aaya. "
                "Thodi der baad phir try karo; owner ko dono API keys aur "
                "credits/limit check karne chahiye."
            )
        note = (
            f"\n\n({AI_PROVIDER_LABEL[provider]} nahi chala, isliye jawab "
            f"{AI_PROVIDER_LABEL[other]} se aaya hai.)"
        )
    history.append({"role": "user", "text": user_text})
    history.append({"role": "assistant", "text": answer})
    return (answer + note)[:4000]


@bot.on_message(filters.command("ask"))
async def ask_cmd(_, message: Message) -> None:
    question = " ".join(message.command[1:]).strip()
    if not question:
        await message.reply_text("ℹ️ Sawaal bhi likho, jaise: /ask tum kaun ho?")
        return
    await message.reply_text(await ai_reply(message.chat.id, question))


@bot.on_message(filters.command("ai"))
async def ai_cmd(_, message: Message) -> None:
    """Bina argument: current provider batao.
    /ai gemini ya /ai grok: is chat ka provider badlo (key set honi chahiye)."""
    args = [a.lower() for a in message.command[1:]]
    chat_id = message.chat.id
    if not args:
        provider = _current_provider(chat_id)
        status = []
        for name in ("gemini", "grok"):
            mark = "✅ set hai" if _provider_key(name) else "❌ key set nahi"
            status.append(f"{AI_PROVIDER_LABEL[name]}: {mark}")
        await message.reply_text(
            f"🤖 Is chat mein abhi AI provider: "
            f"<b>{AI_PROVIDER_LABEL[provider]}</b>\n"
            + "\n".join(status)
            + "\nBadalne ke liye: /ai gemini ya /ai grok",
            parse_mode=ParseMode.HTML,
        )
        return
    choice = args[0]
    if choice not in ("gemini", "grok"):
        await message.reply_text(
            "ℹ️ Sirf do option hain: /ai gemini ya /ai grok"
        )
        return
    if not _provider_key(choice):
        key_name = "GEMINI_API_KEY" if choice == "gemini" else "XAI_API_KEY"
        site = (
            "aistudio.google.com (free tier)"
            if choice == "gemini"
            else "console.x.ai (aam taur par paid credits lagte hain)"
        )
        await message.reply_text(
            f"❌ {AI_PROVIDER_LABEL[choice]} ki key set nahi hai, isliye "
            f"switch nahi ho sakta. Bot ke owner ko host ke Environment "
            f"Variables mein {key_name} daalna hoga — key {site} se milti hai. "
            "Key kisi ko bhejni nahi hai."
        )
        return
    ai_provider_by_chat[chat_id] = choice
    await message.reply_text(
        f"✅ Ho gaya! Is chat mein AI provider ab "
        f"<b>{AI_PROVIDER_LABEL[choice]}</b> hai. /ask karke try karo.",
        parse_mode=ParseMode.HTML,
    )


@bot.on_message(filters.text & ~filters.command(
    ["start", "help", "ping", "play", "vplay", "pause", "resume",
     "skip", "stop", "end", "seek", "seekback", "queue", "ask", "ai"]
))
async def ai_chat(_, message: Message) -> None:
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return
    if message.chat.type == ChatType.PRIVATE:
        await message.reply_text(await ai_reply(message.chat.id, text))
        return
    # Group mein sirf mention ya bot ko reply karne par jawab do.
    replied_to_bot = bool(
        message.reply_to_message
        and message.reply_to_message.from_user
        and BOT_ID
        and message.reply_to_message.from_user.id == BOT_ID
    )
    if not (message.mentioned or replied_to_bot):
        return
    if BOT_USERNAME:
        text = text.replace(f"@{BOT_USERNAME}", "").strip()
    if not text:
        text = "Hello!"
    await message.reply_text(await ai_reply(message.chat.id, text))


# --------------------------------------------------------------------------
# Health server (Render free tier ke liye)
# Render free Web Service ~15 minute bina HTTP request ke so jata hai
# (spin-down). Ye chhota sa server PORT par "OK" jawab deta hai, taaki
# UptimeRobot / cron-job.org har 5-10 minute mein ping karke bot ko
# jagaye rakhe. README mein "Render par deploy" section dekho.
# --------------------------------------------------------------------------

async def _health(_request: web.Request) -> web.Response:
    return web.Response(text="OK - Music Bot chal raha hai")


async def start_health_server() -> web.AppRunner | None:
    """Health server background mein start karo. Port busy ho ya koi aur
    dikkat ho to sirf warning log hogi, bot phir bhi chalega."""
    app = web.Application()
    app.router.add_get("/", _health)
    app.router.add_get("/health", _health)
    runner = web.AppRunner(app)
    try:
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", PORT)
        await site.start()
    except OSError as exc:
        log.warning(
            "Health server port %s par start nahi ho paya (%s). "
            "Bot phir bhi chalega, lekin Render par ping wala jugaad "
            "kaam nahi karega.", PORT, exc,
        )
        await runner.cleanup()
        return None
    log.info("Health server chal raha hai: http://0.0.0.0:%s/ (GET / aur /health)", PORT)
    return runner


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

async def main() -> None:
    # Health server sabse pehle, taaki Render ko port jaldi mil jaye.
    health_runner = await start_health_server()
    await bot.start()
    me = await bot.get_me()
    global BOT_ID, BOT_USERNAME
    BOT_ID, BOT_USERNAME = me.id, me.username
    log.info("Bot start ho gaya: @%s", me.username)
    await calls.start()  # assistant account bhi isi se start hota hai
    a_me = await assistant.get_me()
    log.info("Assistant start ho gaya: %s (id=%s)", a_me.first_name, a_me.id)
    log.info("Music bot ready hai. Group mein voice chat start karke /play karo.")
    try:
        await idle()
    finally:
        await bot.stop()
        if health_runner is not None:
            await health_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
