import logging

import pytest
from django.db import OperationalError

SECRET_DETAIL = 'connection to server at "10.9.8.7", port 5432 failed'


class _BrokenConnection:
    """Stands in for django.db.connection; every cursor() call fails like a dead DB."""

    def cursor(self):
        raise OperationalError(SECRET_DETAIL)


@pytest.fixture
def db_down(monkeypatch):
    monkeypatch.setattr("apps.core.views.connection", _BrokenConnection())


# --- /livez -----------------------------------------------------------------
# No django_db mark: pytest-django raises if the view touches the database,
# so these tests also prove liveness has no DB dependency.


def test_livez_ok(client):
    response = client.get("/livez")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_livez_ok_even_when_db_down(client, db_down):
    assert client.get("/livez").status_code == 200


# --- /readyz ----------------------------------------------------------------


@pytest.mark.django_db
def test_readyz_ok(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


def test_readyz_db_down_returns_503_without_leaking_details(client, db_down, caplog):
    with caplog.at_level(logging.WARNING, logger="apps.core.views"):
        response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "fail"}}
    assert "10.9.8.7" not in response.content.decode()
    assert "OperationalError" in caplog.text


# --- shared HTTP contract ---------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/livez", "/readyz"])
def test_probes_are_not_cached(client, path):
    assert "no-store" in client.get(path)["Cache-Control"]


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/livez", "/readyz"])
def test_probes_allow_head(client, path):
    response = client.head(path)
    assert response.status_code == 200
    assert response.content == b""


@pytest.mark.parametrize("path", ["/livez", "/readyz"])
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_probes_reject_unsafe_methods(client, path, method):
    assert getattr(client, method)(path).status_code == 405
