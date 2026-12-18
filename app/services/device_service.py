"""Business rules for registering devices and recording status alerts."""

from __future__ import annotations

import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger(__name__)
DEFAULT_PAGE_SIZE = 20


class DeviceAlreadyExistsError(Exception):
    """Raised when a device ID is already registered."""


class DeviceNotFoundError(Exception):
    """Raised when a requested device ID is not registered."""


class DeviceService:
    """Coordinate repository operations and device-related business rules."""

    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        """Register a device unless its ID is already in use."""
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        # A device created offline has no prior online-to-offline transition.
        registered_device = self._repository.add_device(device)
        logger.info(
            "device_registered",
            device_id=safe_device_id(registered_device.device_id),
        )
        return registered_device

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        """Filter and page devices while keeping unpaged reads complete."""
        devices = self._repository.list_devices()
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [device for device in devices if device.device_type == device_type]
        if search:
            term = search.casefold()
            devices = [
                device
                for device in devices
                if term
                in " ".join(
                    (
                        device.device_id,
                        device.name,
                        device.device_type,
                        device.ip_address,
                    )
                ).casefold()
            ]

        devices.sort(key=lambda device: device.device_id)
        if limit is None and offset is None:
            return devices

        start = offset or 0
        page_size = limit if limit is not None else DEFAULT_PAGE_SIZE
        return devices[start : start + page_size]

    def get_device_summary(self) -> DeviceSummary:
        """Summarize device statuses and sorted unique types."""
        devices = self._repository.list_devices()
        counts = {"online": 0, "offline": 0}
        for device in devices:
            counts[device.status] += 1
        return DeviceSummary(
            total_devices=len(devices),
            online_count=counts["online"],
            offline_count=counts["offline"],
            device_types=sorted({device.device_type for device in devices}),
        )

    def get(self, device_id: str) -> DeviceResponse:
        """Return a device or raise a service-level not-found error."""
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        """Change status and emit an alert only for online-to-offline transitions."""
        existing_device = self._repository.get_device(device_id)
        if existing_device is None:
            raise DeviceNotFoundError(device_id)

        old_status = existing_device.status
        updated_device = self._repository.update_status(device_id, status)
        if updated_device is None:
            # Keep the service boundary explicit even if storage later changes.
            raise DeviceNotFoundError(device_id)

        # Comparing the old and requested states prevents duplicate alerts for
        # repeated offline updates and alerts for all other status changes.
        logger.info(
            "device_status_changed",
            device_id=safe_device_id(device_id),
            old_status=old_status,
            new_status=status,
        )
        if old_status == "online" and status == "offline":
            create_offline_alert(self._repository, device_id)
            logger.info(
                "offline_alert_created",
                device_id=safe_device_id(device_id),
            )
        return updated_device

    def list_alerts(self) -> list[AlertResponse]:
        """Return recorded alerts without exposing repository storage."""
        return self._repository.list_alerts()