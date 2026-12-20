#!/usr/bin/env bash
# =============================================================================
# provision.sh — Provisioning du serveur Unix pour rss-news-agent
#
# Déploiement en mode PULL : le serveur tire le code depuis GitHub.
# GitHub n'a aucun accès SSH au serveur.
#
# Usage :
#   sudo bash provision.sh
#
# Testé sur : Ubuntu 22.04 / Debian 12
# =============================================================================
set -euo pipefail

APP_USER="rssagent"
APP_DIR="/opt/rss-news-agent"
DATA_DIR="/var/lib/rss-news-agent"
SITE_DIR="/var/www/rss-news-agent/site"
SERVICE_NAME="rss-news-agent"
GITHUB_REPO="https://github.com/kved-lab/rss-news-agent.git"
BRANCH="main"

echo "==> Mise à jour du système"
apt-get update -qq
apt-get install -y --no-install-recommends software-properties-common

# Python 3.11 est disponible nativement sur Ubuntu 22.04.
# Sur Ubuntu 20.04 / Debian 11, le PPA deadsnakes est nécessaire.
if ! apt-cache show python3.11 &>/dev/null; then
    echo "==> Ajout du PPA deadsnakes pour Python 3.11"
    add-apt-repository -y ppa:deadsnakes/ppa
    apt-get update -qq
fi

apt-get install -y --no-install-recommends \
    python3.11 python3.11-venv python3-pip \
    git curl ca-certificates sqlite3 nginx

echo "==> Création de l'utilisateur système $APP_USER"
id "$APP_USER" &>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin "$APP_USER"

echo "==> Création des répertoires"
mkdir -p "$APP_DIR" "$DATA_DIR" "$SITE_DIR"
chown "$APP_USER:$APP_USER" "$DATA_DIR" "$SITE_DIR"

# --- Accès GitHub en lecture seule ----------------------------------------
# Option 1 (public) : aucune clé nécessaire, l'URL HTTPS suffit.
# Option 2 (privé)  : déposer une Deploy Key (lecture seule) dans
#   ~/.ssh/id_ed25519 pour root, puis utiliser l'URL SSH :
#   git@github.com:kved-lab/rss-news-agent.git
# --------------------------------------------------------------------------

echo "==> Clonage du dépôt"
if [ -d "$APP_DIR/.git" ]; then
    echo "   Dépôt déjà présent, skip."
else
    git clone --branch "$BRANCH" "$GITHUB_REPO" "$APP_DIR"
fi

echo "==> Installation dans un environnement virtuel"
python3.11 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip --quiet
"$APP_DIR/.venv/bin/pip" install --no-cache-dir --quiet "$APP_DIR"

echo "==> Copie du fichier de configuration exemple (si absent)"
[ -f "$APP_DIR/config.yaml" ] || cp "$APP_DIR/config.yaml.example" "$APP_DIR/config.yaml"
chown "$APP_USER:$APP_USER" "$APP_DIR/config.yaml"
chmod 600 "$APP_DIR/config.yaml"

# ==========================================================================
# Service systemd : agent RSS
# ==========================================================================
echo "==> Installation du service $SERVICE_NAME"
cat > "/etc/systemd/system/${SERVICE_NAME}.service" <<EOF
[Unit]
Description=RSS News Agent — lit des flux RSS et génère un site HTML statique
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
WorkingDirectory=$APP_DIR
Environment=RNA_DB_PATH=$DATA_DIR/state.db
Environment=RNA_SITE_OUTPUT_DIR=$SITE_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$APP_DIR/.venv/bin/rss-news-agent --config $APP_DIR/config.yaml
Restart=on-failure
RestartSec=30
StandardOutput=journal
StandardError=journal
SyslogIdentifier=$SERVICE_NAME
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$DATA_DIR $SITE_DIR
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

# ==========================================================================
# Service + timer systemd : pull des mises à jour GitHub
# ==========================================================================
echo "==> Installation du service pull-deploy"
chmod +x "$APP_DIR/deploy/pull-deploy.sh"

cp "$APP_DIR/deploy/rss-agent-pull.service" /etc/systemd/system/
cp "$APP_DIR/deploy/rss-agent-pull.timer"   /etc/systemd/system/

# ==========================================================================
# Service + timer systemd : cycle RSS News Agent toutes les heures
# ==========================================================================
echo "==> Installation du timer horaire RSS News Agent"
chmod +x "$APP_DIR/deploy/run-rss-news-agent.sh"
cp "$APP_DIR/deploy/rss-news-agent-hourly.service" /etc/systemd/system/
cp "$APP_DIR/deploy/rss-news-agent-hourly.timer"   /etc/systemd/system/

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}.service"
systemctl enable "rss-agent-pull.timer"
systemctl enable "rss-news-agent-hourly.timer"

# ==========================================================================
# nginx — site statique
# ==========================================================================
echo "==> Configuration nginx"
cat > /etc/nginx/sites-available/rss-news-agent <<EOF
server {
    listen 80;
    server_name _;
    root $SITE_DIR;
    index index.html;
    location / {
        try_files \$uri \$uri/ =404;
    }
}
EOF

ln -sf /etc/nginx/sites-available/rss-news-agent /etc/nginx/sites-enabled/
nginx -t && systemctl enable nginx && systemctl start nginx && systemctl reload nginx

echo ""
echo "✅  Provisioning terminé."
echo ""
echo "   Étapes suivantes :"
echo "   1. Éditez $APP_DIR/config.yaml avec votre clé OpenAI et vos flux RSS."
echo "   2. Lancez l'agent    : sudo systemctl start $SERVICE_NAME"
echo "   3. Lancez le timer   : sudo systemctl start rss-agent-pull.timer"
echo "   4. Logs agent        : sudo journalctl -fu $SERVICE_NAME"
echo "   5. Logs pull-deploy  : sudo journalctl -t rss-agent-pull"
echo "   6. Lancez le timer horaire : sudo systemctl start rss-news-agent-hourly.timer"
echo "   7. Logs timer horaire      : sudo journalctl -t rss-news-agent-hourly"
echo ""
echo "   Le serveur vérifie GitHub toutes les 5 min et se met à jour"
echo "   automatiquement si un nouveau commit est disponible sur main."
echo "   Le timer rss-news-agent-hourly lance un cycle toutes les heures."
