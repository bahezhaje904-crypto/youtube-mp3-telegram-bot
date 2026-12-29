"""Standalone Telegram MP3 downloader entry point."""

import asyncio
import logging
import os
import re
import uuid
from pathlib import Path

import yt_dlp
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters


logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
)
logger = logging.getLogger("mp3_bot")

TOKEN = os.getenv("TOKEN")
if not TOKEN:
    raise RuntimeError("Missing TOKEN environment variable. Add TOKEN in Railway Variables.")

DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "downloads"))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_TELEGRAM_SIZE = 49 * 1024 * 1024

WELCOME_TEXT = """🎵 Welcome to Bahez MP3 Downloader!
👋 Hello! I’m your personal music downloader bot.

📥 How to use: Simply send me a music or video link, and I’ll convert it into an MP3 audio file and send it directly to you.

⚡ Fast • Easy • High Quality
━━━━━━━━━━━━━━
🎵 بەخێربێیت بۆ Bahez MP3 Downloader!
👋 سڵاو! من بۆتی تایبەتی داگرتنی گۆرانی و دەنگم.

📥 چۆن بەکارم بهێنیت؟
تەنها لینکی گۆرانی یان ڤیدیۆکە بنێرە، من دەیکەمە فایلێکی MP3 و ڕاستەوخۆ بۆتی دەنێرم. 🎧

⚡ خێرا • ئاسان • کوالێتی بەرز
━━━━━━━━━━━━━━
❤️ Enjoy Your Music!
Created by Bahez Haje"""


def extract_url(text):
    matches = re.findall(r"https?://[^\s<>]+", text or "")
    if not matches:
        return None
    return matches[0].rstrip(".,!?;:)]}")


def download_mp3(url):
    output_template = str(DOWNLOAD_DIR / f"{uuid.uuid4().hex}.%(ext)s")
    options = {
        "outtmpl": output_template,
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 3,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }

    with yt_dlp.YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)
        source_path = Path(downloader.prepare_filename(info))
        mp3_path = source_path.with_suffix(".mp3")

    if not mp3_path.is_file():
        raise FileNotFoundError("yt-dlp finished without creating an MP3 file")
    return mp3_path


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(WELCOME_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Send a public music or video link and I’ll return an MP3. "
        "You can also use /mp3 <link>."
    )


async def handle_mp3(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    text = " ".join(context.args) if context.args else message.text
    url = extract_url(text)
    if not url:
        await message.reply_text("Send a public media link or use /mp3 <link>.")
        return

    await message.reply_text("Downloading and converting to MP3… ⏳")
    try:
        await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.UPLOAD_AUDIO)
        audio_path = await asyncio.to_thread(download_mp3, url)
        if audio_path.stat().st_size > MAX_TELEGRAM_SIZE:
            await message.reply_text("This MP3 is too large for Telegram to send.")
            return

        with audio_path.open("rb") as audio_file:
            await message.reply_audio(
                audio=audio_file,
                filename=audio_path.name,
                title=audio_path.stem,
            )
    except Exception as error:
        logger.exception("MP3 download failed")
        await message.reply_text(
            "I couldn’t download that link. Please try a public link that allows downloads."
        )
    finally:
        if "audio_path" in locals():
            audio_path.unlink(missing_ok=True)


async def handle_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Telegram update failed: %s", context.error)


def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("mp3", handle_mp3))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_mp3))
    app.add_error_handler(handle_error)
    logger.info("MP3 bot starting Telegram polling")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
