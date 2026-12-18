"""Tests du StateStore SQLite."""

import pytest
from rss_news_agent.state import StateStore


def test_not_processed_initially(tmp_path):
    store = StateStore(str(tmp_path / "s.db"))
    assert not store.is_processed("guid-001")


def test_mark_and_check(tmp_path):
    store = StateStore(str(tmp_path / "s.db"))
    store.mark_processed("guid-001", "https://feed.com", "Title A")
    assert store.is_processed("guid-001")
    assert not store.is_processed("guid-002")


def test_idempotent_mark(tmp_path):
    store = StateStore(str(tmp_path / "s.db"))
    store.mark_processed("guid-001", "https://feed.com", "Title A")
    store.mark_processed("guid-001", "https://feed.com", "Title A")  # ne doit pas lever
    assert store.is_processed("guid-001")


def test_save_publication(tmp_path):
    store = StateStore(str(tmp_path / "s.db"))
    store.mark_processed("guid-001", "https://feed.com", "Title A")
    store.save_publication("guid-001", 42, "https://wp.example.com/?p=42", "Mon titre")
    # Vérification directe en SQL
    cur = store._conn.execute("SELECT wp_post_id FROM published_articles WHERE guid = ?", ("guid-001",))
    row = cur.fetchone()
    assert row is not None
    assert row[0] == 42
