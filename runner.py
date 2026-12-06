"""Runner: pipeline ponta a ponta VOD → clip → revisão → publicação."""

import asyncio
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from config import settings
from db import store
from detection import opus_clip
from processing import branding, captions, ffmpeg_utils
from publishing import instagram, tiktok

# Event loop do bot — definido em main()
_bot_loop: asyncio.AbstractEventLoop | None = None

# Revisões pendentes: clip_id → (threading.Event, resultado)
_review_events: dict[int, threading.Event] = {}
_review_results: dict[int, str] = {}

_executor = ThreadPoolExecutor(max_workers=2)


# ──────────────────────────────────────────────────────────────────────────────
# Pipeline VOD
# ──────────────────────────────────────────────────────────────────────────────

def _get_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True,
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def _notify(text: str) -> None:
    """Manda mensagem no Telegram de dentro de uma thread síncrona."""
    if _bot_loop is None:
        return
    coro = _send_message(text)
    asyncio.run_coroutine_threadsafe(coro, _bot_loop).result(timeout=15)


async def _send_message(text: str) -> None:
    bot = Bot(settings.TELEGRAM_TOKEN)
    await bot.initialize()
    await bot.send_message(chat_id=settings.TELEGRAM_CHAT_ID, text=text)
    await bot.shutdown()


