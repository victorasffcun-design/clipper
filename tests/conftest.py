import pytest
from unittest.mock import MagicMock

from db import store


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Aponta o store para um SQLite temporário isolado por teste.

    Usa arquivo (e não ':memory:') porque cada chamada do store abre uma
    conexão nova, e um banco em memória se perderia entre elas.
    """
    path = tmp_path / "test_clipper.db"
    monkeypatch.setattr(store, "DB_PATH", str(path))
    return path


@pytest.fixture
def mock_bot(monkeypatch):
    """Substitui ApplicationBuilder por um mock controlável.

    Métodos disponíveis:
      simulate_callback(action)   — agenda "approve" ou "reject" ao próximo poll
      simulate_timeout()          — nenhum callback (timeout natural)
      simulate_late_callback()    — callback com clip_id errado (ignorado)
    """
    from unittest.mock import AsyncMock, MagicMock

    class _State:
        def __init__(self):
            self._action = None   # "approve" | "reject" | None
            self._late = False

        def simulate_callback(self, action: str):
            self._action = action
            self._late = False

        def simulate_timeout(self):
            self._action = None
            self._late = False

        def simulate_late_callback(self):
            self._action = None
            self._late = True

    state = _State()

    class _MockUpdater:
        def __init__(self, app):
            self._app = app

        async def start_polling(self, **kwargs):
            if self._app._state._late:
                # Deliver with a clip_id that won't be in _pending_events
                await self._app._deliver_callback("approve", 99999)
            elif self._app._state._action is not None:
                from review import telegram_bot as tb
                pending = list(tb._pending_events.keys())
                if pending:
                    await self._app._deliver_callback(
                        self._app._state._action, pending[-1]
                    )

        async def stop(self):
            pass

    class _MockApp:
        def __init__(self, s):
            self._state = s
            self._handlers = []
            msg = MagicMock()
            msg.message_id = 42
            self.bot = MagicMock()
            self.bot.send_message = AsyncMock(return_value=msg)
            self.bot.send_video = AsyncMock(return_value=msg)
            self.updater = _MockUpdater(self)

        def add_handler(self, handler):
            self._handlers.append(handler)

        async def initialize(self):
            pass

        async def start(self):
            pass

        async def stop(self):
            pass

        async def shutdown(self):
            pass

        async def _deliver_callback(self, action: str, clip_id: int):
            update = MagicMock()
            update.callback_query = MagicMock()
            update.callback_query.callback_data = f"{action}_{clip_id}"
            update.callback_query.answer = AsyncMock()
            context = MagicMock()
            context.application = self
            for handler in self._handlers:
                await handler.callback(update, context)

    class _MockBuilder:
        def token(self, t):
            return self

        def build(self):
            return _MockApp(state)

    monkeypatch.setattr(
        "review.telegram_bot.ApplicationBuilder", lambda: _MockBuilder()
    )
    monkeypatch.setattr(
        "review.telegram_bot.update_clip_status", lambda *a, **kw: None
    )

    return state


_DEFAULT_CLIP = {
    "start": 0,
    "end": 40,
    "score": 85.0,
    "title": "Test Clip",
    "download_url": "http://cdn/clip.mp4",
}


@pytest.fixture
def full_pipeline_mocks(monkeypatch):
    """Substitui todos os módulos externos do runner por mocks controláveis.

    Atributos disponíveis no objeto retornado:
      opus_clip.set_clips(clips)       — altera os clips que get_clips devolve
      send_for_review                  — MagicMock (default: "approved")
      download_and_crop                — MagicMock (default: "/tmp/clip.mp4")
      transcribe_and_burn              — MagicMock (default: mesmo path)
      add_watermark                    — MagicMock (default: mesmo path)
      post_video                       — MagicMock (default: "tiktok_123")
      post_reel                        — MagicMock (default: "ig_456")
      save_clip                        — MagicMock (default: 1)
      update_clip_status               — MagicMock
      save_post                        — MagicMock
      get_duration                     — MagicMock (default: 30.0)
    """

    class _OpusClipController:
        def __init__(self):
            self._clips = [_DEFAULT_CLIP.copy()]

        def set_clips(self, clips):
            self._clips = clips

        def get_clips(self, url, min_score=60.0, max_clips=3):
            return self._clips

    class _Mocks:
        def __init__(self):
            self.opus_clip = _OpusClipController()
            self.save_clip = MagicMock(return_value=1)
            self.update_clip_status = MagicMock()
            self.save_post = MagicMock()
            self.send_for_review = MagicMock(return_value="approved")
            self.download_and_crop = MagicMock(return_value="/tmp/clip.mp4")
            self.transcribe_and_burn = MagicMock(return_value="/tmp/captioned_clip.mp4")
            self.add_watermark = MagicMock(return_value="/tmp/watermarked_clip.mp4")
            self.post_video = MagicMock(return_value="tiktok_123")
            self.post_reel = MagicMock(return_value="ig_456")
            self.get_duration = MagicMock(return_value=30.0)

    m = _Mocks()

    monkeypatch.setattr("detection.opus_clip.get_clips", m.opus_clip.get_clips)
    monkeypatch.setattr("db.store.save_clip", m.save_clip)
    monkeypatch.setattr("db.store.update_clip_status", m.update_clip_status)
    monkeypatch.setattr("db.store.save_post", m.save_post)
    monkeypatch.setattr("review.telegram_bot.send_for_review", m.send_for_review)
    monkeypatch.setattr("processing.ffmpeg_utils.download_and_crop", m.download_and_crop)
    monkeypatch.setattr("processing.captions.transcribe_and_burn", m.transcribe_and_burn)
    monkeypatch.setattr("processing.branding.add_watermark", m.add_watermark)
    monkeypatch.setattr("publishing.tiktok.post_video", m.post_video)
    monkeypatch.setattr("publishing.instagram.post_reel", m.post_reel)
    monkeypatch.setattr("runner._get_duration", m.get_duration)

    return m
