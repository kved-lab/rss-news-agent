# RSS News Agent

Agent qui lit des flux RSS, génère des articles en français via OpenAI et publie un **site HTML statique** : 10 tuiles récentes en page d'accueil, liste complète dans la sidebar avec recherche intégrée.

## Architecture

```
RSS Feeds → Poller → SQLite (déduplication) → Writer (OpenAI) → Site HTML statique
                                               ↑
                                          Config (.env / config.yaml)
```

## Site généré

```
site/
├── index.html          ← 10 tuiles + sidebar complète + recherche
└── articles/
    └── *.html          ← une page par article
```

## Installation rapide

```bash
git clone https://github.com/VOTRE_ORG/rss-news-agent
cd rss-news-agent
python -m venv .venv && source .venv/bin/activate
pip install .
cp config.yaml.example config.yaml
# Éditez config.yaml avec votre clé OpenAI et vos flux RSS
rss-news-agent --once
# Ouvrez site/index.html dans votre navigateur
```

## Configuration

Copiez `config.yaml.example` en `config.yaml` et renseignez :

| Clé | Env | Description |
|-----|-----|-------------|
| `rss_feeds` | `RNA_RSS_FEEDS` | URLs de flux, séparées par virgule |
| `openai_api_key` | `RNA_OPENAI_API_KEY` | Clé OpenAI |
| `openai_model` | `RNA_OPENAI_MODEL` | Modèle (défaut : `gpt-4o`) |
| `article_prompt` | `RNA_ARTICLE_PROMPT` | Invite de rédaction |
| `title_prompt` | `RNA_TITLE_PROMPT` | Invite pour le titre |
| `site_output_dir` | `RNA_SITE_OUTPUT_DIR` | Répertoire de sortie HTML (défaut : `site`) |
| `site_title` | `RNA_SITE_TITLE` | Titre affiché dans le navigateur |
| `poll_interval_seconds` | `RNA_POLL_INTERVAL` | Intervalle de polling (défaut : 900 s) |

## Démarrage

```bash
# Mode boucle (systemd)
rss-news-agent

# Mode cron (un seul cycle)
rss-news-agent --once
```

## Servir le site

```bash
# Développement local
python -m http.server 8080 --bind 127.0.0.1 --directory site

# Production : nginx → pointer DocumentRoot sur site_output_dir
# Voir docs/integration-guide.md section 7
```

## CI/CD — déploiement en mode PULL

Le serveur tire lui-même le code depuis GitHub. GitHub n'a **aucun accès SSH** au serveur.

```
GitHub (main) ←── git fetch ── Serveur Unix (timer systemd, toutes les 5 min)
                                   └─ si nouveau commit → git pull → pip install → restart
```

| Workflow | Déclencheur | Action |
|---|---|---|
| `ci.yml` | Tout push / PR | Tests + lint |
| `cd.yml` | Push sur `main` | Build + push Docker Hub uniquement |

Secrets GitHub nécessaires : `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` (plus de `DEPLOY_SSH_KEY`).

## Provisioning serveur

```bash
sudo bash deploy/provision.sh
# Le timer de pull est installé et activé automatiquement
# Vérifier : sudo systemctl list-timers rss-agent-pull.timer

# Activer puis démarrer le timer horaire RSS News Agent
sudo systemctl start rss-news-agent-hourly.timer

# Vérifier la prochaine exécution
sudo systemctl list-timers rss-news-agent-hourly.timer

# Consulter les logs du cycle horaire
sudo journalctl -t rss-news-agent-hourly -n 30 --no-pager
```

## Tests

```bash
pip install pytest pytest-cov
pytest
```

## Documentation

| Guide | Public |
|-------|--------|
| [`docs/integration-guide.md`](docs/integration-guide.md) | Intégrateur |
| [`docs/operations-guide.md`](docs/operations-guide.md) | Opérateur / SRE |

## Docker

```bash
docker compose -f docker/docker-compose.yml up -d
```

## Licence

MIT
