
"""Standalone Telegram MP3 downloader entry point."""

import asyncio
import logging
import os
import re
import subprocess
import uuid
from pathlib import Path

import yt_dlp
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("mp3_bot")

# --------------------------------------------------
# ENVIRONMENT VARIABLES
# --------------------------------------------------

TOKEN = os.getenv("TOKEN")

if not TOKEN:
    raise RuntimeError(
        "Missing TOKEN environment variable. Add TOKEN in Railway Variables."
    )

# Read Railway cookies variable
cookies = os.getenv("COOKIES_TXT", "")
COOKIE_FILE = None

if cookies.strip():
    COOKIE_FILE = "/tmp/cookies.txt"

    with open(COOKIE_FILE, "w", encoding="utf-8") as f:
        f.write(cookies.strip() + "\n")

    logger.info("YouTube cookies loaded successfully.")
else:
    logger.warning("COOKIES_TXT is not configured. Downloads will run without cookies.")

# --------------------------------------------------
# DOWNLOAD SETTINGS
# --------------------------------------------------

DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "downloads"))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_TELEGRAM_SIZE = 49 * 1024 * 1024
MAX_TELEGRAM_DOWNLOAD_SIZE = 19 * 1024 * 1024

# --------------------------------------------------
# WELCOME MESSAGE
# --------------------------------------------------

WELCOME_TEXT = """🎵 Welcome to Bahez MP3 Downloader!

👋 Hello! I'm your personal music downloader bot.

📥 HOW TO USE:
Simply send me a public music or video link.
I'll download it, convert it into MP3, and send the audio directly back to you.

⚡ Fast • Easy • High Quality

━━━━━━━━━━━━━━━━━━

🎵 بەخێربێیت بۆ Bahez MP3 Downloader!

👋 سڵاو! من بۆتی تایبەتی داگرتنی گۆرانی و دەنگم.

📥 چۆن بەکارم بهێنیت؟

تەنها لینکی گۆرانی یان ڤیدیۆکە بنێرە.
من دایدەگرم، دەیکەمە فایلێکی MP3 و ڕاستەوخۆ بۆتی دەنێرم. 🎧

⚡ خێرا • ئاسان • کوالێتی بەرز

━━━━━━━━━━━━━━━━━━

❤️ Enjoy Your Music!

Created by Bahez Haje
"""

# --------------------------------------------------
# URL EXTRACTION
# --------------------------------------------------

def extract_url(text):
    matches = re.findall(r"https?://[^\s<>]+", text or "")

    if not matches:
        return None

    return matches[0].rstrip(".,!?;:)]}")


# --------------------------------------------------
# DOWNLOAD MP3
# --------------------------------------------------

def download_mp3(url):
    output_template = str(
        DOWNLOAD_DIR / f"{uuid.uuid4().hex}.%(ext)s"
    )

    options = {
        "outtmpl": output_template,
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 3,
        "socket_timeout": 30,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }

    # IMPORTANT: Connect Railway cookies to yt-dlp
    if COOKIE_FILE:
        options["cookiefile"] = COOKIE_FILE

    with yt_dlp.YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)

        source_path = Path(downloader.prepare_filename(info))
        mp3_path = source_path.with_suffix(".mp3")

    if not mp3_path.is_file():
        raise FileNotFoundError(
            "yt-dlp finished without creating an MP3 file"
        )

    return mp3_path


# --------------------------------------------------
# CONVERT UPLOADED AUDIO / VIDEO
# --------------------------------------------------

def convert_uploaded_file(input_path):
    mp3_path = input_path.with_suffix(".mp3")

    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(mp3_path),
        ],
        check=True,
        capture_output=True,
        timeout=900,
    )

    if not mp3_path.is_file():
        raise FileNotFoundError(
            "FFmpeg finished without creating an MP3 file"
        )

    return mp3_path


# --------------------------------------------------
# START COMMAND
# --------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(WELCOME_TEXT)


