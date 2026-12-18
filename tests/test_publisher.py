"""Tests du publisher WordPress (HTTP mocké)."""

from unittest.mock import MagicMock, patch
import pytest
import requests
from rss_news_agent.publisher import WordPressPublisher
from rss_news_agent.writer import GeneratedArticle


ARTICLE = GeneratedArticle(
    title="Mon Article",
    body="<p>Contenu.</p>",
    source_guid="guid-1",
    source_title="Article source",
    source_link="https://source.com",
)


def _mock_session(post_resp_data: dict, status_code: int = 201):
    session = MagicMock()

    get_resp = MagicMock()
    get_resp.raise_for_status.return_value = None
    get_resp.json.return_value = [{"id": 5, "name": "Actualités"}]

    post_resp = MagicMock()
    post_resp.raise_for_status.return_value = None
    post_resp.json.return_value = post_resp_data
    post_resp.status_code = status_code

    session.get.return_value = get_resp
    session.post.return_value = post_resp
    return session


def test_publish_success():
    pub = WordPressPublisher(
        wp_url="https://wp.example.com",
        wp_user="admin",
        wp_app_password="pw",
    )
    with patch("rss_news_agent.publisher.requests.get") as mock_get, \
         patch("rss_news_agent.publisher.requests.post") as mock_post:

        get_resp = MagicMock()
        get_resp.raise_for_status.return_value = None
        get_resp.json.return_value = [{"id": 5, "name": "Actualités"}]
        mock_get.return_value = get_resp

        post_resp = MagicMock()
        post_resp.raise_for_status.return_value = None
        post_resp.json.return_value = {"id": 101, "link": "https://wp.example.com/?p=101"}
        mock_post.return_value = post_resp

        result = pub.publish(ARTICLE)

    assert result.success
    assert result.post_id == 101
    assert result.post_url == "https://wp.example.com/?p=101"


def test_publish_http_error():
    pub = WordPressPublisher(
        wp_url="https://wp.example.com",
        wp_user="admin",
        wp_app_password="pw",
    )
    with patch("rss_news_agent.publisher.requests.get") as mock_get, \
         patch("rss_news_agent.publisher.requests.post") as mock_post:

        get_resp = MagicMock()
        get_resp.raise_for_status.return_value = None
        get_resp.json.return_value = []
        mock_get.return_value = get_resp

        # Simuler un 403
        post_resp = MagicMock()
        post_resp.raise_for_status.side_effect = requests.HTTPError("403 Forbidden")
        post_resp.text = "Forbidden"
        mock_post.return_value = post_resp

        # get pour créer la catégorie
        create_cat_resp = MagicMock()
        create_cat_resp.raise_for_status.return_value = None
        create_cat_resp.json.return_value = {"id": 9, "name": "Actualités"}
        mock_get.side_effect = None
        mock_get.return_value = MagicMock(
            raise_for_status=lambda: None,
            json=lambda: [],
        )
        mock_post.side_effect = [
            MagicMock(raise_for_status=lambda: None, json=lambda: {"id": 9}),  # create cat
            post_resp,  # create post → error
        ]

        result = pub.publish(ARTICLE)

    assert not result.success
    assert result.error is not None
