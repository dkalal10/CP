"""HTTP endpoints for devices and alerts."""

from fastapi import APIRouter, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceSummary, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter()

# These shared objects keep in-memory state available between HTTP requests.
repository = InMemoryDeviceRepository()
device_service = DeviceService(repository)


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "A device with this ID already exists."}},
)
def register_device(device: DeviceCreate) -> DeviceResponse:
    """Register a device."""
    return device_service.register(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    """List all registered devices."""
    return device_service.list()


@router.get("/devices/summary", response_model=DeviceSummary)
def get_device_summary() -> DeviceSummary:
    """Summarize registered devices."""
    return device_service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "The requested device was not found."}},
)
def get_device(device_id: str) -> DeviceResponse:
    """Retrieve one device by its ID."""
    return device_service.get(device_id)


@router.get(
    "/devices/{device_id}/probe",
    responses={404: {"description": "The requested device was not found."}},
)
async def probe_device(device_id: str) -> dict[str, str | bool]:
    """Simulate a probe for a registered device without changing state."""
    device_service.get(device_id)
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "The requested device was not found."}},
)
def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
    """Update a device status."""
    return device_service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    """List alerts created by device status transitions."""
    return device_service.list_alerts()