# --------------------------------------------------
# HELP COMMAND
# --------------------------------------------------

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "🎵 Bahez MP3 Downloader\n\n"
        "Send me a public music or video link.\n"
        "I'll convert it into MP3 and send it back. 🎧\n\n"
        "You can also use:\n"
        "/mp3 <link>\n\n"
        "Or upload an audio/video file directly."
    )


# --------------------------------------------------
# HANDLE MP3 DOWNLOAD
# --------------------------------------------------

async def handle_mp3(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message

    text = " ".join(context.args) if context.args else message.text
    url = extract_url(text)

    if not url:
        await message.reply_text(
            "📥 Please send a valid public music or video link."
        )
        return

    await message.reply_text(
        "⏳ Downloading and converting to MP3...\n"
        "Please wait!"
    )

    audio_path = None

    try:
        audio_path = await asyncio.to_thread(
            download_mp3, url
        )

        if audio_path.stat().st_size > MAX_TELEGRAM_SIZE:
            await message.reply_text(
                "❌ This MP3 is too large for Telegram to send."
            )
            return

        with audio_path.open("rb") as audio_file:
            await message.reply_audio(
                audio=audio_file,
                filename=audio_path.name,
                title=audio_path.stem,
            )

        logger.info("MP3 successfully sent to Telegram.")

    except Exception as error:
        logger.exception("MP3 download failed")

        detail = str(error).lower()

        if (
            "sign in to confirm" in detail
            or "not a bot" in detail
            or "cookies" in detail
        ):
            reply = (
                "⚠️ YouTube requires valid cookies or additional verification.\n\n"
                "Please check your Railway COOKIES_TXT variable "
                "and make sure your cookies are valid."
            )
        else:
            reply = (
                "❌ I couldn't download this link.\n\n"
                "Please try another public link."
            )

        await message.reply_text(reply)

    finally:
        if audio_path:
            audio_path.unlink(missing_ok=True)


# --------------------------------------------------
# HANDLE UPLOADED FILES
# --------------------------------------------------

async def handle_uploaded_media(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message

    media = (
        message.audio
        or message.voice
        or message.video
        or message.document
    )

    if media is None:
        return

    mime_type = (
        getattr(media, "mime_type", None) or ""
    ).lower()

    if message.document and not (
        mime_type.startswith("audio/")
        or mime_type.startswith("video/")
    ):
        await message.reply_text(
            "❌ Please upload an audio or video file."
        )
        return

    if (
        media.file_size
        and media.file_size > MAX_TELEGRAM_DOWNLOAD_SIZE
    ):
        await message.reply_text(
            "❌ This upload is too large. Please send a smaller file."
        )
        return

    input_path = DOWNLOAD_DIR / f"{uuid.uuid4().hex}.upload"
    output_path = input_path.with_suffix(".mp3")

    await message.reply_text(
        "⏳ Converting your file to MP3..."
    )

    try:
        telegram_file = await context.bot.get_file(media.file_id)

        await telegram_file.download_to_drive(
            custom_path=input_path
        )

        audio_path = await asyncio.to_thread(
            convert_uploaded_file, input_path
        )

        if audio_path.stat().st_size > MAX_TELEGRAM_SIZE:
            await message.reply_text(
                "❌ This MP3 is too large for Telegram."
            )
            return

        with audio_path.open("rb") as audio_file:
            await message.reply_audio(
                audio=audio_file,
                filename=f"{audio_path.stem}.mp3",
                title="Converted audio",
            )

    except Exception:
        logger.exception("Uploaded media conversion failed")

        await message.reply_text(
            "❌ I couldn't convert this file. Please try another file."
        )

    finally:
        input_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)


# --------------------------------------------------
# ERROR HANDLER
# --------------------------------------------------

async def handle_error(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    logger.error(
        "Telegram update failed: %s",
        context.error,
    )


# --------------------------------------------------
# MAIN BOT
# --------------------------------------------------

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("mp3", handle_mp3)
    )

    app.add_handler(
        MessageHandler(
            filters.AUDIO
            | filters.VOICE
            | filters.VIDEO
            | filters.Document.ALL,
            handle_uploaded_media,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_mp3,
        )
    )

    app.add_error_handler(handle_error)

    logger.info("Bahez MP3 Downloader starting...")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
