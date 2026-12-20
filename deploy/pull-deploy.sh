#!/usr/bin/env bash
# =============================================================================
# pull-deploy.sh — Déploiement en mode PULL
#
# Le serveur tire le code depuis GitHub toutes les N minutes via un timer
# systemd. GitHub n'a aucun accès SSH au serveur.
#
# Mécanisme :
#   1. Vérifie si un nouveau commit est disponible sur origin/main
#   2. Si oui : git pull → pip install → redémarrage du service agent
#   3. Journalise chaque vérification et chaque mise à jour
#
# Usage manuel :
#   sudo bash /opt/rss-news-agent/deploy/pull-deploy.sh
#
# Testé sur : Ubuntu 22.04 / Debian 12
# =============================================================================
set -euo pipefail

APP_DIR="/opt/rss-news-agent"
SERVICE_NAME="rss-news-agent"
BRANCH="main"
LOG_TAG="rss-agent-pull"

log() { logger -t "$LOG_TAG" "$*"; echo "$(date '+%Y-%m-%d %H:%M:%S') [$LOG_TAG] $*"; }

# --- Récupérer les métadonnées distantes sans modifier le répertoire de travail
log "Vérification des mises à jour sur origin/$BRANCH…"
git -C "$APP_DIR" fetch origin "$BRANCH" --quiet

LOCAL=$(git -C "$APP_DIR" rev-parse HEAD)
REMOTE=$(git -C "$APP_DIR" rev-parse "origin/$BRANCH")

if [ "$LOCAL" = "$REMOTE" ]; then
    log "Aucune mise à jour (HEAD=$LOCAL)."
    exit 0
fi

log "Nouveau commit détecté : $LOCAL → $REMOTE"

# --- Pull
git -C "$APP_DIR" pull --ff-only origin "$BRANCH"
log "Code mis à jour."

# --- Dépendances Python
"$APP_DIR/.venv/bin/pip" install --quiet --upgrade --no-cache-dir "$APP_DIR"
log "Dépendances Python mises à jour."

# --- Redémarrage du service agent
systemctl restart "$SERVICE_NAME"
if systemctl is-active --quiet "$SERVICE_NAME"; then
    log "✅  Service $SERVICE_NAME redémarré avec succès (commit $REMOTE)."
else
    log "❌  Échec du redémarrage de $SERVICE_NAME."
    exit 1
fi
