"""Small event hooks used by the device service."""

from datetime import datetime, timezone

from app.models import AlertResponse
from app.repositories.device_repository import InMemoryDeviceRepository


def create_offline_alert(
    repository: InMemoryDeviceRepository, device_id: str
) -> AlertResponse:
    """Create and save an alert as a hook for an offline transition."""
    alert = AlertResponse(
        device_id=device_id,
        message=f"Device {device_id} changed status from online to offline.",
        timestamp=datetime.now(timezone.utc),
    )
    return repository.save_alert(alert)