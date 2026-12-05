import pytest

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
