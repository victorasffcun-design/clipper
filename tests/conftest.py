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
