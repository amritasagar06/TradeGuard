"""API behaviour when there is no database. Needs no PostgreSQL."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import Settings

# Port 1 has nothing listening, so every connection attempt fails.
UNREACHABLE = Settings(host="127.0.0.1", port=1, password="not-a-real-password")


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(UNREACHABLE)) as test_client:
        yield test_client


def test_health_is_ok_without_a_database(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_reports_an_unreachable_database(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "reason": "database_unavailable",
    }


def test_password_is_hidden_when_settings_are_printed() -> None:
    assert "not-a-real-password" not in repr(UNREACHABLE)
    assert "not-a-real-password" not in str(UNREACHABLE.url())


def test_special_characters_in_a_password_survive() -> None:
    assert Settings(password="a@b/c:d").url().password == "a@b/c:d"
