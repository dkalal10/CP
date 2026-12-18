"""Authentication and authorization against an isolated SQLite database."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import io
import logging

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.auth import get_current_user
from app import config
from app.db.database import Base, get_session
from app.db.models import UserRow
from app.main import app
from app.security import hash_password, verify_password
from scripts.seed_users import seed_users

SECRET = "test-only-signing-key-with-at-least-32-characters"
ADMIN_PASSWORD = "test-admin-password"
VIEWER_PASSWORD = "test-viewer-password"
DEVICE = {"device_id": "TEST-1", "name": "Test", "device_type": "router", "ip_address": "192.0.2.1"}


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", SECRET)
    engine = create_engine(f"sqlite:///{tmp_path / 'auth.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory.begin() as session:
        seed_users(session, ADMIN_PASSWORD, VIEWER_PASSWORD)

    def override_session():
        with factory() as session:
            try:
                yield session
                session.commit()
            except BaseException:
                session.rollback()
                raise

    @asynccontextmanager
    async def no_lifespan(application):
        yield

    monkeypatch.setattr(app.router, "lifespan_context", no_lifespan)
    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            yield client, factory
    finally:
        app.dependency_overrides.pop(get_session, None)
        app.dependency_overrides.pop(get_current_user, None)
        engine.dispose()


def login(client, username, password):
    return client.post("/auth/login", json={"username": username, "password": password})


def headers(client, username, password):
    response = login(client, username, password)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_login_safe_profile_and_invalid_credentials(api):
    client, _ = api
    auth = headers(client, "admin", ADMIN_PASSWORD)
    profile = client.get("/auth/me", headers=auth)
    assert profile.status_code == 200
    assert profile.headers["cache-control"] == "no-store"
    assert set(profile.json()) == {"username", "role", "is_active", "created_at"}
    assert profile.json()["role"] == "admin"
    assert profile.json()["created_at"].endswith("Z")
    for username, password in (("admin", "wrong"), ("missing", ADMIN_PASSWORD)):
        response = login(client, username, password)
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid credentials"}
        assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("route", ["/devices", "/devices/summary", "/devices/unknown", "/devices/unknown/probe", "/alerts", "/analytics/devices", "/auth/me"])
def test_reads_require_authentication(api, route):
    client, _ = api
    assert client.get(route).status_code == 401
    viewer = headers(client, "viewer", VIEWER_PASSWORD)
    assert client.get(route, headers=viewer).status_code in (200, 404)


def test_admin_and_viewer_permissions_and_probe(api):
    client, _ = api
    admin = headers(client, "admin", ADMIN_PASSWORD)
    viewer = headers(client, "viewer", VIEWER_PASSWORD)
    assert client.post("/devices", json=DEVICE).status_code == 401
    assert client.post("/devices", json=DEVICE, headers=viewer).status_code == 403
    assert client.post("/devices", json=DEVICE, headers=admin).status_code == 201
    assert client.get("/devices/TEST-1/probe", headers=viewer).status_code == 200
    assert client.get("/devices/TEST-1", headers=viewer).json()["status"] == "online"
    assert client.patch("/devices/TEST-1/status", json={"status": "offline"}, headers=viewer).status_code == 403
    assert client.patch("/devices/TEST-1/status", json={"status": "offline"}, headers=admin).status_code == 200
    assert len(client.get("/alerts", headers=viewer).json()) == 1
    assert client.post("/devices", json={**DEVICE, "ip_address": "bad"}, headers=admin).status_code == 422
    assert client.post("/devices", json={**DEVICE, "device_id": "   "}, headers=admin).status_code == 422


def test_invalid_expired_tampered_and_missing_claims(api):
    client, _ = api
    now = datetime.now(timezone.utc)
    tokens = [
        "invalid",
        jwt.encode({"sub": "admin", "iat": now, "exp": now - timedelta(seconds=1)}, SECRET, algorithm="HS256"),
        jwt.encode({"sub": "admin", "iat": now, "exp": now + timedelta(minutes=1)}, "another-key-with-at-least-32-characters", algorithm="HS256"),
        jwt.encode({"sub": "admin", "exp": now + timedelta(minutes=1)}, SECRET, algorithm="HS256"),
    ]
    for token in tokens:
        response = client.get("/devices", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_role_and_active_state_are_checked_each_request(api):
    client, factory = api
    auth = headers(client, "admin", ADMIN_PASSWORD)
    with factory.begin() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "admin"))
        user.role = "viewer"
    assert client.post("/devices", json=DEVICE, headers=auth).status_code == 403
    with factory.begin() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "admin"))
        user.is_active = False
    assert client.get("/devices", headers=auth).status_code == 401
    assert login(client, "admin", ADMIN_PASSWORD).status_code == 401
    with factory.begin() as session:
        session.delete(session.scalar(select(UserRow).where(UserRow.username == "admin")))
    assert client.get("/devices", headers=auth).status_code == 401


def test_seed_idempotency_unique_role_and_hashes(api):
    _, factory = api
    with factory.begin() as session:
        assert seed_users(session, "new-admin-password", "new-viewer-password") == (0, 2)
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert [user.role for user in users] == ["admin", "viewer"]
        assert verify_password(ADMIN_PASSWORD, users[0].hashed_password)
        assert not verify_password("new-admin-password", users[0].hashed_password)
        assert not verify_password("anything", "$argon2id$bad")
    with factory() as session:
        session.add(UserRow(username="admin", role="admin", hashed_password=hash_password("another-password")))
        with pytest.raises(IntegrityError):
            session.commit()
    with factory() as session:
        session.add(UserRow(username="new", role="invalid", hashed_password="hash"))
        with pytest.raises(IntegrityError):
            session.commit()
    with factory() as session:
        with pytest.raises(ValueError):
            seed_users(session, "short", VIEWER_PASSWORD)


def test_headers_cors_and_validation_redaction(api):
    client, _ = api
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options("/devices", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    response = client.options("/devices", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers
    response = client.post("/auth/login", json={"username": "admin", "password": ["sensitive-marker"]})
    assert response.status_code == 422
    assert "sensitive-marker" not in response.text


def test_login_does_not_log_password(api):
    client, _ = api
    handler = next(h for h in logging.getLogger("app").handlers if getattr(h, "_netpulse_structlog_handler", False))
    original = handler.stream
    output = io.StringIO()
    handler.setStream(output)
    try:
        assert login(client, "admin", "sensitive-password-marker").status_code == 401
        assert "sensitive-password-marker" not in output.getvalue()
    finally:
        handler.setStream(original)


def test_local_signing_key_is_generated_once(tmp_path, monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setattr(config, "ROOT", tmp_path)
    first = config.jwt_secret_key()
    assert len(first) >= 32
    assert config.jwt_secret_key() == first
    assert (tmp_path / ".jwt-secret").stat().st_mode & 0o077 == 0
