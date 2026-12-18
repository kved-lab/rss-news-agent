"""Fixtures partagées pour les tests."""

import pytest
from rss_news_agent.config import Config


@pytest.fixture
def base_config(tmp_path):
    return Config(
        rss_feeds=["https://feeds.example.com/rss"],
        openai_api_key="test-key",
        openai_model="gpt-4o",
        wp_url="https://wp.example.com",
        wp_user="admin",
        wp_app_password="xxxx xxxx xxxx",
        db_path=str(tmp_path / "test.db"),
    )
