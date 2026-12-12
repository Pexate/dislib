FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY services/api/src services/api/src
COPY services/ml-pipeline/pyproject.toml services/ml-pipeline/pyproject.toml
COPY services/ml-pipeline/src services/ml-pipeline/src
COPY services/scrapers/pyproject.toml services/scrapers/pyproject.toml
COPY services/scrapers/src services/scrapers/src

RUN uv sync --frozen --no-dev --package api

ENV PATH="/app/.venv/bin:$PATH"
ENV AUDIO_DIR="/app/data/audio"

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "services/api/src"]
