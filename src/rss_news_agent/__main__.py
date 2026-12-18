"""Point d'entrée CLI — `python -m rss_news_agent` ou `rss-news-agent`."""

from __future__ import annotations

import argparse
import logging
import sys

from .config import load_config
from .agent import NewsAgent


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="RSS News Agent — publie des articles sur WordPress.")
    parser.add_argument(
        "--config", "-c",
        default=None,
        help="Chemin vers config.yaml (défaut : RNA_CONFIG env ou ./config.yaml)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Exécuter un seul cycle et quitter (utile pour cron system).",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    args = parser.parse_args()

    setup_logging(args.log_level)

    try:
        cfg = load_config(args.config)
    except ValueError as exc:
        logging.critical("Configuration invalide : %s", exc)
        sys.exit(1)

    agent = NewsAgent(cfg)

    if args.once:
        count = agent.run_once()
        logging.info("Terminé : %d article(s) publié(s).", count)
    else:
        agent.run_loop()


if __name__ == "__main__":
    main()
