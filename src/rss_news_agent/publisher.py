"""Publication des articles sur WordPress via l'API REST v2."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import requests
from requests.auth import HTTPBasicAuth

from .writer import GeneratedArticle

logger = logging.getLogger(__name__)


@dataclass
class PublishResult:
    success: bool
    post_id: Optional[int] = None
    post_url: Optional[str] = None
    error: Optional[str] = None


class WordPressPublisher:
    def __init__(
        self,
        wp_url: str,
        wp_user: str,
        wp_app_password: str,
        category_name: str = "Actualités",
        status: str = "publish",
    ) -> None:
        self._base = wp_url.rstrip("/")
        self._auth = HTTPBasicAuth(wp_user, wp_app_password)
        self._category_name = category_name
        self._status = status
        self._category_id: Optional[int] = None

    def _get_or_create_category(self) -> int:
        if self._category_id is not None:
            return self._category_id

        url = f"{self._base}/wp-json/wp/v2/categories"
        resp = requests.get(url, params={"search": self._category_name}, auth=self._auth, timeout=15)
        resp.raise_for_status()
        items = resp.json()
        for item in items:
            if item["name"].lower() == self._category_name.lower():
                self._category_id = item["id"]
                return self._category_id

        # Création si absente
        create_resp = requests.post(
            url,
            json={"name": self._category_name},
            auth=self._auth,
            timeout=15,
        )
        create_resp.raise_for_status()
        self._category_id = create_resp.json()["id"]
        return self._category_id

    def publish(self, article: GeneratedArticle) -> PublishResult:
        source_html = (
            f'<p><small>Source : <a href="{article.source_link}" rel="nofollow">'
            f"{article.source_title}</a></small></p>"
        )
        full_body = article.body + "\n" + source_html

        try:
            cat_id = self._get_or_create_category()
        except Exception as exc:
            logger.warning("Impossible de récupérer la catégorie : %s", exc)
            cat_id = None

        payload: dict = {
            "title": article.title,
            "content": full_body,
            "status": self._status,
        }
        if cat_id:
            payload["categories"] = [cat_id]

        url = f"{self._base}/wp-json/wp/v2/posts"
        try:
            resp = requests.post(url, json=payload, auth=self._auth, timeout=30)
            resp.raise_for_status()
        except requests.HTTPError as exc:
            logger.error("Erreur HTTP WordPress : %s — %s", exc, resp.text)
            return PublishResult(success=False, error=str(exc))
        except Exception as exc:
            logger.error("Erreur de publication WordPress : %s", exc)
            return PublishResult(success=False, error=str(exc))

        data = resp.json()
        logger.info("Article publié : id=%s url=%s", data.get("id"), data.get("link"))
        return PublishResult(
            success=True,
            post_id=data.get("id"),
            post_url=data.get("link"),
        )
