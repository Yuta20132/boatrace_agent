FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Install dependencies first for better layer caching
COPY pyproject.toml uv.lock* README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-install-project

# Copy application source
COPY src ./src
COPY configs ./configs
COPY prompts ./prompts
COPY migrations ./migrations
COPY alembic.ini ./
COPY tests ./tests

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync

ENTRYPOINT ["boatrace-agent"]
