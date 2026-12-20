"""Tests de chargement de la configuration."""

import os
import pytest
from rss_news_agent.config import load_config, PROMPT_DEFAULT

_ALL_ENV = [
    "RNA_RSS_FEEDS", "RNA_OPENAI_API_KEY", "RNA_OPENAI_MODEL",
    "RNA_ARTICLE_PROMPT", "RNA_TITLE_PROMPT", "RNA_SITE_OUTPUT_DIR",
    "RNA_SITE_TITLE", "RNA_DB_PATH", "RNA_POLL_INTERVAL", "RNA_CONFIG",
]


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch):
    """Nettoie toutes les vars RNA_* avant chaque test."""
    for k in _ALL_ENV:
        monkeypatch.delenv(k, raising=False)
    yield


def test_load_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("RNA_RSS_FEEDS", "https://a.com/rss,https://b.com/rss")
    monkeypatch.setenv("RNA_OPENAI_API_KEY", "sk-test")

    cfg = load_config(tmp_path / "nonexistent.yaml")
    assert cfg.rss_feeds == ["https://a.com/rss", "https://b.com/rss"]
    assert cfg.openai_api_key == "sk-test"
    assert cfg.article_prompt == PROMPT_DEFAULT


def test_load_from_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "rss_feeds:\n  - https://c.com/rss\n"
        "openai_api_key: sk-yaml\n"
        "openai_model: gpt-4-turbo\n"
        "site_output_dir: /tmp/site\n"
        "site_title: Mon site\n"
    )
    cfg = load_config(cfg_file)
    assert cfg.rss_feeds == ["https://c.com/rss"]
    assert cfg.openai_model == "gpt-4-turbo"
    assert cfg.site_title == "Mon site"


def test_missing_feeds_raises(tmp_path):
    with pytest.raises(ValueError, match="flux RSS"):
        load_config(tmp_path / "empty.yaml")


def test_missing_api_key_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("RNA_RSS_FEEDS", "https://a.com/rss")
    with pytest.raises(ValueError, match="RNA_OPENAI_API_KEY"):
        load_config(tmp_path / "empty.yaml")


def test_env_overrides_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "rss_feeds:\n  - https://yaml.com/rss\n"
        "openai_api_key: sk-yaml\n"
        "openai_model: gpt-3.5-turbo\n"
    )
    monkeypatch.setenv("RNA_OPENAI_MODEL", "gpt-4o")
    cfg = load_config(cfg_file)
    assert cfg.openai_model == "gpt-4o"
