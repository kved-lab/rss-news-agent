"""Publication locale — génère un site HTML statique dans site_output_dir."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .writer import GeneratedArticle

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CSS embarqué (aucune dépendance externe)
# ---------------------------------------------------------------------------
_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --bg: #f4f6f9; --surface: #ffffff; --accent: #1a73e8;
  --text: #202124; --muted: #5f6368; --border: #dadce0;
  --radius: 10px; --shadow: 0 1px 4px rgba(0,0,0,.12);
}
body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text); display: flex; min-height: 100vh; }

/* Sidebar */
#sidebar {
  width: 280px; min-width: 220px; background: var(--surface);
  border-right: 1px solid var(--border); display: flex; flex-direction: column;
  position: sticky; top: 0; height: 100vh; overflow: hidden;
}
#sidebar-header { padding: 16px; border-bottom: 1px solid var(--border); }
#sidebar-header h2 { font-size: 14px; color: var(--muted); margin-bottom: 8px; }
#search { width: 100%; padding: 8px 10px; border: 1px solid var(--border);
  border-radius: 6px; font-size: 13px; outline: none; }
#search:focus { border-color: var(--accent); }
#article-list { flex: 1; overflow-y: auto; padding: 8px 0; }
.sidebar-item { display: block; padding: 10px 16px; font-size: 13px;
  color: var(--text); text-decoration: none; border-left: 3px solid transparent;
  transition: background .15s; }
.sidebar-item:hover, .sidebar-item.active { background: #e8f0fe; border-left-color: var(--accent); }
.sidebar-item .date { font-size: 11px; color: var(--muted); margin-top: 2px; }

/* Main */
#main { flex: 1; padding: 32px 24px; overflow-y: auto; }
#main h1 { font-size: 22px; margin-bottom: 24px; }

/* Tiles grid */
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }
.tile {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 18px; box-shadow: var(--shadow);
  display: flex; flex-direction: column; gap: 8px; transition: box-shadow .2s;
}
.tile:hover { box-shadow: 0 4px 12px rgba(0,0,0,.15); }
.tile h3 { font-size: 15px; line-height: 1.4; }
.tile .meta { font-size: 11px; color: var(--muted); }
.tile a { color: var(--accent); font-size: 13px; text-decoration: none; margin-top: auto; }
.tile a:hover { text-decoration: underline; }

/* Article page */
.article-body { max-width: 760px; }
.article-body h1 { font-size: 24px; margin-bottom: 8px; }
.article-body .meta { color: var(--muted); font-size: 13px; margin-bottom: 24px; }
.article-body p { margin-bottom: 14px; line-height: 1.7; font-size: 15px; }
.article-body h2 { margin: 24px 0 10px; font-size: 18px; }
.article-body h3 { margin: 18px 0 8px; font-size: 15px; color: var(--muted); }
.back { display: inline-block; margin-bottom: 20px; color: var(--accent); font-size: 13px; text-decoration: none; }
.back:hover { text-decoration: underline; }

@media (max-width: 640px) {
  body { flex-direction: column; }
  #sidebar { width: 100%; height: auto; position: static; }
  #article-list { max-height: 200px; }
}
"""

# ---------------------------------------------------------------------------
# JS embarqué — recherche dans la sidebar
# ---------------------------------------------------------------------------
_JS = """
(function() {
  const input = document.getElementById('search');
  if (!input) return;
  input.addEventListener('input', function() {
    const q = this.value.toLowerCase().trim();
    document.querySelectorAll('.sidebar-item').forEach(function(el) {
      el.style.display = !q || el.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
})();
"""


@dataclass
class PublishResult:
    success: bool
    article_slug: Optional[str] = None
    article_url: Optional[str] = None
    error: Optional[str] = None


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[àáâãäå]", "a", text)
    text = re.sub(r"[èéêë]", "e", text)
    text = re.sub(r"[ìíîï]", "i", text)
    text = re.sub(r"[òóôõö]", "o", text)
    text = re.sub(r"[ùúûü]", "u", text)
    text = re.sub(r"[ç]", "c", text)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    # Garantir l'unicité avec un court hash
    h = hashlib.md5(text.encode()).hexdigest()[:6]
    return f"{text[:60]}-{h}"


