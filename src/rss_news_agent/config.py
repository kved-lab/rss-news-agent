"""Chargement de la configuration depuis les variables d'environnement et config.yaml."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import yaml


PROMPT_DEFAULT = (
    "Rappelle le contexte de l'événement, les acteurs impliqués, les enjeux et, "
    "si nécessaire, les moyens d'y remédier. "
    "Adopte un ton objectif, sans esprit partisan, lucide, positif et éclairé. "
    "Termine par une synthèse en une phrase."
)

TITLE_PROMPT_DEFAULT = (
    "Génère un titre court (8 mots maximum), évocateur et neutre pour cet article."
)


@dataclass
class Config:
    # Flux RSS (liste d'URLs)
    rss_feeds: List[str] = field(default_factory=list)

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # Prompts paramétrables
    article_prompt: str = PROMPT_DEFAULT
    title_prompt: str = TITLE_PROMPT_DEFAULT

    # Site statique
    site_output_dir: str = "site"       # répertoire de sortie du site HTML
    site_title: str = "Revue de presse" # titre affiché dans le navigateur

    # Stockage état
    db_path: str = "data/state.db"

    # Polling
    poll_interval_seconds: int = 900  # 15 min par défaut


def load_config(path: str | Path | None = None) -> Config:
    """Charge la config depuis un fichier YAML puis surcharge avec les vars d'env."""
    data: dict = {}

    cfg_path = path or os.environ.get("RNA_CONFIG", "config.yaml")
    cfg_file = Path(cfg_path)
    if cfg_file.exists():
        with cfg_file.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}

    env_map = {
        "RNA_RSS_FEEDS":        ("rss_feeds",              lambda v: [u.strip() for u in v.split(",")]),
        "RNA_OPENAI_API_KEY":   ("openai_api_key",         str),
        "RNA_OPENAI_MODEL":     ("openai_model",           str),
        "RNA_ARTICLE_PROMPT":   ("article_prompt",         str),
        "RNA_TITLE_PROMPT":     ("title_prompt",           str),
        "RNA_SITE_OUTPUT_DIR":  ("site_output_dir",        str),
        "RNA_SITE_TITLE":       ("site_title",             str),
        "RNA_DB_PATH":          ("db_path",                str),
        "RNA_POLL_INTERVAL":    ("poll_interval_seconds",  int),
    }
    for env_key, (field_name, cast) in env_map.items():
        val = os.environ.get(env_key)
        if val is not None:
            data[field_name] = cast(val)

    cfg = Config(**{k: v for k, v in data.items() if k in Config.__dataclass_fields__})

    if not cfg.rss_feeds:
        raise ValueError("Au moins un flux RSS est requis (RNA_RSS_FEEDS ou config.yaml:rss_feeds).")
    if not cfg.openai_api_key:
        raise ValueError("RNA_OPENAI_API_KEY est requise.")

    return cfg
