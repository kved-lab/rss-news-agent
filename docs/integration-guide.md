# Guide d'intégration — RSS News Agent

**Version :** 0.1.0  
**Public :** intégrateurs et administrateurs système

---

## Table des matières

1. [Vue d'ensemble](#1-vue-densemble)
2. [Prérequis](#2-prérequis)
3. [Obtenir les credentials](#3-obtenir-les-credentials)
4. [Installation sur un serveur Unix](#4-installation-sur-un-serveur-unix)
5. [Configuration](#5-configuration)
6. [Vérification de l'installation](#6-vérification-de-linstallation)
7. [CI/CD — GitHub Actions](#7-cicd--github-actions)
8. [Docker](#8-docker)
9. [Supervision et logs](#9-supervision-et-logs)
10. [Mise à jour](#10-mise-à-jour)
11. [Résolution des problèmes](#11-résolution-des-problèmes)
12. [Référence des paramètres](#12-référence-des-paramètres)

---

## 1. Vue d'ensemble

L'agent tourne en arrière-plan sur un serveur Unix. Toutes les N minutes (défaut : 15 min), il :

```
Flux RSS → Poller → SQLite (déduplication) → OpenAI → WordPress REST API
```

1. Lit les flux RSS configurés.
2. Ignore les items déjà traités (base SQLite).
3. Envoie chaque nouvel item à OpenAI pour générer un article et un titre.
4. Publie l'article sur WordPress via l'API REST v2.

---

## 2. Prérequis

| Composant | Version minimale |
|-----------|-----------------|
| Ubuntu / Debian | 22.04 / 12 |
| Python | 3.11 |
| Accès root (provisioning) | — |
| Compte OpenAI | Accès API activé |
| WordPress | 5.6+ (REST API v2 + Application Passwords) |
| GitHub | Dépôt + secrets CI/CD |

---

## 3. Obtenir les credentials

### 3.1 Clé API OpenAI

1. Connectez-vous sur [platform.openai.com](https://platform.openai.com).
2. Menu → **API keys** → **Create new secret key**.
3. Copiez la clé (elle ne sera plus affichée ensuite).
4. Assurez-vous que le compte dispose de crédits ou d'un abonnement actif.

### 3.2 Application Password WordPress

L'API REST de WordPress utilise les **Application Passwords** (introduits dans WP 5.6).

1. Dans l'admin WordPress : **Utilisateurs → Votre profil**.
2. Descendez jusqu'à **Mots de passe d'application**.
3. Donnez un nom (ex : `rss-news-agent`) et cliquez **Ajouter**.
4. Copiez le mot de passe affiché (format : `xxxx xxxx xxxx xxxx xxxx xxxx`).

> **Prérequis WordPress :** le site doit être en HTTPS. L'API REST doit être accessible (non bloquée par un plugin de sécurité). Vérifiez avec :
> ```bash
> curl https://VOTRE-SITE.com/wp-json/wp/v2/posts
> ```

### 3.3 Clé SSH pour le déploiement

Sur votre machine locale :

```bash
ssh-keygen -t ed25519 -C "deploy-rss-agent" -f ~/.ssh/deploy_rss_agent
# Ajouter la clé publique sur le serveur
ssh-copy-id -i ~/.ssh/deploy_rss_agent.pub user@SERVEUR
```

La clé **privée** (`~/.ssh/deploy_rss_agent`) sera copiée dans le secret GitHub `DEPLOY_SSH_KEY`.

---

## 4. Installation sur un serveur Unix

### 4.1 Provisioning automatique

Depuis le serveur, en root :

```bash
# 1. Clonez le dépôt (ou téléchargez le script)
curl -sSL https://raw.githubusercontent.com/VOTRE_ORG/rss-news-agent/main/deploy/provision.sh \
  | sudo bash
```

Le script effectue automatiquement :
- Installation de Python 3.12, git, sqlite3
- Création de l'utilisateur système `rssagent` (sans shell, sans home)
- Clone du dépôt dans `/opt/rss-news-agent`
- Création d'un virtualenv et installation des dépendances
- Création du répertoire de données `/var/lib/rss-news-agent`
- Installation et activation du service systemd `rss-news-agent`

### 4.2 Après le provisioning

```bash
# Éditez la configuration
sudo nano /opt/rss-news-agent/config.yaml

# Ou utilisez un fichier .env (les variables RNA_* surchargent config.yaml)
sudo nano /opt/rss-news-agent/.env
```

```bash
# Démarrez le service
sudo systemctl start rss-news-agent

# Vérifiez qu'il tourne
sudo systemctl status rss-news-agent
```

### 4.3 Structure du serveur après installation

```
/opt/rss-news-agent/        ← code + config (propriétaire : root)
├── .venv/                  ← environnement Python
├── config.yaml             ← configuration (chmod 600, propriétaire : rssagent)
├── .env                    ← secrets (chmod 600, propriétaire : rssagent) [optionnel]
└── deploy/

/var/lib/rss-news-agent/    ← données persistantes (propriétaire : rssagent)
└── state.db                ← base SQLite des items traités
```

---

## 5. Configuration

La configuration se fait via **`config.yaml`** et/ou des **variables d'environnement**. Les variables d'environnement ont toujours priorité.

### 5.1 Fichier config.yaml minimal

```yaml
rss_feeds:
  - https://www.lemonde.fr/rss/une.xml
  - https://feeds.bbci.co.uk/news/world/rss.xml

openai_api_key: "sk-..."
openai_model: "gpt-4o"

wp_url: "https://monsite.com"
wp_user: "admin"
wp_app_password: "xxxx xxxx xxxx xxxx xxxx xxxx"

wp_status: "publish"   # ou "draft" pour validation manuelle
poll_interval_seconds: 900
```

### 5.2 Personnaliser l'invite de rédaction

La qualité des articles dépend directement du prompt. Exemple avancé :

```yaml
article_prompt: >
  Tu rédiges un article de presse en français pour un public cultivé.
  Structure ton article en trois parties :
  1. Contexte — rappelle les faits et les acteurs.
  2. Enjeux — explique ce qui est en jeu à court et long terme.
  3. Perspectives — propose des pistes de résolution ou des évolutions probables.
  Ton : objectif, sans esprit partisan, lucide et positif.
  Longueur : 400 à 600 mots. Format : HTML avec balises <h2>, <p>.

title_prompt: >
  Génère un titre de presse court (6 mots maximum), factuel et évocateur.
  Pas de point d'interrogation, pas de sensationnalisme.
```

### 5.3 Mode brouillon (validation avant publication)

Pour relire les articles avant publication :

```yaml
wp_status: "draft"
```

Les articles apparaîtront dans **Articles → Brouillons** dans l'admin WordPress.

---

## 6. Vérification de l'installation

### Test rapide (un seul cycle)

```bash
sudo -u rssagent /opt/rss-news-agent/.venv/bin/rss-news-agent \
  --config /opt/rss-news-agent/config.yaml \
  --once \
  --log-level DEBUG
```

Résultat attendu en fin de log :
```
[INFO] Cycle terminé : 1 article(s) publié(s).
```

### Vérification WordPress

```bash
curl -s https://VOTRE-SITE.com/wp-json/wp/v2/posts?per_page=1 \
  | python3 -m json.tool | grep '"title"'
```

### Test de connectivité API WordPress

```bash
curl -u "admin:xxxx xxxx xxxx xxxx" \
  https://VOTRE-SITE.com/wp-json/wp/v2/posts \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"title":"Test","content":"Test","status":"draft"}' \
  | python3 -m json.tool | grep '"id"'
```

---

## 7. CI/CD — GitHub Actions

### 7.1 Secrets à configurer

Dans **GitHub → Settings → Secrets and variables → Actions** :

| Secret | Description | Exemple |
|--------|-------------|---------|
| `DEPLOY_HOST` | IP ou FQDN du serveur | `203.0.113.42` |
| `DEPLOY_USER` | Utilisateur SSH | `ubuntu` |
| `DEPLOY_SSH_KEY` | Clé privée SSH (contenu complet) | `-----BEGIN OPENSSH...` |
| `DEPLOY_PORT` | Port SSH (optionnel, défaut 22) | `22` |
| `DOCKERHUB_USERNAME` | Nom d'utilisateur Docker Hub | `monorg` |
| `DOCKERHUB_TOKEN` | Token Docker Hub | `dckr_pat_...` |

### 7.2 Droits sudo sans mot de passe pour update.sh

Sur le serveur, l'utilisateur SSH de déploiement doit pouvoir lancer `update.sh` en root sans mot de passe :

```bash
# /etc/sudoers.d/deploy-rssagent
ubuntu ALL=(root) NOPASSWD: /bin/bash /opt/rss-news-agent/deploy/update.sh
```

```bash
sudo visudo -f /etc/sudoers.d/deploy-rssagent
# Collez la ligne ci-dessus
```

### 7.3 Flux CI/CD

```
Push sur une branche  →  CI (tests + lint)
Push sur main         →  CI  →  CD (deploy SSH + Docker Hub)
```

Le workflow **ci.yml** exécute :
- `ruff check` (lint)
- `pytest --cov` (tests unitaires + couverture)

Le workflow **cd.yml** exécute :
- Connexion SSH → `sudo bash /opt/rss-news-agent/deploy/update.sh`
- Build et push de l'image Docker sur Docker Hub

---

## 8. Docker

### 8.1 Lancement avec Docker Compose

```bash
# Copiez et configurez
cp config.yaml.example config.yaml
nano config.yaml   # ou créez un fichier .env

# Démarrez
docker compose -f docker/docker-compose.yml up -d

# Logs
docker compose -f docker/docker-compose.yml logs -f
```

### 8.2 Variables d'environnement dans .env

```bash
# .env (ne pas committer)
RNA_OPENAI_API_KEY=sk-...
RNA_WP_URL=https://monsite.com
RNA_WP_USER=admin
RNA_WP_APP_PASSWORD=xxxx xxxx xxxx xxxx
RNA_RSS_FEEDS=https://feeds.lemonde.fr/rss/une.xml,https://feeds.bbci.co.uk/news/world/rss.xml
```

---

## 9. Supervision et logs

### Logs systemd

```bash
# Suivi en temps réel
sudo journalctl -fu rss-news-agent

# 100 dernières lignes
sudo journalctl -u rss-news-agent -n 100

# Depuis une date
sudo journalctl -u rss-news-agent --since "2024-01-15 08:00"
```

### Niveaux de log

| Niveau | Signification |
|--------|--------------|
| `INFO` | Flux normal : cycles, articles publiés |
| `WARNING` | Item ignoré, catégorie manquante |
| `ERROR` | Échec OpenAI ou WordPress sur un item (l'agent continue) |
| `CRITICAL` | Configuration invalide (l'agent s'arrête) |

Changer le niveau en production :

```bash
# Dans config.yaml, modifier la ligne ExecStart du service
# ou relancer avec :
sudo systemctl edit rss-news-agent
# Ajouter dans [Service] :
# ExecStart=
# ExecStart=/opt/rss-news-agent/.venv/bin/rss-news-agent --config /opt/rss-news-agent/config.yaml --log-level DEBUG
```

### Base SQLite (état)

```bash
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT guid, title, processed_at FROM processed_items ORDER BY processed_at DESC LIMIT 10;"

sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT article_title, wp_url, published_at FROM published_articles ORDER BY published_at DESC LIMIT 10;"
```

---

## 10. Mise à jour

### Mise à jour manuelle

```bash
sudo bash /opt/rss-news-agent/deploy/update.sh
```

### Mise à jour automatique via CI/CD

Tout push sur la branche `main` déclenche automatiquement le déploiement (voir section 7).

---

## 11. Résolution des problèmes

### L'agent démarre mais ne publie rien

1. Vérifiez que les flux RSS sont accessibles depuis le serveur :
   ```bash
   curl -I https://VOTRE-FLUX/rss.xml
   ```
2. Vérifiez la base SQLite — tous les items sont peut-être déjà marqués comme traités :
   ```bash
   sqlite3 /var/lib/rss-news-agent/state.db "SELECT COUNT(*) FROM processed_items;"
   ```
3. Passez en mode `--once --log-level DEBUG` pour voir le détail.

### Erreur 401 WordPress

- Le mot de passe d'application est incorrect ou a été révoqué.
- Régénérez-en un nouveau dans l'admin WordPress et mettez à jour `config.yaml`.

### Erreur 403 WordPress

- L'utilisateur WordPress n'a pas le rôle **Éditeur** ou **Administrateur**.
- Vérifiez que les Application Passwords sont activés (parfois désactivés par des plugins de sécurité comme Wordfence).

### Erreur OpenAI `RateLimitError`

- Le compte a atteint son quota. Vérifiez sur [platform.openai.com/usage](https://platform.openai.com/usage).
- Augmentez `poll_interval_seconds` pour réduire la fréquence.

### Le service systemd ne démarre pas

```bash
sudo journalctl -u rss-news-agent -n 50 --no-pager
# Cherchez "CRITICAL" ou "ValueError" — c'est presque toujours une configuration manquante
```

---

## 12. Référence des paramètres

| Paramètre `config.yaml` | Variable d'env | Type | Défaut | Obligatoire |
|------------------------|----------------|------|--------|-------------|
| `rss_feeds` | `RNA_RSS_FEEDS` | liste / CSV | — | ✅ |
| `openai_api_key` | `RNA_OPENAI_API_KEY` | string | — | ✅ |
| `openai_model` | `RNA_OPENAI_MODEL` | string | `gpt-4o` | — |
| `article_prompt` | `RNA_ARTICLE_PROMPT` | string | voir code | — |
| `title_prompt` | `RNA_TITLE_PROMPT` | string | voir code | — |
| `wp_url` | `RNA_WP_URL` | string | — | ✅ |
| `wp_user` | `RNA_WP_USER` | string | — | ✅ |
| `wp_app_password` | `RNA_WP_APP_PASSWORD` | string | — | ✅ |
| `wp_category` | `RNA_WP_CATEGORY` | string | `Actualités` | — |
| `wp_status` | `RNA_WP_STATUS` | `publish`/`draft` | `publish` | — |
| `db_path` | `RNA_DB_PATH` | path | `data/state.db` | — |
| `poll_interval_seconds` | `RNA_POLL_INTERVAL` | int (secondes) | `900` | — |

---

*Document généré pour la version 0.1.0 — RSS News Agent*
