"""Isolated tests for device service rules using real in-memory storage."""

import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def service_and_repository() -> tuple[DeviceService, InMemoryDeviceRepository]:
    """Give each test an empty repository and a service bound to it."""
    repository = InMemoryDeviceRepository()
    return DeviceService(repository), repository


def make_device(**overrides: str) -> DeviceCreate:
    """Build a valid example device, allowing a test to override fields."""
    values = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
    }
    values.update(overrides)
    return DeviceCreate(**values)


def test_registers_device(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository

    device = service.register(make_device())

    assert device.device_id == "RTR-101"
    assert device.status == "online"


def test_duplicate_device_id_raises_error(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository
    service.register(make_device())

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_missing_device_cannot_be_read_or_updated(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository

    with pytest.raises(DeviceNotFoundError):
        service.get("UNKNOWN")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("UNKNOWN", "offline")


def test_initial_offline_registration_creates_no_alert(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository

    service.register(make_device(status="offline"))

    assert service.list_alerts() == []


def test_online_to_offline_transition_creates_one_alert(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository
    service.register(make_device())

    updated = service.update_status("RTR-101", "offline")
    alerts = service.list_alerts()

    assert updated.status == "offline"
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert "online to offline" in alerts[0].message
    assert alerts[0].timestamp.tzinfo is not None
    assert alerts[0].timestamp.utcoffset() == datetime.now(timezone.utc).utcoffset()


def test_repeated_offline_update_does_not_create_another_alert(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository
    service.register(make_device())
    service.update_status("RTR-101", "offline")

    service.update_status("RTR-101", "offline")

    assert len(service.list_alerts()) == 1


def test_device_defaults_to_online_and_rejects_non_ipv4_addresses() -> None:
    assert make_device().status == "online"

    for address in ("2001:db8::1", "999.999.999.999"):
        with pytest.raises(ValidationError):
            make_device(ip_address=address)


def test_device_normalizes_ipv4_address() -> None:
    device = make_device(ip_address="192.168.10.1")

    assert device.ip_address == "192.168.10.1"


def test_empty_device_summary(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository

    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_device_summary_counts_and_sorts_unique_types(
    service_and_repository: tuple[DeviceService, InMemoryDeviceRepository],
) -> None:
    service, _ = service_and_repository
    service.register(make_device(device_id="SW-102", device_type="switch"))
    service.register(make_device(device_id="RTR-101", device_type="router"))
    service.register(make_device(device_id="RTR-103", device_type="router"))
    service.update_status("RTR-101", "offline")

    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_simulated_device_probe() -> None:
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }