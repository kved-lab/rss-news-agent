"""Lecture des flux RSS et extraction des nouveaux items."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import feedparser

logger = logging.getLogger(__name__)


@dataclass
class FeedItem:
    guid: str
    title: str
    link: str
    summary: str
    published: str
    feed_url: str


def fetch_new_items(feed_urls: List[str], is_processed_fn) -> List[FeedItem]:
    """
    Parse chaque flux RSS et retourne les items non encore traités.

    Args:
        feed_urls: liste d'URLs de flux RSS.
        is_processed_fn: callable(guid) -> bool — vérifie si l'item est déjà traité.
    """
    new_items: List[FeedItem] = []

    for url in feed_urls:
        logger.info("Lecture du flux : %s", url)
        try:
            feed = feedparser.parse(url)
        except Exception as exc:
            logger.error("Erreur de parsing du flux %s : %s", url, exc)
            continue

        for entry in feed.entries:
            guid = entry.get("id") or entry.get("link") or entry.get("title", "")
            if not guid:
                logger.warning("Item sans identifiant ignoré dans %s", url)
                continue

            if is_processed_fn(guid):
                continue

            item = FeedItem(
                guid=guid,
                title=entry.get("title", ""),
                link=entry.get("link", ""),
                summary=entry.get("summary", entry.get("description", "")),
                published=entry.get("published", ""),
                feed_url=url,
            )
            new_items.append(item)

    logger.info("%d nouvel(s) item(s) trouvé(s).", len(new_items))
    return new_items
