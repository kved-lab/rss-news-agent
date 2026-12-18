# RSS News Agent

Agent qui lit des flux RSS, génère des articles en français via OpenAI et les publie automatiquement sur WordPress.

## Architecture

```
RSS Feeds → Poller → State (SQLite) → Writer (OpenAI) → Publisher (WP REST API)
                                       ↑
                                  Config (.env / config.yaml)
```

## Installation rapide

```bash
git clone https://github.com/VOTRE_ORG/rss-news-agent
cd rss-news-agent
python -m venv .venv && source .venv/bin/activate
pip install .
cp config.yaml.example config.yaml
# Éditez config.yaml avec vos clés
rss-news-agent --once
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
| `wp_url` | `RNA_WP_URL` | URL du site WordPress |
| `wp_user` | `RNA_WP_USER` | Nom d'utilisateur WordPress |
| `wp_app_password` | `RNA_WP_APP_PASSWORD` | [Application Password](https://make.wordpress.org/core/2020/11/05/application-passwords-integration-guide/) WordPress |
| `wp_status` | `RNA_WP_STATUS` | `publish` ou `draft` |
| `poll_interval_seconds` | `RNA_POLL_INTERVAL` | Intervalle de polling (défaut : 900 s) |

## Démarrage en mode daemon

```bash
# Mode boucle (systemd)
rss-news-agent

# Mode cron (un seul cycle)
rss-news-agent --once
```

## Provisioning serveur

```bash
# Sur le serveur Ubuntu/Debian, en root :
curl -sSL https://raw.githubusercontent.com/VOTRE_ORG/rss-news-agent/main/deploy/provision.sh | sudo bash
```

## CI/CD (GitHub Actions)

| Workflow | Déclencheur | Action |
|---|---|---|
| `ci.yml` | Tout push / PR | Tests + lint |
| `cd.yml` | Push sur `main` | Deploy SSH + Docker Hub |

### Secrets GitHub requis

```
DEPLOY_HOST        — IP ou FQDN du serveur
DEPLOY_USER        — utilisateur SSH (avec sudo passwordless sur update.sh)
DEPLOY_SSH_KEY     — clé privée SSH (RSA ou Ed25519)
DEPLOY_PORT        — port SSH (défaut : 22)
DOCKERHUB_USERNAME — nom d'utilisateur Docker Hub
DOCKERHUB_TOKEN    — token Docker Hub
```

## Tests

```bash
pip install pytest pytest-cov
pytest
```

## Docker

```bash
docker compose -f docker/docker-compose.yml up -d
```

## Licence

MIT
