# syntax=docker/dockerfile:1
# PayFlow API image (prod-sim). Day-to-day development runs Django on the host instead.

FROM ghcr.io/astral-sh/uv:0.13.13 AS uv

FROM python:3.14.10-slim-trixie

# The uv binary only; the image never downloads its own Python.
COPY --from=uv /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

# Fixed, non-root UID/GID so file ownership is predictable across rebuilds.
RUN groupadd --system --gid 10001 payflow \
    && useradd --system --uid 10001 --gid payflow --no-create-home --shell /usr/sbin/nologin payflow

WORKDIR /app

# Dependencies first: this layer is reused until pyproject.toml or uv.lock changes.
# --locked fails the build if the lock is out of date with pyproject.toml.
# The project itself has no build-system, so uv never installs it as a package.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project

# Application code (filtered by .dockerignore: no .env, no .venv, no docs).
COPY . .

USER payflow

EXPOSE 8000

# Exec form throughout: gunicorn ends up as PID 1 (the entrypoint execs it) and receives SIGTERM.
ENTRYPOINT ["/app/docker/api/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
