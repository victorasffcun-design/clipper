import asyncio
import os
import threading

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, ContextTypes

from config import settings
from db.store import update_clip_status

# Module-level pending reviews: clip_id -> (threading.Event, result)
_pending_events: dict[int, threading.Event] = {}
_pending_results: dict[int, str] = {}


async def _run_review(
    clip_id: int,
    video_path: str,
    title: str,
    score: float,
    channel: str,
    timeout_s: int,
) -> None:
    """Initializes the app, sends the clip for review, waits for a callback or timeout."""

    async def _callback_handler(
        update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        query = update.callback_query
        parts = query.data.split("_", 1)
        action, cb_id = parts[0], int(parts[1])
        await query.answer()
        # Silently ignore late/unrecognised callbacks.
        if cb_id in _pending_events:
            _pending_results[cb_id] = "approved" if action == "approve" else "rejected"
            _pending_events[cb_id].set()

    app = ApplicationBuilder().token(settings.TELEGRAM_TOKEN).build()
    app.add_handler(CallbackQueryHandler(_callback_handler))

    keyboard = [[
        InlineKeyboardButton("✅ Aprovar", callback_data=f"approve_{clip_id}"),
        InlineKeyboardButton("❌ Rejeitar", callback_data=f"reject_{clip_id}"),
    ]]
    caption = (
        f"📹 [{channel.upper()}] — {title}\n"
        f"⭐ Score: {score}/100\n\n"
        f"Postando automaticamente em {timeout_s // 60}min se não responder."
    )
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Initialize before any bot call (PTB 20.x requirement).
    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    try:
        if os.path.isfile(video_path) or video_path.startswith("http"):
            await app.bot.send_video(
                chat_id=settings.TELEGRAM_CHAT_ID,
                video=video_path,
                caption=caption,
                reply_markup=reply_markup,
            )
        else:
            await app.bot.send_message(
                chat_id=settings.TELEGRAM_CHAT_ID,
                text=caption,
                reply_markup=reply_markup,
            )

        # Wait for a callback (or let timeout expire).
        event = _pending_events[clip_id]
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, lambda: event.wait(timeout_s))
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


def send_for_review(
    clip_id: int,
    video_path: str,
    title: str,
    score: float,
    channel: str,
    timeout_s: int = 300,
) -> str:
    """Envia clip para revisão no Telegram via inline buttons.

    Bloqueia até o usuário clicar Aprovar/Rejeitar ou o timeout expirar.
    Retorna 'approved' ou 'rejected'.
    Se timeout → retorna 'approved' automaticamente.
    """
    event = threading.Event()
    _pending_events[clip_id] = event
    _pending_results.pop(clip_id, None)

    asyncio.run(_run_review(clip_id, video_path, title, score, channel, timeout_s))

    _pending_events.pop(clip_id, None)
    result = _pending_results.pop(clip_id, "approved")
    update_clip_status(clip_id, result)
    return result
