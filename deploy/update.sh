#!/usr/bin/env bash
# =============================================================================
# update.sh — Mise à jour de l'agent sur le serveur (appelé par CI/CD)
#
# Usage :
#   sudo bash /opt/rss-news-agent/deploy/update.sh
# =============================================================================
set -euo pipefail

APP_DIR="/opt/rss-news-agent"
SERVICE_NAME="rss-news-agent"

echo "==> Pull de la dernière version"
git -C "$APP_DIR" pull --ff-only

echo "==> Mise à jour des dépendances Python"
"$APP_DIR/.venv/bin/pip" install --upgrade --no-cache-dir "$APP_DIR"

echo "==> Redémarrage du service"
systemctl restart "$SERVICE_NAME"
systemctl is-active --quiet "$SERVICE_NAME" && echo "✅  Service actif." || (echo "❌  Échec du démarrage." && exit 1)
