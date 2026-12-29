# Bahez MP3 Downloader

Standalone Telegram MP3 bot. Send it a public media URL, use `/mp3 <link>`, or upload an audio/video file to convert it to MP3.

Some YouTube links may require sign-in and cannot be fetched by the Railway worker. The bot does not use account cookies; upload a file you are authorized to use instead.

## Railway setup

- Builder: Nixpacks
- Start command: `python mp3_bot.py`
- Required service variable: `TOKEN` from a separate Telegram bot created with BotFather.

The service needs its own BotFather bot identity and token. Do not reuse the video bot's token because Telegram only permits one polling connection per bot.

Nixpacks installs FFmpeg from `nixpacks.toml`; yt-dlp uses it for MP3 conversion.

Never commit bot tokens or cookie files.
