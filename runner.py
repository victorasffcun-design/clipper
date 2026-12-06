"""Runner: pipeline ponta a ponta VOD → clip → revisão → publicação."""

import asyncio
import subprocess

from config import settings
from db import store
from detection import opus_clip
from processing import branding, captions, ffmpeg_utils
from publishing import instagram, tiktok
from review import telegram_bot


def _get_duration(video_path: str) -> float:
    """Return video duration in seconds using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "quiet",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            video_path,
        ],
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def process_vod(url: str, channel: str) -> list[str]:
    """Processa um VOD: detecta → salva → revisa → processa → publica.

    Args:
        url: URL do VOD (Twitch, YouTube, …).
        channel: canal de destino ("games", "irl" ou "ufc").

    Returns:
        Lista de post_ids publicados (tiktok + instagram por clip aprovado).
    """
    post_ids: list[str] = []

    try:
        clips = opus_clip.get_clips(url)
    except Exception as e:
        from telegram import Bot

        async def _notify():
            bot = Bot(settings.TELEGRAM_TOKEN)
            await bot.initialize()
            await bot.send_message(
                chat_id=settings.TELEGRAM_CHAT_ID,
                text=f"❌ VOD inacessível: {url}\n{e}",
            )
            await bot.shutdown()

        asyncio.run(_notify())
        return []

    for clip in clips:
        clip_id = None
        try:
            clip_id = store.save_clip(clip["download_url"], channel, clip["score"])
            store.update_clip_status(clip_id, "pending")

            decision = telegram_bot.send_for_review(
                clip_id,
                clip["download_url"],
                clip["title"],
                clip["score"],
                channel,
            )

            if decision == "rejected":
                store.update_clip_status(clip_id, "rejected")
                continue

            # Aprovado: baixa e processa o clip
            store.update_clip_status(clip_id, "approved")
            video_path = ffmpeg_utils.download_and_crop(
                clip["download_url"], clip["start"], clip["end"], channel
            )

            video_path = captions.transcribe_and_burn(video_path)
            video_path = branding.add_watermark(video_path, channel)

            # Safety net: descarta clips que ficaram curtos APÓS processamento completo
            duration = _get_duration(video_path)
            if duration < 15:
                store.update_clip_status(clip_id, "failed")
                continue

            tiktok_id = None
            try:
                tiktok_id = tiktok.post_video(video_path, clip["title"], channel)
                store.save_post(clip_id, "tiktok", tiktok_id)
            except Exception:
                store.update_clip_status(clip_id, "failed")
                post_ids.append(f"tiktok_failed:{clip_id}")

            try:
                ig_id = instagram.post_reel(video_path, clip["title"], channel)
                store.save_post(clip_id, "instagram", ig_id)
                store.update_clip_status(clip_id, "posted")
                if tiktok_id:
                    post_ids.append(tiktok_id)
                post_ids.append(ig_id)
            except Exception:
                pass

        except Exception:
            if clip_id is not None:
                store.update_clip_status(clip_id, "failed")
            continue

    return post_ids


# Alias mantido para compatibilidade com o brief do controller
run_vod = process_vod


if __name__ == "__main__":
    import time
    import threading
    from http.server import HTTPServer, BaseHTTPRequestHandler

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        def log_message(self, *args):
            pass  # silencia logs de acesso

    def _serve():
        HTTPServer(("0.0.0.0", 8080), HealthHandler).serve_forever()

    threading.Thread(target=_serve, daemon=True).start()
    print("Clipper ready on :8080. Use run_vod(url, channel) to process a VOD.")
    while True:
        time.sleep(3600)
