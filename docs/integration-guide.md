# Guide d'intégration — RSS News Agent

**Version :** 0.3.0  
**Public :** intégrateurs et administrateurs système

---

## Table des matières

1. [Vue d'ensemble](#1-vue-densemble)
2. [Prérequis](#2-prérequis)
3. [Obtenir les credentials](#3-obtenir-les-credentials)
4. [Installation sur un serveur Unix](#4-installation-sur-un-serveur-unix)
5. [Configuration](#5-configuration)
6. [Vérification de l'installation](#6-vérification-de-linstallation)
7. [Servir le site HTML statique](#7-servir-le-site-html-statique)
8. [CI/CD — GitHub Actions](#8-cicd--github-actions)
9. [Docker](#9-docker)
10. [Supervision et logs](#10-supervision-et-logs)
11. [Mise à jour](#11-mise-à-jour)
12. [Résolution des problèmes](#12-résolution-des-problèmes)
13. [Référence des paramètres](#13-référence-des-paramètres)

---

## 1. Vue d'ensemble

L'agent tourne en arrière-plan sur un serveur Unix. Toutes les N minutes (défaut : 15 min), il :

```
Flux RSS → Poller → SQLite (déduplication) → OpenAI → Site HTML statique
```

1. Lit les flux RSS configurés.
2. Ignore les items déjà traités (base SQLite).
3. Envoie chaque nouvel item à OpenAI pour générer un article et un titre.
4. Écrit une page HTML par article dans `site/articles/`.
5. Reconstruit `site/index.html` : 10 tuiles récentes + sidebar complète + recherche.

Le dossier `site/` est un site HTML statique autonome, servi par nginx.

### Déploiement en mode PULL

Le serveur **tire** le code depuis GitHub — GitHub n'a aucun accès SSH au serveur.

```
GitHub (main) ←── git fetch ── Serveur Unix (timer systemd toutes les 5 min)
                                   └─ si nouveau commit → git pull → pip install → restart
```

Avantages : aucun secret à gérer côté GitHub pour le déploiement, le serveur n'est pas exposé.

---

## 2. Prérequis

| Composant | Version minimale |
|-----------|-----------------|
| Ubuntu / Debian | 22.04 / 12 |
| Python | 3.11 |
| nginx ou Apache | — |
| Accès root (provisioning) | — |
| Compte OpenAI | Accès API activé |
| GitHub | Dépôt + secrets CI/CD |

---

## 3. Obtenir les credentials

### Clé API OpenAI

1. Connectez-vous sur [platform.openai.com](https://platform.openai.com).
2. Menu → **API keys** → **Create new secret key**.
3. Copiez la clé (elle ne sera plus affichée ensuite).
4. Assurez-vous que le compte dispose de crédits ou d'un abonnement actif.

### Clé SSH pour le déploiement (dépôt privé uniquement)

L'agent fonctionne en mode PULL : c'est le serveur qui tire le code depuis GitHub, pas l'inverse. GitHub n'a donc pas besoin d'accéder au serveur.

Pour un dépôt privé, générez une Deploy Key sur le serveur et ajoutez la clé **publique** dans GitHub (lecture seule) :

```bash
# Sur le serveur, en root
ssh-keygen -t ed25519 -C "pull-deploy" -f /root/.ssh/github_deploy -N ""
cat /root/.ssh/github_deploy.pub
# Collez cette clé publique dans GitHub → Dépôt → Settings → Deploy keys (Read-only)
```

Pour un dépôt public, aucune clé SSH n'est nécessaire.

---

## 4. Installation sur un serveur Unix

### Provisioning automatique

Depuis le serveur, en root :

```bash
curl -sSL https://raw.githubusercontent.com/VOTRE_ORG/rss-news-agent/main/deploy/provision.sh \
  | sudo bash
```

Le script effectue :
- Installation de Python 3.12, git, nginx, sqlite3
- Création de l'utilisateur système `rssagent`
- Clone du dépôt dans `/opt/rss-news-agent`
- Virtualenv + installation des dépendances
- Répertoire de données `/var/lib/rss-news-agent`
- Répertoire du site `/var/www/rss-news-agent/site`
- Service systemd `rss-news-agent`
- Timer systemd `rss-news-agent-hourly.timer` pour lancer un cycle toutes les heures
- Configuration nginx

### Après le provisioning

```bash
sudo nano /opt/rss-news-agent/config.yaml   # renseigner RNA_OPENAI_API_KEY et les flux
sudo systemctl start rss-news-agent
sudo journalctl -fu rss-news-agent

# Activer le cycle automatique toutes les heures
sudo systemctl start rss-news-agent-hourly.timer
sudo systemctl list-timers rss-news-agent-hourly.timer
```

### Structure sur le serveur

```
/opt/rss-news-agent/          ← code + config
├── .venv/
├── config.yaml               ← chmod 600
└── deploy/
    ├── run-rss-news-agent.sh
    ├── rss-news-agent-hourly.service
    └── rss-news-agent-hourly.timer

/var/lib/rss-news-agent/      ← données persistantes
└── state.db

/var/www/rss-news-agent/      ← site HTML servi par nginx
└── site/
    ├── index.html
    └── articles/
        └── *.html
```

---

## 5. Configuration

### config.yaml minimal

```yaml
rss_feeds:
  - https://www.lemonde.fr/rss/une.xml
  - https://feeds.bbci.co.uk/news/world/rss.xml

openai_api_key: "sk-..."
openai_model: "gpt-4o"

site_output_dir: "/var/www/rss-news-agent/site"
site_title: "Revue de presse"

poll_interval_seconds: 900
```

### Personnaliser l'invite de rédaction

```yaml
article_prompt: >
  Tu rédiges un article de presse en français pour un public cultivé.
  Structure ton article : 1. Contexte 2. Enjeux 3. Perspectives.
  Ton : objectif, sans esprit partisan, lucide et positif.
  Longueur : 400 à 600 mots. Format : HTML avec balises <h2>, <p>.

title_prompt: >
  Génère un titre de presse court (6 mots maximum), factuel et évocateur.
```

---

## 6. Vérification de l'installation

### Test rapide (un seul cycle)

```bash
sudo -u rssagent /opt/rss-news-agent/.venv/bin/rss-news-agent \
  --config /opt/rss-news-agent/config.yaml \
  --once \
  --log-level DEBUG
```

Résultat attendu :
```
[INFO] Cycle terminé : 1 article(s) publié(s).
```

Vérifier la présence du fichier généré :

```bash
ls /var/www/rss-news-agent/site/articles/
ls /var/www/rss-news-agent/site/index.html
```

---

## 7. Servir le site HTML statique

### nginx (recommandé)

```nginx
# /etc/nginx/sites-available/rss-news-agent
server {
    listen 80;
    server_name votre-domaine.com;
    root /var/www/rss-news-agent/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/rss-news-agent /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### HTTPS avec Certbot

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d votre-domaine.com
```

### Apache

```apache
<VirtualHost *:80>
    ServerName votre-domaine.com
    DocumentRoot /var/www/rss-news-agent/site
    <Directory /var/www/rss-news-agent/site>
        Options -Indexes
        AllowOverride None
        Require all granted
    </Directory>
</VirtualHost>
```

---

## 8. CI/CD — GitHub Actions

### Mode PULL — rôles des workflows

| Workflow | Déclencheur | Ce qu'il fait |
|---|---|---|
| `ci.yml` | Tout push / PR | Tests + lint |
| `cd.yml` | Push sur `main` | Build + push image Docker Hub |

Le serveur **ne reçoit rien de GitHub**. Il tire lui-même le code via le timer systemd `rss-agent-pull.timer` (toutes les 5 min). Le workflow `cd.yml` ne contient plus de step SSH.

### Secrets GitHub requis (uniquement pour Docker Hub)

| Secret | Description |
|--------|-------------|
| `DOCKERHUB_USERNAME` | Docker Hub username |
| `DOCKERHUB_TOKEN` | Docker Hub access token |

> Si vous ne publiez pas d'image Docker, vous pouvez supprimer `cd.yml` entièrement.

### Accès GitHub depuis le serveur

**Dépôt public :** aucune configuration nécessaire, l'URL HTTPS suffit.

**Dépôt privé :** créez une Deploy Key (lecture seule) sur le serveur et ajoutez-la dans GitHub → Settings → Deploy keys.

```bash
# Sur le serveur, en root
ssh-keygen -t ed25519 -C "pull-deploy" -f /root/.ssh/github_deploy -N ""
cat /root/.ssh/github_deploy.pub
# Collez cette clé dans GitHub → Dépôt → Settings → Deploy keys (Read-only)
```

Puis dans `/opt/rss-news-agent/.git/config`, assurez-vous que l'URL utilise SSH :
```
url = git@github.com:VOTRE_ORG/rss-news-agent.git
```

### Vérifier que le pull automatique fonctionne

```bash
# Statut du timer
sudo systemctl status rss-agent-pull.timer
sudo systemctl list-timers rss-agent-pull.timer

# Logs des pulls
sudo journalctl -t rss-agent-pull -n 20

# Déclencher un pull immédiat (test)
sudo systemctl start rss-agent-pull.service
sudo journalctl -t rss-agent-pull -n 10
```

### Vérifier le cycle horaire

Le timer `rss-news-agent-hourly.timer` lance `run-rss-news-agent.sh` toutes les heures.
Le script exécute `python -m rss_news_agent --once` avec la configuration
`/opt/rss-news-agent/config.yaml`.

```bash
# Statut et prochaine exécution
sudo systemctl status rss-news-agent-hourly.timer
sudo systemctl list-timers rss-news-agent-hourly.timer

# Logs des cycles horaires
sudo journalctl -t rss-news-agent-hourly -n 20

# Déclencher un cycle immédiat (test)
sudo systemctl start rss-news-agent-hourly.service
sudo journalctl -t rss-news-agent-hourly -n 10
```

---

## 9. Docker

```bash
cp config.yaml.example config.yaml
nano config.yaml

docker compose -f docker/docker-compose.yml up -d
docker compose -f docker/docker-compose.yml logs -f
```

Le dossier `site/` est monté comme volume et peut être servi par nginx sur l'hôte.

---

## 10. Supervision et logs

```bash
sudo journalctl -fu rss-news-agent
sudo journalctl -u rss-news-agent -n 100

# Cycles horaires
sudo journalctl -t rss-news-agent-hourly -n 100
```

Consulter les articles publiés :

```bash
sqlite3 /var/lib/rss-news-agent/state.db \
  "SELECT article_title, published_at FROM published_articles ORDER BY published_at DESC LIMIT 10;"
```

---

## 11. Mise à jour

### Automatique (mode pull)

Le timer `rss-agent-pull.timer` vérifie GitHub toutes les 5 min. Si un commit est disponible sur `main`, il tire, réinstalle et redémarre le service.

### Manuelle (force un pull immédiat)

```bash
sudo systemctl start rss-agent-pull.service
sudo journalctl -t rss-agent-pull -n 10
```

---

## 12. Résolution des problèmes

| Symptôme | Cause probable | Solution |
|----------|---------------|---------|
| `site/` vide après le premier cycle | Flux RSS inaccessible | `curl -I URL_DU_FLUX` depuis le serveur |
| `index.html` ne se met pas à jour | Droits en écriture sur `site/` | `chown -R rssagent /var/www/rss-news-agent/site` |
| Erreur OpenAI `RateLimitError` | Quota dépassé | Augmenter `poll_interval_seconds` |
| Service en état `failed` | Config invalide | `journalctl -u rss-news-agent -n 50 | grep CRITICAL` |
| nginx retourne 404 | `root` incorrect dans la config nginx | Vérifier le chemin `DocumentRoot` |

---

## 13. Référence des paramètres

| Paramètre `config.yaml` | Variable d'env | Type | Défaut | Obligatoire |
|------------------------|----------------|------|--------|-------------|
| `rss_feeds` | `RNA_RSS_FEEDS` | liste / CSV | — | ✅ |
| `openai_api_key` | `RNA_OPENAI_API_KEY` | string | — | ✅ |
| `openai_model` | `RNA_OPENAI_MODEL` | string | `gpt-4o` | — |
| `article_prompt` | `RNA_ARTICLE_PROMPT` | string | voir code | — |
| `title_prompt` | `RNA_TITLE_PROMPT` | string | voir code | — |
| `site_output_dir` | `RNA_SITE_OUTPUT_DIR` | path | `site` | — |
| `site_title` | `RNA_SITE_TITLE` | string | `Revue de presse` | — |
| `db_path` | `RNA_DB_PATH` | path | `data/state.db` | — |
| `poll_interval_seconds` | `RNA_POLL_INTERVAL` | int (secondes) | `900` | — |

---

*Document généré pour la version 0.2.0 — RSS News Agent*