def _fmt_date(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso)
        return dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return iso


def _page_shell(title: str, site_title: str, body_html: str, sidebar_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} — {site_title}</title>
  <style>{_CSS}</style>
</head>
<body>
  <nav id="sidebar">
    <div id="sidebar-header">
      <h2>Articles</h2>
      <input id="search" type="search" placeholder="Rechercher…" aria-label="Rechercher un article">
    </div>
    <div id="article-list">
{sidebar_html}
    </div>
  </nav>
  <main id="main">
{body_html}
  </main>
  <script>{_JS}</script>
</body>
</html>"""


class SitePublisher:
    def __init__(self, output_dir: str, site_title: str = "Revue de presse") -> None:
        self._out = Path(output_dir)
        self._out.mkdir(parents=True, exist_ok=True)
        (self._out / "articles").mkdir(exist_ok=True)
        self._site_title = site_title

    # ------------------------------------------------------------------
    # Publication d'un article individuel
    # ------------------------------------------------------------------
    def publish(self, article: GeneratedArticle) -> PublishResult:
        slug = _slugify(article.title)
        now = datetime.now(tz=timezone.utc).isoformat()
        article_path = self._out / "articles" / f"{slug}.html"
        article_url = f"articles/{slug}.html"

        body = f"""    <a class="back" href="../index.html">← Retour</a>
    <div class="article-body">
      <h1>{article.title}</h1>
      <p class="meta">Publié le {_fmt_date(now)} — Source : <a href="{article.source_link}" rel="nofollow">{article.source_title}</a></p>
      {article.body}
    </div>"""

        # La sidebar sera regénérée via rebuild_index — ici on met un placeholder
        html = _page_shell(article.title, self._site_title, body, "")
        article_path.write_text(html, encoding="utf-8")
        logger.info("Article écrit : %s", article_path)

        return PublishResult(success=True, article_slug=slug, article_url=article_url)

    # ------------------------------------------------------------------
    # Reconstruction de l'index (appelée après chaque cycle)
    # ------------------------------------------------------------------
    def rebuild_index(self, all_articles: list[dict]) -> None:
        """
        Recrée index.html à partir de la liste complète des articles.
        all_articles : liste de dicts {article_title, article_slug, article_url, published_at}
        """
        # Sidebar : tous les articles
        sidebar_items = "\n".join(
            f'      <a class="sidebar-item" href="{a["article_url"]}">'
            f'{a["article_title"]}<span class="date">{_fmt_date(a["published_at"])}</span></a>'
            for a in all_articles
        )

        # Tuiles : 10 derniers
        recent = all_articles[:10]
        tiles_html = "\n".join(
            f"""      <div class="tile">
        <h3>{a["article_title"]}</h3>
        <span class="meta">{_fmt_date(a["published_at"])}</span>
        <a href="{a["article_url"]}">Lire l'article →</a>
      </div>"""
            for a in recent
        )

        body = f"""    <h1>{self._site_title}</h1>
    <div class="tiles">
{tiles_html}
    </div>"""

        html = _page_shell(self._site_title, self._site_title, body, sidebar_items)
        (self._out / "index.html").write_text(html, encoding="utf-8")
        logger.info("Index reconstruit (%d articles).", len(all_articles))

        # Mettre à jour la sidebar dans chaque page article
        self._patch_sidebars(sidebar_items)

    def _patch_sidebars(self, sidebar_html: str) -> None:
        """Réinjecte la sidebar à jour dans chaque page article existante."""
        for f in (self._out / "articles").glob("*.html"):
            content = f.read_text(encoding="utf-8")
            # Remplacement entre les balises div#article-list
            new_content = re.sub(
                r'(<div id="article-list">).*?(</div>)',
                lambda m: m.group(1) + "\n" + sidebar_html + "\n    " + m.group(2),
                content,
                flags=re.DOTALL,
            )
            f.write_text(new_content, encoding="utf-8")
