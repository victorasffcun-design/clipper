import sqlite3

CHANNELS = ("games", "irl", "ufc")
CLIP_STATUSES = ("pending", "approved", "rejected", "posted", "failed")

SCHEMA = """
CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    channel TEXT NOT NULL,
    score REAL NOT NULL,
    status TEXT DEFAULT 'pending',
    file_path TEXT,
    title TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id INTEGER NOT NULL REFERENCES clips(id),
    platform TEXT NOT NULL,
    post_id TEXT,
    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()
