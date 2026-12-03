import secrets
import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from sentinel_backend.app import create_admin
from sentinel_backend.app.core.config import Settings
from sentinel_backend.app.core.security import issue_token
from sentinel_backend.app.database.base import utc_now
from sentinel_backend.app.main import create_app
from sentinel_backend.app.models.registration import Administrator, ApplicationKey
from sentinel_backend.app.services import application_keys
from sentinel_backend.app.services.administrators import create_administrator

APPLICATIONS = "/api/v1/applications"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
VERIFY = "/api/v1/connector/verify"


def migration_config(path: Path) -> Config:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = f"sqlite:///{path.as_posix()}"
    return config


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    config = migration_config(tmp_path / "test.db")
    command.upgrade(config, "head")
    settings = Settings(
        database_url=config.attributes["database_url"],
        jwt_secret=secrets.token_urlsafe(48),
        access_token_minutes=30,
        _env_file=None,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def credentials(client: TestClient) -> dict[str, str]:
    login = {"username": "test-admin", "password": secrets.token_urlsafe(24)}
    with client.app.state.session_factory() as session:
        create_administrator(session, **login)
    return login


@pytest.fixture
def admin(client: TestClient, credentials: dict[str, str]) -> dict[str, str]:
    response = client.post(LOGIN, json=credentials)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register(client: TestClient, admin: dict[str, str], name: str = "Local app") -> dict[str, Any]:
    response = client.post(APPLICATIONS, headers=admin, json={"name": name, "url": "http://localhost:9000"})
    assert response.status_code == 201
    return response.json()


def issue_key(client: TestClient, admin: dict[str, str], application_id: str) -> dict[str, Any]:
    response = client.post(f"{APPLICATIONS}/{application_id}/keys", headers=admin, json={})
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()


def verify_key(client: TestClient, key: str) -> Response:
    return client.get(VERIFY, headers={"X-API-Key": key})


def test_migration_preserves_existing_data(tmp_path: Path) -> None:
    path = tmp_path / "existing.db"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("CREATE TABLE existing_data (name TEXT)")
        connection.execute("INSERT INTO existing_data VALUES ('preserved')")
    config = migration_config(path)
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    with closing(sqlite3.connect(path)) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"administrators", "applications", "application_keys", "alembic_version"} <= tables
        assert connection.execute("SELECT name FROM existing_data").fetchone() == ("preserved",)


def test_fresh_migration_matches_models(tmp_path: Path) -> None:
    config = migration_config(tmp_path / "fresh.db")
    command.upgrade(config, "head")
    command.check(config)


def test_create_administrator_and_reject_duplicate(client: TestClient, credentials: dict[str, str]) -> None:
    with client.app.state.session_factory() as session:
        administrator = session.scalar(select(Administrator))
        assert administrator.password_hash.startswith("$argon2id$")
        assert credentials["password"] not in administrator.password_hash
        assert administrator.active and administrator.created_at.utcoffset() == timedelta(0)
        with pytest.raises(IntegrityError):
            create_administrator(session, **credentials)


