FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

# не буферизовать stdout (важно для логов uvicorn)
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# зависимости фиксируются в uv.lock; слой кэшируется, пока lock-файл не меняется
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# потом код приложения
COPY src ./src
RUN uv sync --frozen --no-dev

# не root
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# healthcheck — чтобы docker/orchestrator знал, жив ли контейнер
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

CMD ["/app/.venv/bin/le-codes-hackathon"]
