"""Request tracing and structured logging tests using isolated SQLite data."""

import io
import json
import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_session
from app.auth import get_current_user
from app.main import app
from app.services import device_service as device_service_module
from app.services.device_service import DeviceService


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'request-tracing.db'}")
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)

    def override_get_session():
        session = test_session()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    @asynccontextmanager
    async def no_database_lifespan(application):
        yield

    monkeypatch.setattr(app.router, "lifespan_context", no_database_lifespan)
    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def read_json_events(output: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in output.splitlines() if line.strip()]


@pytest.fixture
def captured_json_logs():
    application_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in application_logger.handlers
        if getattr(handler, "_netpulse_structlog_handler", False)
    )
    original_stream = handler.stream
    output = io.StringIO()
    handler.setStream(output)
    try:
        yield output
    finally:
        handler.setStream(original_stream)


def test_generated_request_id_and_completion_log(
    client: TestClient, captured_json_logs
) -> None:
    response = client.get("/health")

    request_id = response.headers["X-Request-ID"]
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert response.json() == {"status": "ok"}
    completed = next(
        event
        for event in read_json_events(captured_json_logs.getvalue())
        if event["event"] == "request_completed"
    )
    assert completed["request_id"] == request_id
    assert completed["method"] == "GET"
    assert completed["path"] == "/health"
    assert completed["status_code"] == 200
    assert isinstance(completed["duration_ms"], float)
    assert completed["level"] == "info"
    assert isinstance(completed["timestamp"], str)


def test_device_list_filters_search_sorting_and_pagination(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    devices = [
        ("DEV-004", "Cisco-Core", "router", "192.168.10.4", "offline"),
        ("DEV-001", "Cisco-Edge", "switch", "192.168.10.1", "online"),
        ("DEV-003", "Office-Router", "router", "192.168.10.3", "online"),
        ("DEV-002", "Lab-Server", "server", "192.168.10.2", "offline"),
    ]
    for device_id, name, device_type, ip_address, device_status in devices:
        response = client.post(
            "/devices",
            json={
                "device_id": device_id,
                "name": name,
                "device_type": device_type,
                "ip_address": ip_address,
                "status": device_status,
            },
        )
        assert response.status_code == 201

    assert [row["device_id"] for row in client.get("/devices").json()] == [
        "DEV-001",
        "DEV-002",
        "DEV-003",
        "DEV-004",
    ]
    assert [row["device_id"] for row in client.get("/devices?status=offline").json()] == [
        "DEV-002",
        "DEV-004",
    ]
    assert [
        row["device_id"]
        for row in client.get("/devices?device_type=router").json()
    ] == ["DEV-003", "DEV-004"]
    assert [
        row["device_id"]
        for row in client.get(
            "/devices?search=cisco&status=offline&device_type=router"
        ).json()
    ] == ["DEV-004"]
    assert client.get("/devices?search=NoSuchDevice").json() == []
    assert [row["device_id"] for row in client.get("/devices?search=cIsCo").json()] == [
        "DEV-001",
        "DEV-004",
    ]
    assert [
        row["device_id"]
        for row in client.get("/devices?limit=2&offset=1").json()
    ] == ["DEV-002", "DEV-003"]

    monkeypatch.setattr(device_service_module, "DEFAULT_PAGE_SIZE", 2)
    assert [
        row["device_id"] for row in client.get("/devices?offset=1").json()
    ] == ["DEV-002", "DEV-003"]
    assert len(client.get("/devices").json()) == 4


def test_registration_contract_validation_and_persistence(client: TestClient) -> None:
    device = {
        "device_id": "RTR-106",
        "name": "Chennai-Edge-Router",
        "device_type": "router",
        "ip_address": "192.168.80.10",
    }
    response = client.post("/devices", json=device, headers={"X-Request-ID": "lab-6"})
    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == "lab-6"
    assert response.json() == {**device, "status": "online"}
    assert client.get("/devices/RTR-106").json() == response.json()
    duplicate = client.post("/devices", json=device)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device ID already exists"}
    for changes in (
        {"device_id": ""},
        {"name": ""},
        {"device_type": "firewall"},
        {"ip_address": "999.1.1.1"},
        {"ip_address": "2001:db8::1"},
    ):
        assert client.post("/devices", json={**device, **changes}).status_code == 422


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_device_list_rejects_invalid_pagination(client: TestClient, query: str) -> None:
    response = client.get(f"/devices?{query}")

    assert response.status_code == 422


def test_supplied_and_invalid_request_ids(client: TestClient) -> None:
    supplied = client.get("/health", headers={"X-Request-ID": "lab-trace-101"})
    invalid = client.get("/health", headers={"X-Request-ID": "not a safe id"})

    assert supplied.headers["X-Request-ID"] == "lab-trace-101"
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["X-Request-ID"])


