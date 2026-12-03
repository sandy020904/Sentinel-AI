from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from sentinel_backend.app.core.config import Settings
from sentinel_backend.app.main import create_app


@pytest.fixture(autouse=True)
def default_service_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTINEL_APPLICATION_NAME", raising=False)
    monkeypatch.delenv("SENTINEL_VERSION", raising=False)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", _env_file=None)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_root(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"application": "Sentinel AI", "version": "0.1.0", "status": "running"}


def test_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "application": "Sentinel AI",
        "version": "0.1.0",
        "status": "running",
        "database": "connected",
    }


def test_database_connectivity(client: TestClient, tmp_path: Path) -> None:
    with client.app.state.session_factory() as session:
        assert session.execute(text("SELECT 1")).scalar_one() == 1
    assert (tmp_path / "test.db").is_file()


def test_database_failure_and_recovery(tmp_path: Path) -> None:
    missing_directory = tmp_path / "missing"
    database_file = missing_directory / "test.db"
    settings = Settings(database_url=f"sqlite:///{database_file.as_posix()}", _env_file=None)
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 503
        assert response.json() == {
            "application": "Sentinel AI",
            "version": "0.1.0",
            "status": "degraded",
            "database": "unavailable",
        }
        missing_directory.mkdir()
        assert client.get("/api/v1/health").status_code == 200


def test_documentation(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert "/api/v1/health" in client.get("/openapi.json").json()["paths"]
