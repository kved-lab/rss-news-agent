"""Tests de chargement de la configuration."""

import os
import pytest
from rss_news_agent.config import load_config, PROMPT_DEFAULT


def test_load_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("RNA_RSS_FEEDS", "https://a.com/rss,https://b.com/rss")
    monkeypatch.setenv("RNA_OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("RNA_WP_URL", "https://wp.test")
    monkeypatch.setenv("RNA_WP_USER", "admin")
    monkeypatch.setenv("RNA_WP_APP_PASSWORD", "pw")

    cfg = load_config(tmp_path / "nonexistent.yaml")
    assert cfg.rss_feeds == ["https://a.com/rss", "https://b.com/rss"]
    assert cfg.openai_api_key == "sk-test"
    assert cfg.article_prompt == PROMPT_DEFAULT


def test_load_from_yaml(tmp_path, monkeypatch):
    # S'assurer que les vars d'env ne parasitent pas
    for k in ["RNA_RSS_FEEDS", "RNA_OPENAI_API_KEY", "RNA_WP_URL", "RNA_WP_USER", "RNA_WP_APP_PASSWORD"]:
        monkeypatch.delenv(k, raising=False)

    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "rss_feeds:\n  - https://c.com/rss\n"
        "openai_api_key: sk-yaml\n"
        "openai_model: gpt-4-turbo\n"
        "wp_url: https://wp.yaml\n"
        "wp_user: editor\n"
        "wp_app_password: secret\n"
    )
    cfg = load_config(cfg_file)
    assert cfg.rss_feeds == ["https://c.com/rss"]
    assert cfg.openai_model == "gpt-4-turbo"


def test_missing_feeds_raises(tmp_path, monkeypatch):
    for k in ["RNA_RSS_FEEDS", "RNA_OPENAI_API_KEY", "RNA_WP_URL", "RNA_WP_USER", "RNA_WP_APP_PASSWORD"]:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ValueError, match="flux RSS"):
        load_config(tmp_path / "empty.yaml")


def test_env_overrides_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "rss_feeds:\n  - https://yaml.com/rss\n"
        "openai_api_key: sk-yaml\n"
        "openai_model: gpt-3.5-turbo\n"
        "wp_url: https://wp.yaml\n"
        "wp_user: editor\n"
        "wp_app_password: secret\n"
    )
    monkeypatch.setenv("RNA_OPENAI_MODEL", "gpt-4o")
    cfg = load_config(cfg_file)
    assert cfg.openai_model == "gpt-4o"  # env gagne