def test_device_workflow_events_share_request_id_and_alert_is_not_duplicated(
    client: TestClient, captured_json_logs
) -> None:
    registration = client.post(
        "/devices",
        headers={"X-Request-ID": "lab-register-401"},
        json={
            "device_id": "RTR-401",
            "name": "Branch Router",
            "device_type": "router",
            "ip_address": "192.168.10.41",
            "status": "online",
        },
    )
    assert registration.status_code == 201

    first_update = client.patch(
        "/devices/RTR-401/status",
        headers={"X-Request-ID": "lab-trace-401"},
        json={"status": "offline"},
    )
    repeated_update = client.patch(
        "/devices/RTR-401/status",
        headers={"X-Request-ID": "lab-trace-401"},
        json={"status": "offline"},
    )
    alerts = client.get("/alerts")
    events = read_json_events(captured_json_logs.getvalue())

    assert first_update.status_code == repeated_update.status_code == 200
    assert first_update.headers["X-Request-ID"] == "lab-trace-401"
    assert repeated_update.headers["X-Request-ID"] == "lab-trace-401"
    assert alerts.status_code == 200
    assert len(alerts.json()) == 1
    registration_events = [
        event
        for event in events
        if event["event"] in {"device_registration_requested", "device_registered"}
    ]
    assert {event["request_id"] for event in registration_events} == {
        "lab-register-401"
    }
    assert "Branch Router" not in captured_json_logs.getvalue()
    status_events = [
        event
        for event in events
        if event["event"] in {"device_status_changed", "offline_alert_created"}
    ]
    assert {event["request_id"] for event in status_events} == {"lab-trace-401"}
    assert sum(event["event"] == "offline_alert_created" for event in events) == 1
    assert all(event["device_id"] == "RTR-401" for event in status_events)


def test_domain_not_found_logs_one_warning_and_preserves_response(
    client: TestClient, captured_json_logs
) -> None:
    response = client.get(
        "/devices/unknown-404", headers={"X-Request-ID": "lab-trace-404"}
    )
    events = read_json_events(captured_json_logs.getvalue())

    warnings = [event for event in events if event["level"] == "warning"]
    assert response.status_code == 404
    assert response.json() == {"detail": "Device not found"}
    assert response.headers["X-Request-ID"] == "lab-trace-404"
    assert len(warnings) == 1
    assert warnings[0]["event"] == "device_not_found"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["device_id"] == "unknown-404"
    completed = next(event for event in events if event["event"] == "request_completed")
    assert completed["request_id"] == "lab-trace-404"
    assert completed["status_code"] == 404


def test_unexpected_error_is_logged_and_response_keeps_request_id(
    client: TestClient, captured_json_logs, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_get(self: DeviceService, device_id: str):
        raise RuntimeError("injected test failure")

    monkeypatch.setattr(DeviceService, "get", fail_get)
    response = client.get(
        "/devices/RTR-ERROR", headers={"X-Request-ID": "lab-trace-error"}
    )
    events = read_json_events(captured_json_logs.getvalue())

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert response.headers["X-Request-ID"] == "lab-trace-error"
    error = next(event for event in events if event["event"] == "request_failed")
    assert error["level"] == "error"
    assert error["error_type"] == "RuntimeError"
    assert "exception" in error
    assert "Traceback" in error["exception"]
    assert "injected test failure" not in error["exception"]
    completed = next(event for event in events if event["event"] == "request_completed")
    assert completed["request_id"] == "lab-trace-error"
    assert completed["status_code"] == 500


def test_sensitive_fields_are_redacted_in_rendered_json(
    client: TestClient, captured_json_logs
) -> None:
    import structlog

    structlog.get_logger("app.tests.redaction").info(
        "redaction_demo", token="DEMO-DO-NOT-USE", device_id="RTR-TEST"
    )
    output = captured_json_logs.getvalue()

    assert "DEMO-DO-NOT-USE" not in output
    event = next(
        event for event in read_json_events(output) if event["event"] == "redaction_demo"
    )
    assert event["token"] == "***"
    assert event["device_id"] == "RTR-TEST"


def test_duplicate_registration_logs_one_warning(
    client: TestClient, captured_json_logs
) -> None:
    device = {
        "device_id": "RTR-DUPLICATE",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
    }
    assert client.post("/devices", json=device).status_code == 201

    response = client.post("/devices", json=device)
    events = read_json_events(captured_json_logs.getvalue())
    warnings = [event for event in events if event["level"] == "warning"]

    assert response.status_code == 409
    assert response.json() == {"detail": "Device ID already exists"}
    assert len(warnings) == 1
    assert warnings[0]["event"] == "device_already_exists"
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == "RTR-DUPLICATE"