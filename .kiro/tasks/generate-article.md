# Task: Generate and publish one article manually

## Goal
Run one polling cycle manually to test end-to-end without waiting for the daemon.

## Steps
1. Ensure `config.yaml` is configured with real credentials.
2. Run: `rss-news-agent --once --log-level DEBUG`
3. Verify: a new post appears in WordPress admin.
4. Verify: `data/state.db` contains the item GUID.

## Acceptance criteria
- Exit code 0
- WordPress post visible in admin dashboard
- Log line: `Cycle terminé : 1 article(s) publié(s).`
