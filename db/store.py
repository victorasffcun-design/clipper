import sqlite3

from config import settings
from db import models

# Módulo-level para que os testes possam fazer monkeypatch.
DB_PATH = settings.DB_PATH


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    models.create_tables(conn)
    return conn


def save_clip(url: str, channel: str, score: float) -> int:
    if channel not in models.CHANNELS:
        raise ValueError(f"canal inválido: {channel!r}")
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO clips (url, channel, score) VALUES (?, ?, ?)",
            (url, channel, score),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_clip_status(clip_id: int, status: str) -> None:
    if status not in models.CLIP_STATUSES:
        raise ValueError(f"status inválido: {status!r}")
    conn = _connect()
    try:
        cur = conn.execute("UPDATE clips SET status = ? WHERE id = ?", (status, clip_id))
        conn.commit()
        if cur.rowcount == 0:
            raise KeyError(f"clip não encontrado: {clip_id}")
    finally:
        conn.close()


def list_pending() -> list[dict]:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM clips WHERE status = 'approved' ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_post(clip_id: int, platform: str, post_id: str) -> None:
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO posts (clip_id, platform, post_id) VALUES (?, ?, ?)",
            (clip_id, platform, post_id),
        )
        conn.commit()
    finally:
        conn.close()
