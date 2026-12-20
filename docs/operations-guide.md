# Guide opérateur — RSS News Agent

**Version :** 0.3.0  
**Public :** équipes d'exploitation, SRE, administrateurs système

---

## Table des matières

1. [Démarrage et arrêt](#1-démarrage-et-arrêt)
2. [Vérifier l'état du service](#2-vérifier-létat-du-service)
3. [Consulter les logs](#3-consulter-les-logs)
4. [Surveiller les publications](#4-surveiller-les-publications)
5. [Vérifier le site web](#5-vérifier-le-site-web)
6. [Alertes recommandées](#6-alertes-recommandées)
7. [Sauvegardes](#7-sauvegardes)
8. [Restauration](#8-restauration)
9. [Rotation des secrets](#9-rotation-des-secrets)
10. [Mise à l'échelle et tuning](#10-mise-à-léchelle-et-tuning)
11. [Procédures d'urgence](#11-procédures-durgence)

---

## 1. Démarrage et arrêt

```bash
# Agent RSS
sudo systemctl start rss-news-agent
sudo systemctl stop rss-news-agent
sudo systemctl restart rss-news-agent   # après un changement de config
sudo systemctl disable rss-news-agent   # désactiver le démarrage automatique

# Timer de pull GitHub
sudo systemctl start rss-agent-pull.timer
sudo systemctl stop rss-agent-pull.timer
sudo systemctl disable rss-agent-pull.timer  # désactiver les mises à jour auto
```

> **Arrêt propre :** systemd envoie `SIGTERM` puis attend 90 s avant `SIGKILL`. Le cycle en cours se termine normalement ; un article en cours de génération est abandonné mais son GUID est déjà marqué traité.

---

## 2. Vérifier l'état du service

```bash
sudo systemctl status rss-news-agent
```

| État | Signification | Action |
|------|--------------|--------|
| `active (running)` | Normal | — |
| `activating` | Démarrage en cours | Attendre 30 s |
| `failed` | Crash non récupéré | Voir section 11 |
| `inactive (dead)` | Arrêté manuellement | `systemctl start` |

---

## 3. Consulter les logs

```bash
# Agent RSS — suivi en temps réel
sudo journalctl -fu rss-news-agent

# Agent RSS — dernières 200 lignes
sudo journalctl -u rss-news-agent -n 200 --no-pager

# Agent RSS — erreurs uniquement
sudo journalctl -u rss-news-agent -p err --no-pager

# Pull GitHub — historique des mises à jour
sudo journalctl -t rss-agent-pull -n 30 --no-pager

# Timer — prochaine exécution
sudo systemctl list-timers rss-agent-pull.timer
```

### Lecture d'un cycle normal

```
[INFO] Lecture du flux : https://feeds.lemonde.fr/rss/une.xml
[INFO] 2 nouvel(s) item(s) trouvé(s).
[INFO] Génération de l'article pour : Accord climatique à la COP31
[INFO] Article écrit : /var/www/rss-news-agent/site/articles/accord-climatique-abc123.html
[INFO] Index reconstruit (42 articles).
[INFO] Cycle terminé : 1 article(s) publié(s).
```

---

## 4. Surveiller les publications

```bash
# Derniers articles
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT article_title, article_url, published_at
   FROM published_articles ORDER BY published_at DESC LIMIT 20;"

# Total publiés
sqlite3 /var/lib/rss-news-agent/state.db "SELECT COUNT(*) FROM published_articles;"

# Articles par flux source
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT feed_url, COUNT(*) FROM processed_items GROUP BY feed_url;"
```

---

## 5. Vérifier le site web

```bash
# Vérifier que nginx sert les fichiers
curl -sI http://votre-domaine.com/ | head -5

# Vérifier que l'index contient des articles
curl -s http://votre-domaine.com/ | grep -c "tile"

# Compter les pages article
ls /var/www/rss-news-agent/site/articles/*.html | wc -l

# Taille du site
du -sh /var/www/rss-news-agent/site/
```

---

## 6. Alertes recommandées

### Script de monitoring (cron)

Créez `/opt/rss-news-agent/deploy/check-health.sh` :

```bash
#!/usr/bin/env bash
SERVICE="rss-news-agent"
ALERT_EMAIL="ops@mondomaine.com"
SITE_DIR="/var/www/rss-news-agent/site"

# Service actif ?
if ! systemctl is-active --quiet "$SERVICE"; then
  echo "ALERTE : $SERVICE est arrêté !" | mail -s "[$SERVICE] Service DOWN" "$ALERT_EMAIL"
  exit 1
fi

# index.html modifié dans les dernières 2h ?
if [ -f "$SITE_DIR/index.html" ]; then
  AGE=$(( $(date +%s) - $(stat -c %Y "$SITE_DIR/index.html") ))
  if [ "$AGE" -gt 7200 ]; then
    echo "INFO : index.html non régénéré depuis ${AGE}s" \
      | mail -s "[$SERVICE] Site non mis à jour" "$ALERT_EMAIL"
  fi
fi
```

Cron root (`sudo crontab -e`) :

```cron
*/30 * * * * /bin/bash /opt/rss-news-agent/deploy/check-health.sh
```

---

## 7. Sauvegardes

### Ce qu'il faut sauvegarder

| Fichier | Contenu | Criticité |
|---------|---------|-----------|
| `/var/lib/rss-news-agent/state.db` | Historique déduplication + index des articles | Haute |
| `/opt/rss-news-agent/config.yaml` | Configuration + prompts | Haute |
| `/var/www/rss-news-agent/site/` | Site HTML généré | Moyenne (reconstruisible) |

> Le site HTML peut être entièrement reconstruit à partir de la base SQLite et de l'historique des flux RSS. La base SQLite est la seule source irremplaçable.

### Script de sauvegarde quotidienne

```bash
#!/usr/bin/env bash
# /opt/rss-news-agent/deploy/backup.sh
set -euo pipefail

BACKUP_DIR="/var/backups/rss-news-agent"
DATE=$(date +%Y%m%d_%H%M)
mkdir -p "$BACKUP_DIR"

# SQLite (snapshot atomique)
sqlite3 /var/lib/rss-news-agent/state.db ".backup $BACKUP_DIR/state_$DATE.db"

# Config
cp /opt/rss-news-agent/config.yaml "$BACKUP_DIR/config_$DATE.yaml"

# Rotation 30 jours
find "$BACKUP_DIR" -mtime +30 -delete

echo "Sauvegarde : $BACKUP_DIR/state_$DATE.db"
```

Cron quotidien :

```cron
0 3 * * * /bin/bash /opt/rss-news-agent/deploy/backup.sh >> /var/log/rss-agent-backup.log 2>&1
```

---

## 8. Restauration

### Restaurer la base SQLite

```bash
sudo systemctl stop rss-news-agent
sudo cp /var/backups/rss-news-agent/state_YYYYMMDD_HHMM.db \
        /var/lib/rss-news-agent/state.db
sudo chown rssagent:rssagent /var/lib/rss-news-agent/state.db
sudo systemctl start rss-news-agent
```

### Repartir de zéro

> ⚠️ Efface l'historique — tous les items récents des flux seront re-traités.

```bash
sudo systemctl stop rss-news-agent
sudo rm /var/lib/rss-news-agent/state.db
sudo rm -rf /var/www/rss-news-agent/site/*
sudo systemctl start rss-news-agent
```

---

## 9. Rotation des secrets

### Rotation de la clé OpenAI

1. Sur [platform.openai.com](https://platform.openai.com), créez une nouvelle clé et révoquez l'ancienne.
2. Sur le serveur :
   ```bash
   sudo nano /opt/rss-news-agent/config.yaml
   sudo systemctl restart rss-news-agent
   ```

---

## 10. Mise à l'échelle et tuning

### Réduire les coûts OpenAI

| Action | Économie estimée |
|--------|-----------------|
| Passer de `gpt-4o` à `gpt-4o-mini` | ~95 % |
| Augmenter `poll_interval_seconds` à 3600 | Proportionnel au volume |

### Changer la fréquence du pull GitHub

Par défaut : toutes les 5 min. Pour passer à 10 min :

```bash
sudo systemctl edit rss-agent-pull.timer
# Ajouter dans [Timer] :
# OnUnitActiveSec=10min
sudo systemctl daemon-reload
sudo systemctl restart rss-agent-pull.timer
```

### Plusieurs instances (thèmes différents)

```bash
sudo cp /etc/systemd/system/rss-news-agent.service \
        /etc/systemd/system/rss-news-agent-tech.service
# Modifier ExecStart pour pointer sur config-tech.yaml et site_output_dir différent
sudo systemctl daemon-reload
sudo systemctl enable --now rss-news-agent-tech
```

---

## 11. Procédures d'urgence

### Service en état `failed`

```bash
sudo journalctl -u rss-news-agent -n 50 --no-pager | grep -E "CRITICAL|Error|Traceback"
sudo systemctl reset-failed rss-news-agent
sudo systemctl start rss-news-agent
```

Causes fréquentes :

| Message | Cause | Solution |
|---------|-------|---------|
| `Configuration invalide` | Paramètre manquant | Corriger `config.yaml` |
| `RNA_OPENAI_API_KEY est requise` | Clé absente | Ajouter la clé |
| `PermissionError` sur `site/` | Droits insuffisants | `chown -R rssagent /var/www/rss-news-agent/site` |

### Stopper la publication en urgence

```bash
sudo systemctl stop rss-news-agent
# Le site reste en ligne (nginx continue de servir les fichiers existants)
```

### Supprimer un article publié

```bash
rm /var/www/rss-news-agent/site/articles/NOM-DU-FICHIER.html

# Supprimer de la base
sqlite3 /var/lib/rss-news-agent/state.db \
  "DELETE FROM published_articles WHERE article_slug = 'NOM-DU-SLUG';"

# Reconstruire l'index
sudo -u rssagent /opt/rss-news-agent/.venv/bin/rss-news-agent \
  --config /opt/rss-news-agent/config.yaml --once
```

---

*Document généré pour la version 0.2.0 — RSS News Agent*
