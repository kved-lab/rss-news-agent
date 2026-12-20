"""Tests d'intégration de l'orchestrateur NewsAgent."""

from unittest.mock import MagicMock, patch
import pytest
from rss_news_agent.agent import NewsAgent
from rss_news_agent.poller import FeedItem
from rss_news_agent.writer import GeneratedArticle
from rss_news_agent.site_publisher import PublishResult


ITEM = FeedItem(
    guid="guid-42",
    title="Événement mondial",
    link="https://source.com",
    summary="Résumé.",
    published="2024-01-01",
    feed_url="https://feed.com/rss",
)

ARTICLE = GeneratedArticle(
    title="Titre généré",
    body="<p>Corps.</p>",
    source_guid="guid-42",
    source_title="Événement mondial",
    source_link="https://source.com",
)


def test_run_once_full_success(base_config, tmp_path):
    base_config.db_path = str(tmp_path / "test.db")
    agent = NewsAgent(base_config)

    with patch("rss_news_agent.agent.fetch_new_items", return_value=[ITEM]), \
         patch.object(agent._writer, "generate", return_value=ARTICLE), \
         patch.object(agent._publisher, "publish",
                      return_value=PublishResult(success=True, article_slug="titre-genere-abc123", article_url="articles/titre-genere-abc123.html")), \
         patch.object(agent._publisher, "rebuild_index"):

        count = agent.run_once()

    assert count == 1
    assert agent._store.is_processed("guid-42")


def test_run_once_no_new_items(base_config, tmp_path):
    base_config.db_path = str(tmp_path / "test.db")
    agent = NewsAgent(base_config)

    with patch("rss_news_agent.agent.fetch_new_items", return_value=[]), \
         patch.object(agent._publisher, "rebuild_index"):
        count = agent.run_once()

    assert count == 0


def test_run_once_writer_error_continues(base_config, tmp_path):
    base_config.db_path = str(tmp_path / "test.db")
    agent = NewsAgent(base_config)

    item2 = FeedItem("guid-43", "Autre", "https://y.com", "", "", "https://feed.com/rss")

    with patch("rss_news_agent.agent.fetch_new_items", return_value=[ITEM, item2]), \
         patch.object(agent._writer, "generate", side_effect=[Exception("API error"), ARTICLE]), \
         patch.object(agent._publisher, "publish",
                      return_value=PublishResult(success=True, article_slug="autre-abc456", article_url="articles/autre-abc456.html")), \
         patch.object(agent._publisher, "rebuild_index"):

        count = agent.run_once()

    # Le second item doit être publié malgré l'erreur sur le premier
    assert count == 1
