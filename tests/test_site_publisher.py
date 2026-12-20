"""Tests du SitePublisher — génération HTML statique."""

from pathlib import Path
import pytest
from rss_news_agent.site_publisher import SitePublisher, _slugify
from rss_news_agent.writer import GeneratedArticle


ARTICLE = GeneratedArticle(
    title="Accord climatique à la COP31",
    body="<p>Contenu de l'article.</p><h2>Enjeux</h2><p>Suite.</p>",
    source_guid="guid-1",
    source_title="Le Monde",
    source_link="https://lemonde.fr/article",
)


def test_slugify_basic():
    slug = _slugify("Crise en mer de Chine méridionale")
    assert " " not in slug
    assert slug == slug.lower()


def test_slugify_unique():
    s1 = _slugify("Mon titre")
    s2 = _slugify("Mon titre différent")
    assert s1 != s2


def test_publish_creates_file(tmp_path):
    pub = SitePublisher(str(tmp_path / "site"), "Test Site")
    result = pub.publish(ARTICLE)

    assert result.success
    article_file = tmp_path / "site" / "articles" / f"{result.article_slug}.html"
    assert article_file.exists()
    content = article_file.read_text(encoding="utf-8")
    assert "Accord climatique" in content
    assert "Contenu de l'article" in content
    assert "Le Monde" in content


def test_rebuild_index_creates_index(tmp_path):
    pub = SitePublisher(str(tmp_path / "site"), "Revue")
    pub.rebuild_index([
        {"article_title": "Article A", "article_slug": "a-001", "article_url": "articles/a-001.html", "published_at": "2024-01-01T10:00:00"},
        {"article_title": "Article B", "article_slug": "b-002", "article_url": "articles/b-002.html", "published_at": "2024-01-02T10:00:00"},
    ])
    index = tmp_path / "site" / "index.html"
    assert index.exists()
    content = index.read_text(encoding="utf-8")
    assert "Article A" in content
    assert "Article B" in content
    assert "tile" in content
    assert content.count('class="sidebar-item"') == 2
    assert 'id="search"' in content


def test_rebuild_index_max_10_tiles(tmp_path):
    pub = SitePublisher(str(tmp_path / "site"), "Revue")
    articles = [
        {"article_title": f"Article {i}", "article_slug": f"a-{i:03d}",
         "article_url": f"articles/a-{i:03d}.html", "published_at": f"2024-01-{i:02d}T10:00:00"}
        for i in range(1, 16)
    ]
    pub.rebuild_index(articles)
    content = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    # Tuiles limitées à 10
    assert content.count('class="tile"') == 10
    # Sidebar liste tous les articles (href= est unique par item)
    assert content.count('class="sidebar-item"') == 15


def test_full_cycle(tmp_path):
    """Publish + rebuild_index — vérifie la cohérence end-to-end."""
    pub = SitePublisher(str(tmp_path / "site"), "Mon Site")
    result = pub.publish(ARTICLE)
    pub.rebuild_index([{
        "article_title": ARTICLE.title,
        "article_slug": result.article_slug,
        "article_url": result.article_url,
        "published_at": "2024-06-01T08:00:00",
    }])
    index = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert ARTICLE.title in index
    assert result.article_url in index
