# Bahez MP3 Downloader

Standalone Telegram MP3 bot. Send it a public music or video URL, or use `/mp3 <link>`.

## Railway setup

- Builder: Nixpacks
- Start command: `python mp3_bot.py`
- Required service variable: `TOKEN` from a separate Telegram bot created with BotFather.

The service needs its own BotFather bot identity and token. Do not reuse the video bot's token because Telegram only permits one polling connection per bot.

Nixpacks installs FFmpeg from `nixpacks.toml`; yt-dlp uses it for MP3 conversion.

Never commit bot tokens or cookie files.
