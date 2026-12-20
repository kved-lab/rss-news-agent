"""Gestion de l'état SQLite — suivi des items RSS déjà traités."""

from __future__ import annotations

import sqlite3
from pathlib import Path


DDL = """
CREATE TABLE IF NOT EXISTS processed_items (
    guid         TEXT PRIMARY KEY,
    feed_url     TEXT NOT NULL,
    title        TEXT,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS published_articles (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    guid          TEXT NOT NULL UNIQUE,
    article_slug  TEXT,
    article_url   TEXT,
    article_title TEXT,
    published_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class StateStore:
    def __init__(self, db_path: str) -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.executescript(DDL)
        self._conn.commit()

    def is_processed(self, guid: str) -> bool:
        cur = self._conn.execute(
            "SELECT 1 FROM processed_items WHERE guid = ?", (guid,)
        )
        return cur.fetchone() is not None

    def mark_processed(self, guid: str, feed_url: str, title: str) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO processed_items (guid, feed_url, title) VALUES (?, ?, ?)",
            (guid, feed_url, title),
        )
        self._conn.commit()

    def save_publication(
        self, guid: str, article_slug: str, article_url: str, article_title: str
    ) -> None:
        self._conn.execute(
            """INSERT OR REPLACE INTO published_articles
               (guid, article_slug, article_url, article_title) VALUES (?, ?, ?, ?)""",
            (guid, article_slug, article_url, article_title),
        )
        self._conn.commit()

    def get_all_articles(self) -> list[dict]:
        """Retourne tous les articles publiés, du plus récent au plus ancien."""
        cur = self._conn.execute(
            """SELECT article_title, article_slug, article_url, published_at
               FROM published_articles
               ORDER BY published_at DESC"""
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()
