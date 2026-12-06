import os

from django.core.exceptions import ImproperlyConfigured


def env_str(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Environment varialble {name} is required.")
    return value


def env_bool(name: str) -> bool:
    allowed_values = {"true", "false"}
    value = os.environ.get(name, "").strip().lower()

    if value == "" or value not in allowed_values:
        raise ImproperlyConfigured(f"{name} must be either true or false.")

    return value == "true"


def env_list(name: str) -> list[str]:
    """Comma-separated list; whitespace stripped, empty items dropped."""
    raw = os.environ.get(name)
    if raw is None:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    return [item.strip() for item in raw.split(",") if item.strip()]
