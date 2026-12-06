import os

from django.core.exceptions import ImproperlyConfigured


def env_str(name: str) -> str:
    """Required string. Missing or blank raises ImproperlyConfigured."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    return value


def env_bool(name: str) -> bool:
    """Required boolean: "true" or "false", case-insensitive. Anything else raises."""
    allowed_values = {"true", "false"}
    value = os.environ.get(name, "").strip().lower()

    if value not in allowed_values:
        raise ImproperlyConfigured(f"{name} must be either true or false.")

    return value == "true"


def env_list(name: str) -> list[str]:
    """Required comma-separated list; whitespace stripped, empty items dropped.

    Missing, or no items left after dropping empties, raises ImproperlyConfigured.
    """
    raw = os.environ.get(name)
    if raw is None:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    items = [item.strip() for item in raw.split(",") if item.strip()]

    if not items:
        raise ImproperlyConfigured(f"Environment variable {name} cannot be empty.")

    return items
