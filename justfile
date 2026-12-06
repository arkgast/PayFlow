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
