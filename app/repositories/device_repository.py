"""In-memory storage for devices and alerts."""

from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus


class InMemoryDeviceRepository:
    """Own device and alert storage for the lifetime of one application process."""

    def __init__(self) -> None:
        # Instance state gives each repository (and each test) independent data.
        self._devices: dict[str, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        """Store and return an independent copy of a device."""
        stored_device = DeviceResponse(**device.model_dump())
        self._devices[stored_device.device_id] = stored_device.model_copy(deep=True)
        return stored_device.model_copy(deep=True)

    def list_devices(self) -> list[DeviceResponse]:
        """Return copies so callers cannot mutate the repository's records."""
        return [device.model_copy(deep=True) for device in self._devices.values()]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        """Return a copied device, or None when its ID is unknown."""
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device is not None else None

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None:
        """Update a device's status and return a copy, if it exists."""
        device = self._devices.get(device_id)
        if device is None:
            return None

        updated_device = device.model_copy(update={"status": status}, deep=True)
        self._devices[device_id] = updated_device
        return updated_device.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        """Store and return an independent copy of an alert."""
        self._alerts.append(alert.model_copy(deep=True))
        return alert.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        """Return copies so callers cannot mutate stored alerts."""
        return [alert.model_copy(deep=True) for alert in self._alerts]