# PayFlow task runner. Run `just` to list recipes.
set dotenv-load

# List available recipes
default:
    @just --list

# Run the test suite; extra args go to pytest (e.g. `just test -k blank_email`)
test *args:
    uv run pytest {{ args }}

# Format code with black and ruff's autofixes
fmt:
    uv run black .
    uv run ruff check --fix .

# Lint and format check without modifying files
lint:
    uv run ruff check .
    uv run black --check .

# Static type check
typecheck:
    uv run pyright

# Fail if models changed without a migration
migrations-check:
    uv run python manage.py makemigrations --check --dry-run

# Everything that must be green before a commit
check: lint typecheck migrations-check test

# Run any manage.py command (e.g. `just manage sqlmigrate users 0001`)
manage *args:
    uv run python manage.py {{ args }}

# Create migrations, optionally for one app (e.g. `just makemigrations users`)
makemigrations *args:
    uv run python manage.py makemigrations {{ args }}

# Apply migrations
migrate:
    uv run python manage.py migrate

# Start the development server
run:
    uv run python manage.py runserver

# Django shell
shell:
    uv run python manage.py shell

# --- Docker Compose -------------------------------------------------------------------------

# Dev: start infrastructure (Postgres) and pgAdmin, wait until healthy
infra-up:
    docker compose --profile tools up -d --wait db pgadmin

# Stop all containers, keep data
down:
    docker compose --profile "*" down

# Destroy containers AND the database and pgAdmin volumes (re-runs init scripts on next start)
infra-reset:
    docker compose --profile "*" down -v

# Prod-sim: build the image and run everything in containers
prod-up:
    docker compose --profile prod up -d --build --wait

# Follow logs (e.g. `just logs api`)
logs *services:
    docker compose --profile "*" logs -f {{ services }}

# psql into the app database as the app role
psql:
    docker compose exec db sh -c 'PGPASSWORD="$APP_DB_PASSWORD" psql -h 127.0.0.1 -U "$APP_DB_USER" -d "$APP_DB_NAME"'

# DB viewer: pgAdmin on http://127.0.0.1:5050 (login: PGADMIN_EMAIL / PGADMIN_PASSWORD from .env)
pgadmin:
    docker compose --profile tools up -d --wait pgadmin
