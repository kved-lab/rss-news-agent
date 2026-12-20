FROM python:3.11.2-slim AS base

# Dépendances OS minimales
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copie et installation des dépendances Python
COPY pyproject.toml README.md ./
COPY src/ ./src/

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

# Données persistantes dans un volume
VOLUME ["/app/data"]

ENV RNA_DB_PATH=/app/data/state.db
ENV RNA_CONFIG=/app/config.yaml

ENTRYPOINT ["rss-news-agent"]
CMD []
