"""Génération d'articles via l'API OpenAI."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from openai import OpenAI

from .poller import FeedItem

logger = logging.getLogger(__name__)


@dataclass
class GeneratedArticle:
    title: str
    body: str           # HTML ou Markdown selon la cible
    source_guid: str
    source_title: str
    source_link: str


def _build_context(item: FeedItem) -> str:
    return (
        f"Titre de l'actualité : {item.title}\n"
        f"Source : {item.link}\n"
        f"Date : {item.published}\n"
        f"Résumé disponible : {item.summary or '(aucun)'}"
    )


class ArticleWriter:
    def __init__(
        self,
        api_key: str,
        model: str,
        article_prompt: str,
        title_prompt: str,
    ) -> None:
        self._client = OpenAI(api_key=api_key)
        self._model = model
        self._article_prompt = article_prompt
        self._title_prompt = title_prompt

    def generate(self, item: FeedItem) -> GeneratedArticle:
        """Génère un article et un titre pour un item RSS."""
        context = _build_context(item)

        # --- Corps de l'article ---
        body_messages = [
            {
                "role": "system",
                "content": (
                    "Tu es un journaliste expert en analyse de l'actualité internationale. "
                    "Tu rédiges des articles en français, complets, structurés en paragraphes HTML "
                    "(<p>, <h2>, <h3>), sans balise <html>/<body>/<head>."
                ),
            },
            {
                "role": "user",
                "content": f"{self._article_prompt}\n\nActualité :\n{context}",
            },
        ]

        logger.info("Génération de l'article pour : %s", item.title)
        body_resp = self._client.chat.completions.create(
            model=self._model,
            messages=body_messages,
            temperature=0.6,
        )
        body = body_resp.choices[0].message.content.strip()

        # --- Titre ---
        title_messages = [
            {
                "role": "user",
                "content": (
                    f"{self._title_prompt}\n\nArticle :\n{body[:800]}"
                ),
            },
        ]
        title_resp = self._client.chat.completions.create(
            model=self._model,
            messages=title_messages,
            temperature=0.5,
        )
        title = title_resp.choices[0].message.content.strip().strip('"').strip("'")

        return GeneratedArticle(
            title=title,
            body=body,
            source_guid=item.guid,
            source_title=item.title,
            source_link=item.link,
        )
