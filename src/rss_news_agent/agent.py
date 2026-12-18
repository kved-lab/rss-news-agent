"""Orchestrateur principal — assemble poller, writer et publisher."""

from __future__ import annotations

import logging
import time

from .config import Config
from .poller import fetch_new_items
from .publisher import WordPressPublisher
from .state import StateStore
from .writer import ArticleWriter

logger = logging.getLogger(__name__)


class NewsAgent:
    def __init__(self, config: Config) -> None:
        self._cfg = config
        self._store = StateStore(config.db_path)
        self._writer = ArticleWriter(
            api_key=config.openai_api_key,
            model=config.openai_model,
            article_prompt=config.article_prompt,
            title_prompt=config.title_prompt,
        )
        self._publisher = WordPressPublisher(
            wp_url=config.wp_url,
            wp_user=config.wp_user,
            wp_app_password=config.wp_app_password,
            category_name=config.wp_category,
            status=config.wp_status,
        )

    def run_once(self) -> int:
        """Un cycle de polling. Retourne le nombre d'articles publiés."""
        new_items = fetch_new_items(self._cfg.rss_feeds, self._store.is_processed)
        published = 0

        for item in new_items:
            # Marquer comme traité AVANT la génération pour éviter les doublons
            # même en cas d'erreur partielle
            self._store.mark_processed(item.guid, item.feed_url, item.title)

            try:
                article = self._writer.generate(item)
            except Exception as exc:
                logger.error("Erreur de génération pour '%s' : %s", item.title, exc)
                continue

            result = self._publisher.publish(article)
            if result.success:
                self._store.save_publication(
                    item.guid,
                    result.post_id,
                    result.post_url,
                    article.title,
                )
                published += 1
            else:
                logger.error("Échec de publication pour '%s' : %s", article.title, result.error)

        return published

    def run_loop(self) -> None:
        """Boucle de polling infinie (utilisée en mode daemon systemd)."""
        logger.info(
            "Agent démarré — intervalle %ds — %d flux RSS",
            self._cfg.poll_interval_seconds,
            len(self._cfg.rss_feeds),
        )
        while True:
            try:
                count = self.run_once()
                logger.info("Cycle terminé : %d article(s) publié(s).", count)
            except Exception as exc:
                logger.exception("Erreur inattendue dans le cycle : %s", exc)
            time.sleep(self._cfg.poll_interval_seconds)