def _send_for_review(clip_id: int, download_url: str, title: str, score: float, channel: str) -> str:
    """Envia clip para revisão e aguarda ✅/❌ (ou auto-aprova em 5 min)."""
    event = threading.Event()
    _review_events[clip_id] = event
    _review_results.pop(clip_id, None)

    keyboard = [[
        InlineKeyboardButton("✅ Aprovar", callback_data=f"approve_{clip_id}"),
        InlineKeyboardButton("❌ Rejeitar", callback_data=f"reject_{clip_id}"),
    ]]
    caption = (
        f"📹 [{channel.upper()}] {title}\n"
        f"⭐ Score: {score}/100\n\n"
        f"Auto-aprova em 5 min se não responder."
    )

    if _bot_loop is None:
        return "approved"

    async def _send():
        bot = Bot(settings.TELEGRAM_TOKEN)
        await bot.initialize()
        try:
            await bot.send_video(
                chat_id=settings.TELEGRAM_CHAT_ID,
                video=download_url,
                caption=caption,
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        except Exception:
            await bot.send_message(
                chat_id=settings.TELEGRAM_CHAT_ID,
                text=caption,
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        await bot.shutdown()

    asyncio.run_coroutine_threadsafe(_send(), _bot_loop).result(timeout=30)

    event.wait(timeout=300)
    _review_events.pop(clip_id, None)
    return _review_results.pop(clip_id, "approved")


def process_vod(url: str, channel: str) -> list[str]:
    """VOD → clips → revisão → publica no TikTok e Instagram."""
    post_ids: list[str] = []

    _notify(f"⏳ Buscando clips em: {url}")

    try:
        clips = opus_clip.get_clips(url)
    except Exception as e:
        _notify(f"❌ VOD inacessível: {url}\n{e}")
        return []

    if not clips:
        _notify(f"⚠️ Nenhum clip encontrado (duração 25–50s) em: {url}")
        return []

    _notify(f"✂️ {len(clips)} clip(s) encontrado(s). Iniciando revisão…")

    for clip in clips:
        clip_id = None
        try:
            clip_id = store.save_clip(clip["download_url"], channel, clip["score"])
            store.update_clip_status(clip_id, "pending")

            decision = _send_for_review(
                clip_id, clip["download_url"], clip["title"], clip["score"], channel
            )

            if decision == "rejected":
                store.update_clip_status(clip_id, "rejected")
                continue

            store.update_clip_status(clip_id, "approved")
            video_path = ffmpeg_utils.download_and_crop(
                clip["download_url"], clip["start"], clip["end"], channel
            )
            video_path = captions.transcribe_and_burn(video_path)
            video_path = branding.add_watermark(video_path, channel)

            if _get_duration(video_path) < 15:
                store.update_clip_status(clip_id, "failed")
                continue

            tiktok_id = None
            try:
                tiktok_id = tiktok.post_video(video_path, clip["title"], channel)
                store.save_post(clip_id, "tiktok", tiktok_id)
            except Exception as e:
                store.update_clip_status(clip_id, "failed")
                _notify(f"⚠️ TikTok falhou no clip {clip_id}: {e}")
                post_ids.append(f"tiktok_failed:{clip_id}")

            try:
                ig_id = instagram.post_reel(_local_to_url(video_path), clip["title"], channel)
                store.save_post(clip_id, "instagram", ig_id)
                store.update_clip_status(clip_id, "posted")
                if tiktok_id:
                    post_ids.append(tiktok_id)
                post_ids.append(ig_id)
            except Exception:
                pass

        except Exception as e:
            if clip_id is not None:
                store.update_clip_status(clip_id, "failed")
            _notify(f"❌ Erro no clip {clip_id}: {e}")
            continue

    _notify(f"🏁 Pronto! {len(post_ids)} publicação(ões) concluída(s).")
    return post_ids


run_vod = process_vod


# ──────────────────────────────────────────────────────────────────────────────
# Bot Telegram
# ──────────────────────────────────────────────────────────────────────────────

CHANNELS = ["games", "irl", "ufc"]
CHANNEL_LABELS = {"games": "🎮 Games", "irl": "🎙️ IRL", "ufc": "🥊 UFC"}


async def _cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Clipper pronto! Manda a URL de um YouTube ou Twitch e eu escolho o canal."
    )


async def _handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip()
    if not text.startswith("http"):
        return
    url = text.split()[0]
    keyboard = [[InlineKeyboardButton(CHANNEL_LABELS[ch], callback_data=f"ch:{ch}:{url}") for ch in CHANNELS]]
    await update.message.reply_text("Qual canal?", reply_markup=InlineKeyboardMarkup(keyboard))


async def _handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("ch:"):
        _, channel, url = data.split(":", 2)
        await query.edit_message_text(
            f"⏳ [{channel.upper()}] Enviando para Opus Clip… pode demorar 10–15 min."
        )
        asyncio.get_running_loop().run_in_executor(_executor, process_vod, url, channel)

    elif data.startswith("approve_") or data.startswith("reject_"):
        action, clip_id_str = data.split("_", 1)
        clip_id = int(clip_id_str)
        if clip_id in _review_events:
            _review_results[clip_id] = "approved" if action == "approve" else "rejected"
            _review_events[clip_id].set()
        label = "✅ Aprovado" if action == "approve" else "❌ Rejeitado"
        try:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(label)
        except Exception:
            pass


# ──────────────────────────────────────────────────────────────────────────────
# Entrypoint
# ──────────────────────────────────────────────────────────────────────────────

PUBLIC_BASE_URL = "https://victor-clipper.ih9bsx.easypanel.host"


def _local_to_url(video_path: str) -> str:
    """Converte caminho local em URL pública servida pelo próprio runner."""
    rel = Path(video_path).relative_to(settings.CLIPS_DIR)
    return f"{PUBLIC_BASE_URL}/clips/{rel.as_posix()}"


if __name__ == "__main__":
    # Servidor HTTP: health check + serve arquivos de /app/clips/
    class _Health(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/clips/"):
                rel = self.path[len("/clips/"):]
                file_path = Path(settings.CLIPS_DIR) / rel
                if file_path.is_file():
                    self.send_response(200)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Content-Length", str(file_path.stat().st_size))
                    self.end_headers()
                    with open(file_path, "rb") as f:
                        self.wfile.write(f.read())
                else:
                    self.send_response(404)
                    self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")

        def log_message(self, *a):
            pass

    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 8080), _Health).serve_forever(), daemon=True).start()

    # Captura o event loop do bot para uso nas threads
    _bot_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_bot_loop)

    app = (
        Application.builder()
        .token(settings.TELEGRAM_TOKEN)
        .build()
    )
    app.add_handler(CommandHandler("start", _cmd_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _handle_url))
    app.add_handler(CallbackQueryHandler(_handle_callback))

    print("Clipper ready on :8080 — bot Telegram ativo.")
    app.run_polling(close_loop=False)
