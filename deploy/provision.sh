#!/usr/bin/env bash
# =============================================================================
# provision.sh — Provisioning du serveur Unix pour rss-news-agent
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
SERVICE_NAME="rss-news-agent"

echo "==> Mise à jour du système"
apt-get update -qq
apt-get install -y --no-install-recommends \
    python3.12 python3.12-venv python3-pip \
    git curl ca-certificates sqlite3

echo "==> Création de l'utilisateur système $APP_USER"
id "$APP_USER" &>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin "$APP_USER"

echo "==> Création des répertoires"
mkdir -p "$APP_DIR" "$DATA_DIR"
chown "$APP_USER:$APP_USER" "$DATA_DIR"

echo "==> Clonage / mise à jour du dépôt"
if [ -d "$APP_DIR/.git" ]; then
    git -C "$APP_DIR" pull --ff-only
else
    # Remplacez l'URL ci-dessous par l'URL de votre dépôt GitHub
    git clone https://github.com/VOTRE_ORG/rss-news-agent.git "$APP_DIR"
fi

echo "==> Installation dans un environnement virtuel"
python3.12 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip
"$APP_DIR/.venv/bin/pip" install --no-cache-dir "$APP_DIR"

echo "==> Copie du fichier de configuration exemple (si absent)"
[ -f "$APP_DIR/config.yaml" ] || cp "$APP_DIR/config.yaml.example" "$APP_DIR/config.yaml"
chown "$APP_USER:$APP_USER" "$APP_DIR/config.yaml"
chmod 600 "$APP_DIR/config.yaml"

echo "==> Installation du service systemd"
cat > "/etc/systemd/system/${SERVICE_NAME}.service" <<EOF
[Unit]
Description=RSS News Agent — lit des flux RSS et publie sur WordPress
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
WorkingDirectory=$APP_DIR
Environment=RNA_DB_PATH=$DATA_DIR/state.db
EnvironmentFile=-$APP_DIR/.env
ExecStart=$APP_DIR/.venv/bin/rss-news-agent --config $APP_DIR/config.yaml
Restart=on-failure
RestartSec=30
StandardOutput=journal
StandardError=journal
SyslogIdentifier=$SERVICE_NAME
# Durcissement
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$DATA_DIR
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}.service"

echo ""
echo "✅  Provisioning terminé."
echo "   1. Éditez $APP_DIR/config.yaml (ou $APP_DIR/.env) avec vos clés."
echo "   2. Lancez : sudo systemctl start $SERVICE_NAME"
echo "   3. Logs   : sudo journalctl -fu $SERVICE_NAME"
