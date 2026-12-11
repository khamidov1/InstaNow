import asyncio
import logging
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiohttp import web
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
MAX_CONCURRENT = max(1, min(3, int(os.getenv("MAX_CONCURRENT", "1"))))
COOKIES = os.getenv("INSTAGRAM_COOKIES", "")
MAX_BYTES = 45 * 1024 * 1024
MAX_FILES = 10
URL = re.compile(r"https?://(?:www\.|m\.)?instagram\.com/(?:p|reel|reels|tv|share(?:/reel)?)/[A-Za-z0-9_-]+/?(?:\?[^\s]*)?|https?://(?:www\.|m\.)?instagram\.com/stories/[A-Za-z0-9._]+/[0-9]+/?(?:\?[^\s]*)?", re.I)
sem = asyncio.Semaphore(MAX_CONCURRENT)
dp = Dispatcher()
log = logging.getLogger("instabot")


def link_only(text: str | None) -> str | None:
    # Never remove a message containing other text or multiple links.
    value = (text or "").strip()
    if not URL.fullmatch(value):
        return None
    u = urlsplit(value)
    return "https://www.instagram.com" + u.path


async def command(*args: str, timeout: int = 100) -> bool:
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.DEVNULL,
                                                stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        proc.kill()
        await proc.wait()
        task = asyncio.current_task()
        if task is not None and task.cancelling():
            raise
        return False
    return proc.returncode == 0


