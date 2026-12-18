"""Tests du générateur d'articles (OpenAI mocké)."""

from unittest.mock import MagicMock, patch
import pytest
from rss_news_agent.writer import ArticleWriter
from rss_news_agent.poller import FeedItem


ITEM = FeedItem(
    guid="guid-1",
    title="Crise diplomatique entre X et Y",
    link="https://source.com/article",
    summary="Résumé court.",
    published="2024-01-01",
    feed_url="https://feed.com/rss",
)


def _mock_openai(body_text="<p>Article.</p>", title_text="Titre court"):
    client = MagicMock()

    def _create(**kwargs):
        messages = kwargs.get("messages", [])
        # Détecter si c'est la requête titre ou corps
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"), ""
        )
        text = title_text if "titre" in last_user.lower() else body_text
        choice = MagicMock()
        choice.message.content = text
        resp = MagicMock()
        resp.choices = [choice]
        return resp

    client.chat.completions.create.side_effect = _create
    return client


def test_generate_article():
    writer = ArticleWriter(
        api_key="sk-test",
        model="gpt-4o",
        article_prompt="Rédige un article.",
        title_prompt="Génère un titre court.",
    )
    with patch("rss_news_agent.writer.OpenAI", return_value=_mock_openai()):
        writer._client = _mock_openai()
        article = writer.generate(ITEM)

    assert article.source_guid == "guid-1"
    assert "<p>" in article.body
    assert len(article.title) > 0


def test_generate_title_stripped():
    writer = ArticleWriter(
        api_key="sk-test",
        model="gpt-4o",
        article_prompt="Rédige.",
        title_prompt="Titre.",
    )
    writer._client = _mock_openai(title_text='"Mon Titre Avec Guillemets"')
    article = writer.generate(ITEM)
    assert not article.title.startswith('"')
    assert not article.title.endswith('"')
