"""Tests du poller RSS."""

from unittest.mock import MagicMock, patch
import pytest
from rss_news_agent.poller import fetch_new_items, FeedItem


def _make_entry(guid, title="T", link="https://x.com", summary="S", published="Mon"):
    e = MagicMock()
    e.get = lambda k, default=None: {
        "id": guid, "title": title, "link": link,
        "summary": summary, "published": published,
    }.get(k, default)
    return e


def _make_feed(entries):
    feed = MagicMock()
    feed.entries = entries
    return feed


def test_new_item_returned():
    entry = _make_entry("guid-1", title="Article A")
    with patch("rss_news_agent.poller.feedparser.parse", return_value=_make_feed([entry])):
        items = fetch_new_items(["https://feed.com/rss"], is_processed_fn=lambda g: False)
    assert len(items) == 1
    assert items[0].guid == "guid-1"


def test_already_processed_skipped():
    entry = _make_entry("guid-1")
    with patch("rss_news_agent.poller.feedparser.parse", return_value=_make_feed([entry])):
        items = fetch_new_items(["https://feed.com/rss"], is_processed_fn=lambda g: True)
    assert items == []


def test_multiple_feeds():
    e1 = _make_entry("guid-1")
    e2 = _make_entry("guid-2")
    feeds = {
        "https://feed1.com/rss": _make_feed([e1]),
        "https://feed2.com/rss": _make_feed([e2]),
    }
    with patch("rss_news_agent.poller.feedparser.parse", side_effect=lambda u: feeds[u]):
        items = fetch_new_items(list(feeds.keys()), is_processed_fn=lambda g: False)
    assert len(items) == 2


def test_parse_error_skipped(caplog):
    with patch("rss_news_agent.poller.feedparser.parse", side_effect=Exception("timeout")):
        items = fetch_new_items(["https://broken.com/rss"], is_processed_fn=lambda g: False)
    assert items == []