async def direct_reel_url(url: str, folder: Path) -> str | None:
    # Only reels are sent this way, so multi-item posts keep their original behavior.
    if not re.search(r"/(?:reel|reels)/", url, re.I):
        return None
    args = ["yt-dlp", "--ignore-config", "--no-warnings", "--no-playlist",
            "--socket-timeout", "10", "--retries", "0", "-f", "best[ext=mp4]/best",
            "--get-url"]
    if COOKIES and Path(COOKIES).is_file():
        cookie_copy = folder / "cookies.txt"
        shutil.copyfile(COOKIES, cookie_copy)
        args += ["--cookies", str(cookie_copy)]
    proc = await asyncio.create_subprocess_exec(
        *args, "--", url, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        output, _ = await asyncio.wait_for(proc.communicate(), timeout=20)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return None
    except asyncio.CancelledError:
        proc.kill()
        await proc.wait()
        raise
    lines = output.decode("utf-8", errors="replace").strip().splitlines()
    if proc.returncode != 0 or len(lines) != 1:
        return None
    candidate = urlsplit(lines[0])
    if candidate.scheme != "https" or not candidate.hostname or candidate.username or candidate.password:
        return None
    return lines[0]


async def download(url: str, folder: Path) -> list[Path]:
    args = ["yt-dlp", "--ignore-config", "--no-warnings", "--no-progress", "--no-part",
            "--socket-timeout", "15", "--retries", "1", "--concurrent-fragments", "8", "--max-filesize", str(MAX_BYTES),
            "--playlist-end", str(MAX_FILES), "--restrict-filenames", "--no-write-thumbnail",
            "-f", "best[ext=mp4]/best", "-o", str(folder / "%(autonumber)03d_%(id)s.%(ext)s")]
    if COOKIES and Path(COOKIES).is_file():
        # yt-dlp may refresh cookie files; copy into temporary writable directory.
        cookie_copy = folder / "cookies.txt"
        shutil.copyfile(COOKIES, cookie_copy)
        args += ["--cookies", str(cookie_copy)]
    # aria2 splits direct HTTP media into parallel connections; native handles HLS/DASH.
    fast_args = ["--downloader", "http,https:aria2c", "--downloader", "dash,m3u8:native",
                 "--downloader-args", "aria2c:--max-connection-per-server=16 --split=16 --min-split-size=1M --file-allocation=none --allow-overwrite=true --auto-file-renaming=false"]
    success = await command(*args, *fast_args, "--", url)
    if not success:
        # Some servers reject multi-connection downloads. Retry cleanly with yt-dlp.
        for item in folder.iterdir():
            if item.is_file() and item.name != "cookies.txt":
                item.unlink()
        log.info("Parallel download failed; retrying with native downloader")
        success = await command(*args, "--", url)
    result = media_files(folder) if success else []
    # Instagram photo posts are not supported consistently by yt-dlp.
    if not result and re.search(r"/p/", url):
        shortcode = urlsplit(url).path.strip("/").split("/")[1]
        await command("python", "photo.py", shortcode, str(folder), timeout=60)
        result = media_files(folder)
    if not result or len(result) > MAX_FILES or any(x.stat().st_size > MAX_BYTES for x in result):
        return []
    return result


def media_files(folder: Path) -> list[Path]:
    return sorted(x for x in folder.rglob("*") if x.is_file() and x.suffix.lower() in {".mp4", ".jpg", ".jpeg", ".png", ".webp"})


async def send_upload_status(message: Message, business_connection_id: str | None, seconds: float) -> None:
    text = f"Yuklash: {seconds:.1f} soniyada yakunlandi."
    if message.bot is None:
        return
    if business_connection_id:
        await message.bot.send_message(
            chat_id=message.chat.id,
            text=text,
            business_connection_id=business_connection_id,
        )
    else:
        await message.reply(text)


async def process(message: Message, business: bool):
    url = link_only(message.text)
    if not url or message.from_user is None or message.sender_business_bot or message.bot is None:
        return
    business_connection_id: str | None = None
    if business:
        business_connection_id = message.business_connection_id
        if business_connection_id is None:
            return
        try:
            connection = await message.bot.get_business_connection(business_connection_id)
        except TelegramAPIError:
            log.exception("Cannot retrieve business connection")
            return
        if not connection.is_enabled or message.from_user.id != connection.user.id:
            return
    elif not OWNER_ID or message.from_user.id != OWNER_ID:
        return
    if sem.locked():
        if not business:
            await message.reply("Bot band, birozdan keyin qayta yuboring.")
        return
    request_started = time.monotonic()
    async with sem:
        with tempfile.TemporaryDirectory(prefix="ig_") as tmp:
            try:
                started = time.monotonic()
                direct_url = await direct_reel_url(url, Path(tmp))
                if direct_url:
                    try:
                        if business:
                            if business_connection_id is None:
                                return
                            await message.bot.send_video(
                                video=direct_url,
                                supports_streaming=True,
                                chat_id=message.chat.id,
                                business_connection_id=business_connection_id,
                            )
                        else:
                            await message.bot.send_video(
                                video=direct_url,
                                supports_streaming=True,
                                chat_id=message.chat.id,
                            )
                    except TelegramBadRequest:
                        log.info("Telegram direct URL rejected; downloading normally")
                    else:
                        total_seconds = time.monotonic() - request_started
                        log.info("Direct reel delivery: %.1f seconds", total_seconds)
                        await send_upload_status(message, business_connection_id, total_seconds)
                        if business:
                            if business_connection_id is None:
                                return
                            await message.bot.delete_business_messages(
                                business_connection_id=business_connection_id,
                                message_ids=[message.message_id])
                        elif message.chat.type != "private":
                            await message.delete()
                        return
                started = time.monotonic()
                media = await download(url, Path(tmp))
                log.info("Instagram download: %.1f seconds, %d file(s)", time.monotonic() - started, len(media))
                if not media:
                    if not business:
                        await message.reply("Yuklab bo'lmadi. Havola, akkauntga kirish yoki fayl hajmini tekshiring.")
                    return
                started = time.monotonic()
                for file in media:
                    if file.suffix.lower() == ".mp4":
                        if business:
                            if business_connection_id is None:
                                return
                            await message.bot.send_video(
                                video=FSInputFile(file),
                                supports_streaming=True,
                                chat_id=message.chat.id,
                                business_connection_id=business_connection_id,
                            )
                        else:
                            await message.bot.send_video(
                                video=FSInputFile(file),
                                supports_streaming=True,
                                chat_id=message.chat.id,
                            )
                    else:
                        # Document preserves the original image quality.
                        if business:
                            if business_connection_id is None:
                                return
                            await message.bot.send_document(
                                document=FSInputFile(file),
                                chat_id=message.chat.id,
                                business_connection_id=business_connection_id,
                            )
                        else:
                            await message.bot.send_document(
                                document=FSInputFile(file),
                                chat_id=message.chat.id,
                            )
                total_seconds = time.monotonic() - request_started
                log.info("Telegram upload: %.1f seconds, %d file(s)", total_seconds, len(media))
                await send_upload_status(
                    message,
                    business_connection_id if business else None,
                    total_seconds,
                )
                # Delete only after every media item has been sent successfully.
                if business:
                    if business_connection_id is None:
                        return
                    await message.bot.delete_business_messages(business_connection_id=business_connection_id, message_ids=[message.message_id])
                elif message.chat.type != "private":
                    await message.delete()
            except (TelegramAPIError, OSError, ValueError):
                log.exception("Download or sending failed; original message retained if possible")


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Instagram post, reel yoki story havolasini alohida xabarda yuboring. Business rejimida faqat ulangan hisob egasi yuborgan havolalar qayta ishlanadi.")


@dp.business_message()
async def business_message(message: Message):
    await process(message, True)


@dp.message(F.text)
async def ordinary_message(message: Message):
    await process(message, False)


async def health(request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def main():
    if not TOKEN or TOKEN == "123456:REPLACE_ME":
        raise RuntimeError("BOT_TOKEN ni .env faylga kiriting")
    bot = Bot(TOKEN)

    app = web.Application()
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    log.info("Keep-alive HTTP server listening on port %d", port)

    try:
        await dp.start_polling(bot, allowed_updates=["message", "business_connection", "business_message"], handle_as_tasks=True)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    asyncio.run(main())
