#!/usr/bin/env bash
# Lance un seul cycle de RSS News Agent.
set -euo pipefail

APP_DIR="/opt/rss-news-agent"
CONFIG_FILE="$APP_DIR/config.yaml"

exec "$APP_DIR/.venv/bin/python" -m rss_news_agent \
    --config "$CONFIG_FILE" \
    --once
