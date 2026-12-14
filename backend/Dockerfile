# Multi-stage build: compile dependencies with uv, run as a non-root user.
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY . .
RUN uv sync --frozen --no-dev

FROM python:3.12-slim AS runtime

RUN groupadd --system argus && useradd --system --gid argus --create-home argus
WORKDIR /app

COPY --from=builder --chown=argus:argus /app /app
ENV PATH="/app/.venv/bin:$PATH"

USER argus
EXPOSE 8080

ENTRYPOINT ["argus"]
CMD ["api", "--port", "8080"]
