"""SQLite repository and transaction tests using isolated database files."""

import asyncio
from contextlib import contextmanager
from datetime import timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.auth import get_current_user
from app.db.database import Base, get_session
from app.main import app
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def unit_of_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    yield contextmanager(get_session)
    engine.dispose()


def make_device(device_id: str = "RTR-101", device_type: str = "router") -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Test device",
        device_type=device_type,
        ip_address="192.168.10.1",
    )


def test_repository_persists_device_summary_and_alert(unit_of_work) -> None:
    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device_summary().total_devices == 0
        service.register(make_device())
        service.register(make_device("SW-102", "switch"))
        assert len(service.list()) == 2
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(make_device())
        with pytest.raises(DeviceNotFoundError):
            service.get("UNKNOWN")
        with pytest.raises(DeviceNotFoundError):
            service.update_status("UNKNOWN", "offline")

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "online"
        service.update_status("RTR-101", "offline")
        service.update_status("RTR-101", "offline")

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device_summary().model_dump() == {
            "total_devices": 2,
            "online_count": 1,
            "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == "RTR-101"
        assert alerts[0].timestamp.tzinfo == timezone.utc


def test_status_and_alert_roll_back_together(unit_of_work) -> None:
    with unit_of_work() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(make_device())

    with pytest.raises(RuntimeError, match="injected failure"):
        with unit_of_work() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            service.update_status("RTR-101", "offline")
            session.flush()
            raise RuntimeError("injected failure")

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "online"
        assert service.list_alerts() == []


def test_commit_failure_does_not_send_success(unit_of_work, monkeypatch: pytest.MonkeyPatch) -> None:
    with unit_of_work() as session:
        engine = session.get_bind()

    class FailingCommitSession(Session):
        def commit(self) -> None:
            self.flush()
            raise RuntimeError("injected commit failure")

    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine, class_=FailingCommitSession))
    body = make_device().model_dump_json().encode()
    messages = []

    async def request() -> None:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/devices",
            "raw_path": b"/devices",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "server": ("test", 80),
            "client": ("test", 1234),
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            messages.append(message)

        with pytest.raises(RuntimeError, match="injected commit failure"):
            await app(scope, receive, send)

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    try:
        asyncio.run(request())
    finally:
        app.dependency_overrides.pop(get_current_user, None)
    assert next(message["status"] for message in messages if message["type"] == "http.response.start") == 500
    with Session(engine) as session:
        assert DeviceService(SQLAlchemyDeviceRepository(session)).list() == []