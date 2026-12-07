# PayFlow

A simulated payment platform and a hands-on study of how money-moving systems are built in
industry. The core is a **double-entry ledger**: every movement of money is an immutable,
balanced journal entry, so balances are derived from the ledger and every cent can be traced and
reconciled.

Around that core, PayFlow works through the problems real payment systems face: idempotent APIs,
an enforced payment state machine, asynchronous processing with at-least-once delivery, concurrency
control in PostgreSQL, and recovery when an external provider fails. Stack: Django + DRF and
PostgreSQL, with Celery and RabbitMQ added later.

Design docs: [`docs/data-model.md`](docs/data-model.md) and the ADRs in [`docs/adr/`](docs/adr/).

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (installs Python 3.14.10 from `.python-version`)
- Docker with Compose v2 (Engine 25+ for `start_interval` in healthchecks)
- [just](https://github.com/casey/just) (task runner; `just` lists every recipe)

## First-time setup

```sh
cp .env.example .env
# Replace every "change-me" value. Generate DJANGO_SECRET_KEY with:
uv run python -c "import secrets; print(secrets.token_urlsafe(50))"
uv sync                                  # creates .venv with the locked dependencies
uv run pre-commit install                # black + ruff on every commit
```

All credentials come from `.env`, which is git-ignored. `just` loads it automatically
(`set dotenv-load`), and Compose reads it for `${...}` values. A missing required variable stops
the app at startup with `ImproperlyConfigured` (Django) or a `set X in .env` error (Compose).

The database role and password are applied **only when the database volume is first created**.
Changing `DB_USER`/`DB_PASSWORD` later requires `just infra-reset` (see below).

## Two ways to run

| | dev | prod-sim |
|---|---|---|
| Django | on the host (`runserver`) | in the `api` container (gunicorn) |
| Postgres | container, published on `127.0.0.1:5432` | same container, reached as `db` |
| `DJANGO_DEBUG` | from `.env` (`true` for dev) | forced to `false` |
| Code changes | live reload | need a rebuild (`just prod-up`) |
| Use it for | daily work, tests, migrations | checking the built image as it would run |

### dev

```sh
just infra-up                # Postgres + pgAdmin, waits until healthy
just migrate
just manage createsuperuser  # once
just run                     # http://127.0.0.1:8000
```

### prod-sim

Stop `just run` first: both use port 8000.

```sh
just prod-up                 # builds the image, runs migrations in the entrypoint, waits for /readyz
just logs api
```

Static files are not served in prod-sim, so the admin is unstyled. That is expected.

## URLs

| URL | What |
|---|---|
| http://127.0.0.1:8000/admin/ | Django admin (superuser from `createsuperuser`) |
| http://127.0.0.1:8000/livez | Liveness: the process answers. Never touches the DB |
| http://127.0.0.1:8000/readyz | Readiness: 200 if the DB answers, 503 otherwise |
| http://127.0.0.1:5050 | pgAdmin (login `PGADMIN_EMAIL` / `PGADMIN_PASSWORD` from `.env`) |

All ports are bound to `127.0.0.1` only.

## Everyday commands

```sh
just test                    # pytest against Postgres (needs `just infra-up`)
just test -k readyz          # extra args go to pytest
just check                   # lint + typecheck + migrations check + tests; run before committing
just fmt                     # black + ruff autofix
just makemigrations users    # then: just migrate
just psql                    # psql as the app role
just shell                   # Django shell
```

Tests create a separate `test_payflow` database. The app role has `CREATEDB` for that, which is a
local-only compromise.

## Stopping and resetting

| Command | Effect |
|---|---|
| `just down` | Stops and removes all containers. **Data is kept.** |
| `just infra-reset` | Removes containers **and volumes**: the database and pgAdmin settings are deleted. Init scripts run again on the next `just infra-up` (new role, empty DB; re-run `just migrate` and `createsuperuser`). |
| `docker compose --profile prod up -d --build api` | Rebuild and restart only the api after code changes. |

## Troubleshooting

- **`readyz` returns 503**: is the DB up? `docker compose ps`. Then check the reason in
  `just logs api` (prod-sim) or the runserver output (dev).
- **`api` never becomes healthy**: `docker inspect --format '{{json .State.Health}}' payflow-api`
  shows each probe's output. A 400 means `127.0.0.1` is missing from `DJANGO_ALLOWED_HOSTS`.
- **Port 5432 or 8000 already in use**: another local Postgres or a running `just run`.
- **Password authentication failed after editing `.env`**: the role was created with the old
  password. Run `just infra-reset`, then `just infra-up`.
