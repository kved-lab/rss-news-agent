# Guide opérateur — RSS News Agent

**Version :** 0.1.0  
**Public :** équipes d'exploitation, SRE, administrateurs système

---

## Table des matières

1. [Démarrage et arrêt](#1-démarrage-et-arrêt)
2. [Vérifier l'état du service](#2-vérifier-létat-du-service)
3. [Consulter les logs](#3-consulter-les-logs)
4. [Surveiller les publications](#4-surveiller-les-publications)
5. [Alertes recommandées](#5-alertes-recommandées)
6. [Sauvegardes](#6-sauvegardes)
7. [Restauration](#7-restauration)
8. [Rotation des secrets](#8-rotation-des-secrets)
9. [Mise à l'échelle et tuning](#9-mise-à-léchelle-et-tuning)
10. [Procédures d'urgence](#10-procédures-durgence)

---

## 1. Démarrage et arrêt

```bash
# Démarrer
sudo systemctl start rss-news-agent

# Arrêter proprement (attend la fin du cycle en cours)
sudo systemctl stop rss-news-agent

# Redémarrer (après un changement de config)
sudo systemctl restart rss-news-agent

# Désactiver le démarrage automatique
sudo systemctl disable rss-news-agent
```

> **Arrêt propre :** systemd envoie `SIGTERM` puis attend 90 s avant `SIGKILL`. Le cycle en cours se termine normalement ; un article en cours de génération est abandonné mais son GUID est déjà marqué traité — il ne sera pas rejoué.

---

## 2. Vérifier l'état du service

```bash
sudo systemctl status rss-news-agent
```

Sortie attendue en fonctionnement normal :
```
● rss-news-agent.service — RSS News Agent
     Loaded: loaded (/etc/systemd/system/rss-news-agent.service; enabled)
     Active: active (running) since ...
   Main PID: 12345 (rss-news-agent)
```

États possibles :

| État | Signification | Action |
|------|--------------|--------|
| `active (running)` | Normal | — |
| `activating` | Démarrage en cours | Attendre 30 s |
| `failed` | Crash non récupéré | Voir section 10 |
| `inactive (dead)` | Arrêté manuellement | `systemctl start` |

---

## 3. Consulter les logs

```bash
# Suivi en temps réel
sudo journalctl -fu rss-news-agent

# Dernières 200 lignes
sudo journalctl -u rss-news-agent -n 200 --no-pager

# Filtrer les erreurs uniquement
sudo journalctl -u rss-news-agent -p err --no-pager

# Plage horaire
sudo journalctl -u rss-news-agent --since "2024-01-15 08:00" --until "2024-01-15 10:00"

# Exporter vers un fichier
sudo journalctl -u rss-news-agent --since today > /tmp/rss-agent-$(date +%Y%m%d).log
```

### Lire un cycle normal dans les logs

```
[INFO] Lecture du flux : https://feeds.lemonde.fr/rss/une.xml
[INFO] Lecture du flux : https://feeds.bbci.co.uk/news/world/rss.xml
[INFO] 2 nouvel(s) item(s) trouvé(s).
[INFO] Génération de l'article pour : Accord climatique à la COP31
[INFO] Article publié : id=1042 url=https://monsite.com/?p=1042
[INFO] Génération de l'article pour : Tensions en mer de Chine
[INFO] Article publié : id=1043 url=https://monsite.com/?p=1043
[INFO] Cycle terminé : 2 article(s) publié(s).
```

---

## 4. Surveiller les publications

### Derniers articles publiés

```bash
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT id, article_title, wp_url, published_at
   FROM published_articles
   ORDER BY published_at DESC LIMIT 20;"
```

### Nombre total d'articles publiés

```bash
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT COUNT(*) AS total FROM published_articles;"
```

### Items traités par flux

```bash
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT feed_url, COUNT(*) AS items
   FROM processed_items
   GROUP BY feed_url
   ORDER BY items DESC;"
```

### Vérifier le dernier article sur WordPress

```bash
curl -s "https://VOTRE-SITE.com/wp-json/wp/v2/posts?per_page=1&orderby=date" \
  | python3 -c "import sys,json; p=json.load(sys.stdin)[0]; print(p['date'], p['title']['rendered'])"
```

---

## 5. Alertes recommandées

### 5.1 Via journald + systemd (sans outil externe)

Surveiller les redémarrages automatiques du service :

```bash
# Nombre de redémarrages depuis minuit
sudo systemctl show rss-news-agent --property=NRestarts
```

### 5.2 Script de monitoring simple (cron)

Créez `/opt/rss-news-agent/deploy/check-health.sh` :

```bash
#!/usr/bin/env bash
# Alerte si le service est arrêté ou si aucun article n'a été publié depuis 2h

SERVICE="rss-news-agent"
ALERT_EMAIL="ops@mondomaine.com"
DB="/var/lib/rss-news-agent/state.db"

# Vérifier que le service tourne
if ! systemctl is-active --quiet "$SERVICE"; then
  echo "ALERTE : $SERVICE est arrêté !" | mail -s "[$SERVICE] Service DOWN" "$ALERT_EMAIL"
  exit 1
fi

# Vérifier qu'un article a été publié dans les 2 dernières heures
# (utile si les flux sont très actifs)
RECENT=$(sqlite3 "$DB" \
  "SELECT COUNT(*) FROM published_articles
   WHERE published_at > datetime('now', '-2 hours');")

if [ "$RECENT" -eq 0 ]; then
  echo "INFO : Aucun article publié depuis 2h (normal si flux calme)." \
    | mail -s "[$SERVICE] Activité nulle" "$ALERT_EMAIL"
fi
```

Ajout au cron root (`sudo crontab -e`) :

```cron
*/30 * * * * /bin/bash /opt/rss-news-agent/deploy/check-health.sh
```

### 5.3 Intégration Prometheus / Grafana (optionnel)

Exposez les métriques via un exporter systemd standard. Métriques utiles :

| Métrique | Source | Seuil d'alerte |
|----------|--------|---------------|
| `systemd_unit_active_state` | node_exporter | `!= 1` → DOWN |
| Articles publiés / heure | SQLite query | `= 0` pendant > 4h |
| Taille de `state.db` | `du -b` | > 500 MB |

---

## 6. Sauvegardes

### Ce qu'il faut sauvegarder

| Fichier | Contenu | Criticité |
|---------|---------|-----------|
| `/var/lib/rss-news-agent/state.db` | Historique des items traités et publiés | Haute |
| `/opt/rss-news-agent/config.yaml` | Configuration + prompts | Haute |
| `/opt/rss-news-agent/.env` | Secrets (si utilisé) | Haute |

> WordPress est la source de vérité des articles publiés. La base SQLite n'est que l'état de déduplication — sa perte entraîne seulement une republication des items récents des flux.

### Script de sauvegarde quotidienne

```bash
#!/usr/bin/env bash
# /opt/rss-news-agent/deploy/backup.sh
set -euo pipefail

BACKUP_DIR="/var/backups/rss-news-agent"
DATE=$(date +%Y%m%d_%H%M)
mkdir -p "$BACKUP_DIR"

# Sauvegarde SQLite (snapshot atomique)
sqlite3 /var/lib/rss-news-agent/state.db ".backup $BACKUP_DIR/state_$DATE.db"

# Sauvegarde config (sans les secrets en clair dans les logs)
cp /opt/rss-news-agent/config.yaml "$BACKUP_DIR/config_$DATE.yaml"

# Rotation : garder 30 jours
find "$BACKUP_DIR" -name "*.db" -mtime +30 -delete
find "$BACKUP_DIR" -name "*.yaml" -mtime +30 -delete

echo "Sauvegarde terminée : $BACKUP_DIR"
```

Cron quotidien (`sudo crontab -e`) :

```cron
0 3 * * * /bin/bash /opt/rss-news-agent/deploy/backup.sh >> /var/log/rss-agent-backup.log 2>&1
```

---

## 7. Restauration

### Restaurer la base SQLite

```bash
sudo systemctl stop rss-news-agent

# Remplacer la base par la sauvegarde
sudo cp /var/backups/rss-news-agent/state_YYYYMMDD_HHMM.db \
        /var/lib/rss-news-agent/state.db

sudo chown rssagent:rssagent /var/lib/rss-news-agent/state.db

sudo systemctl start rss-news-agent
```

### Repartir de zéro (re-publication de tous les items)

> ⚠️ Cela republiera les articles récents déjà présents dans les flux RSS.

```bash
sudo systemctl stop rss-news-agent
sudo rm /var/lib/rss-news-agent/state.db
sudo systemctl start rss-news-agent
```

---

## 8. Rotation des secrets

### Rotation de la clé OpenAI

1. Sur [platform.openai.com](https://platform.openai.com), créez une nouvelle clé et révoquez l'ancienne.
2. Sur le serveur :
   ```bash
   sudo nano /opt/rss-news-agent/config.yaml
   # Mettez à jour openai_api_key
   sudo systemctl restart rss-news-agent
   ```
3. Dans GitHub Actions : mettez à jour le secret `DEPLOY_SSH_KEY` si nécessaire.

### Rotation du mot de passe d'application WordPress

1. Dans l'admin WordPress → Utilisateurs → Votre profil → Mots de passe d'application.
2. Révoquez l'ancien, générez-en un nouveau.
3. Sur le serveur :
   ```bash
   sudo nano /opt/rss-news-agent/config.yaml
   # Mettez à jour wp_app_password
   sudo systemctl restart rss-news-agent
   ```

---

## 9. Mise à l'échelle et tuning

### Réduire les coûts OpenAI

| Action | Économie estimée |
|--------|-----------------|
| Passer de `gpt-4o` à `gpt-4o-mini` | ~95 % |
| Augmenter `poll_interval_seconds` à 3600 | Proportionnel au trafic |
| Passer `wp_status: draft` pour filtrer les articles peu pertinents | Variable |

```yaml
openai_model: "gpt-4o-mini"
poll_interval_seconds: 3600
```

### Plusieurs flux à haute fréquence

Si le volume est élevé (> 50 items/heure), réduisez l'intervalle mais surveillez les rate limits OpenAI. La base SQLite gère sans problème jusqu'à plusieurs millions d'items.

### Plusieurs instances (flux différents)

Dupliquez le service systemd avec un fichier de config différent :

```bash
sudo cp /etc/systemd/system/rss-news-agent.service \
        /etc/systemd/system/rss-news-agent-tech.service
# Modifiez ExecStart pour pointer sur config-tech.yaml
sudo systemctl daemon-reload
sudo systemctl enable --now rss-news-agent-tech
```

---

## 10. Procédures d'urgence

### Le service est en état `failed`

```bash
# Lire la cause du crash
sudo journalctl -u rss-news-agent -n 50 --no-pager | grep -E "CRITICAL|Error|Traceback"

# Réinitialiser le compteur d'échecs et redémarrer
sudo systemctl reset-failed rss-news-agent
sudo systemctl start rss-news-agent
```

Causes les plus fréquentes :

| Message dans les logs | Cause | Solution |
|----------------------|-------|---------|
| `Configuration invalide` | Paramètre manquant ou erroné | Corriger `config.yaml` |
| `RNA_OPENAI_API_KEY est requise` | Clé absente | Ajouter la clé |
| `No module named ...` | Virtualenv corrompu | `pip install /opt/rss-news-agent` |

### Arrêt d'urgence des publications

Pour stopper toutes les publications sans arrêter le service :

```yaml
# Dans config.yaml
wp_status: "draft"
```

```bash
sudo systemctl restart rss-news-agent
```

Les articles continueront d'être générés mais resteront en brouillon dans WordPress.

### Purger les articles brouillons WordPress en masse

Via WP-CLI sur le serveur WordPress :

```bash
wp post delete $(wp post list --post_status=draft --format=ids) --force
```

---

*Document généré pour la version 0.1.0 — RSS News Agent*
