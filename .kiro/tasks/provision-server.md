# Task: Provision the production server

## Goal
Install the agent on a fresh Ubuntu 22.04 server.

## Steps
1. SSH into the server as root.
2. Run the provision script:
   ```bash
   curl -sSL https://raw.githubusercontent.com/VOTRE_ORG/rss-news-agent/main/deploy/provision.sh | sudo bash
   ```
3. Edit `/opt/rss-news-agent/config.yaml` with real API keys and WordPress credentials.
4. Start the service:
   ```bash
   sudo systemctl start rss-news-agent
   sudo journalctl -fu rss-news-agent
   ```

## Acceptance criteria
- `systemctl is-active rss-news-agent` returns `active`
- First polling cycle logged without error
