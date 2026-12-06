import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import env_bool, env_list, env_str

VAR = "PAYFLOW_TEST_VAR"


@pytest.fixture(autouse=True)
def _clean_var(monkeypatch):
    monkeypatch.delenv(VAR, raising=False)


# --- env_str ----------------------------------------------------------------


def test_env_str_returns_stripped_value(monkeypatch):
    monkeypatch.setenv(VAR, "  s3cret  ")
    assert env_str(VAR) == "s3cret"


@pytest.mark.parametrize("value", [None, "", "   "])
def test_env_str_missing_or_blank_raises(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(VAR, value)
    with pytest.raises(ImproperlyConfigured, match=VAR):
        env_str(VAR)


# --- env_bool ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("true", True),
        ("True", True),
        (" TRUE ", True),
        ("false", False),
        ("False", False),
    ],
)
def test_env_bool_parses_true_and_false(monkeypatch, value, expected):
    monkeypatch.setenv(VAR, value)
    assert env_bool(VAR) is expected


@pytest.mark.parametrize("value", [None, "", "  ", "1", "0", "yes", "ture", "False!"])
def test_env_bool_missing_or_unknown_raises(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(VAR, value)
    with pytest.raises(ImproperlyConfigured, match=VAR):
        env_bool(VAR)


# --- env_list ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a,b", ["a", "b"]),
        ("a, b,,", ["a", "b"]),
        (" localhost , 127.0.0.1 ", ["localhost", "127.0.0.1"]),
        ("", []),
        (" , ", []),
    ],
)
def test_env_list_splits_strips_and_drops_empty(monkeypatch, value, expected):
    monkeypatch.setenv(VAR, value)
    assert env_list(VAR) == expected


def test_env_list_missing_raises(monkeypatch):
    with pytest.raises(ImproperlyConfigured, match=VAR):
        env_list(VAR)