def test_cli_creates_admin_from_hidden_prompts(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("SENTINEL_DATABASE_URL", client.app.state.settings.database_url)
    monkeypatch.setattr("sys.argv", ["create_admin", "cli-admin"])
    monkeypatch.setattr(create_admin, "getpass", lambda _prompt: password)
    create_admin.main()
    assert password not in capsys.readouterr().out
    assert client.post(LOGIN, json={"username": "cli-admin", "password": password}).status_code == 200
    with pytest.raises(SystemExit, match="2"):
        create_admin.main()
    assert "Username already exists" in capsys.readouterr().err


def test_login_and_identity(client: TestClient, admin: dict[str, str], credentials: dict[str, str]) -> None:
    response = client.get(ME, headers=admin)
    assert response.status_code == 200
    assert response.json()["username"] == credentials["username"]
    assert set(response.json()) == {"id", "username", "active", "created_at", "updated_at"}
    assert "password" not in response.text


def test_invalid_login_and_sanitized_validation(client: TestClient, credentials: dict[str, str]) -> None:
    for invalid in (
        {**credentials, "password": secrets.token_urlsafe(24)},
        {**credentials, "username": "unknown"},
    ):
        response = client.post(LOGIN, json=invalid)
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid administrator credentials"}
    oversized = secrets.token_urlsafe(1024)
    response = client.post(LOGIN, json={**credentials, "password": oversized})
    assert response.status_code == 422
    assert oversized not in response.text


def test_reject_invalid_expired_and_inactive_admin(
    client: TestClient, admin: dict[str, str], credentials: dict[str, str],
) -> None:
    with client.app.state.session_factory() as session:
        administrator = session.scalar(select(Administrator))
        secret = client.app.state.settings.jwt_secret.get_secret_value()
        expired = issue_token(administrator.id, secret, -60)
        wrong_signature = issue_token(administrator.id, secrets.token_urlsafe(48), 60)
        for token in ("invalid", expired, wrong_signature):
            assert client.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401
        administrator.active = False
        session.commit()
    assert client.get(ME, headers=admin).status_code == 401
    assert client.post(LOGIN, json=credentials).status_code == 401


@pytest.mark.parametrize(("method", "route"), [
    ("POST", ""), ("GET", ""), ("GET", "/{app}"), ("PATCH", "/{app}"),
    ("POST", "/{app}/activate"), ("POST", "/{app}/deactivate"),
    ("POST", "/{app}/keys"), ("GET", "/{app}/keys"),
    ("POST", "/{app}/keys/{key}/rotate"), ("POST", "/{app}/keys/{key}/revoke"),
])
def test_management_requires_admin(client: TestClient, method: str, route: str) -> None:
    url = APPLICATIONS + route.format(app=uuid4(), key=uuid4())
    assert client.request(method, url, json={}).status_code == 401


def test_application_management(client: TestClient, admin: dict[str, str]) -> None:
    application = register(client, admin)
    private_url = "http://192.168.1.20:8080/"
    other = client.post(APPLICATIONS, headers=admin, json={"name": "Private", "url": private_url})
    assert other.status_code == 201
    assert other.json()["url"] == private_url
    assert application["id"] != other.json()["id"]
    assert application["active"] and application["last_connected_at"] is None
    result = client.get(APPLICATIONS, headers=admin, params={"offset": 1, "limit": 1})
    assert result.json() == [other.json()]
    path = f"{APPLICATIONS}/{application['id']}"
    assert client.get(path, headers=admin).json() == application
    patched = client.patch(path, headers=admin, json={
        "name": " Renamed ", "url": "https://example.test/", "description": "Changed",
    })
    assert patched.json()["name"] == "Renamed"
    assert patched.json()["url"] == "https://example.test/"
    assert patched.json()["description"] == "Changed"
    assert client.patch(path, headers=admin, json={"description": None}).json()["description"] is None
    assert client.post(f"{path}/deactivate", headers=admin).json()["active"] is False
    assert client.post(f"{path}/activate", headers=admin).json()["active"] is True
    assert client.get(f"{APPLICATIONS}/{uuid4()}", headers=admin).status_code == 404
    assert client.get(f"{APPLICATIONS}/bad-id", headers=admin).status_code == 422
    for name, url in ((" ", private_url), ("App", "file:///example"), ("App", "https://user:secret@example.test")):
        response = client.post(APPLICATIONS, headers=admin, json={"name": name, "url": url})
        assert response.status_code == 422
        assert "user:secret" not in response.text


def test_key_storage_connector_verification_and_isolation(client: TestClient, admin: dict[str, str]) -> None:
    first, second = register(client, admin), register(client, admin, "Second")
    issued = issue_key(client, admin, first["id"])
    second_key = issue_key(client, admin, second["id"])
    plaintext = issued["api_key"]
    assert plaintext.startswith(issued["prefix"] + ".")
    with client.app.state.session_factory() as session:
        stored = session.scalar(select(ApplicationKey).where(ApplicationKey.prefix == issued["prefix"]))
        digest = stored.digest
        assert len(digest) == 64 and plaintext not in str(vars(stored))
    result = client.get(
        VERIFY, headers={"X-API-Key": plaintext, "X-Application-ID": second["id"]},
        params={"application_id": second["id"]},
    )
    assert result.json() == {"application_id": first["id"], "application_name": first["name"], "status": "verified"}
    assert verify_key(client, second_key["api_key"]).json()["application_id"] == second["id"]
    assert client.get(APPLICATIONS, headers={"X-API-Key": plaintext}).status_code == 401
    path = f"{APPLICATIONS}/{first['id']}"
    assert client.get(path, headers=admin).json()["last_connected_at"] is not None
    listed = client.get(f"{path}/keys", headers=admin)
    assert listed.json()[0]["last_used_at"] is not None
    assert plaintext not in listed.text and digest not in listed.text
    assert "digest" not in issued and "api_key" not in listed.json()[0]
    for action in ("rotate", "revoke"):
        wrong_path = f"{APPLICATIONS}/{second['id']}/keys/{issued['id']}/{action}"
        assert client.post(wrong_path, headers=admin).status_code == 404
    assert verify_key(client, plaintext).status_code == 200


def test_reject_missing_invalid_expired_and_inactive_keys(client: TestClient, admin: dict[str, str]) -> None:
    application = register(client, admin)
    issued = issue_key(client, admin, application["id"])
    plaintext = issued["api_key"]
    assert client.get(VERIFY).status_code == 401
    assert verify_key(client, "invalid").status_code == 401
    assert verify_key(client, f"{issued['prefix']}.{secrets.token_urlsafe(32)}").status_code == 401
    path = f"{APPLICATIONS}/{application['id']}"
    client.post(f"{path}/deactivate", headers=admin)
    assert verify_key(client, plaintext).status_code == 401
    client.post(f"{path}/activate", headers=admin)
    assert verify_key(client, plaintext).status_code == 200
    with client.app.state.session_factory() as session:
        stored = session.scalar(select(ApplicationKey))
        stored.expires_at = utc_now() - timedelta(seconds=1)
        session.commit()
    assert verify_key(client, plaintext).status_code == 401
    assert client.post(f"{path}/keys/{issued['id']}/rotate", headers=admin).status_code == 409


def test_rotation_and_revocation(client: TestClient, admin: dict[str, str]) -> None:
    application = register(client, admin)
    issued = issue_key(client, admin, application["id"])
    path = f"{APPLICATIONS}/{application['id']}/keys"
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(client.post, f"{path}/{issued['id']}/rotate", headers=admin) for _ in range(2)]
        responses = [future.result() for future in futures]
    assert sorted(response.status_code for response in responses) == [201, 409]
    rotated = next(response for response in responses if response.status_code == 201).json()
    assert rotated["id"] != issued["id"]
    assert verify_key(client, issued["api_key"]).status_code == 401
    assert verify_key(client, rotated["api_key"]).status_code == 200
    revoked = client.post(f"{path}/{rotated['id']}/revoke", headers=admin)
    assert revoked.status_code == 200 and revoked.json()["revoked_at"] is not None
    assert client.post(f"{path}/{rotated['id']}/revoke", headers=admin).json() == revoked.json()
    assert verify_key(client, rotated["api_key"]).status_code == 401


def test_failed_replacement_rolls_back_revocation(
    client: TestClient, admin: dict[str, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    application = register(client, admin)
    issued = issue_key(client, admin, application["id"])
    monkeypatch.setattr(
        application_keys, "generate_key", lambda: (issued["prefix"], issued["api_key"], "0" * 64)
    )
    path = f"{APPLICATIONS}/{application['id']}/keys"
    response = client.post(f"{path}/{issued['id']}/rotate", headers=admin)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert verify_key(client, issued["api_key"]).status_code == 200
    listed = client.get(path, headers=admin).json()
    assert len(listed) == 1 and listed[0]["revoked_at"] is None
