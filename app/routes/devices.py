"""HTTP endpoints for devices and alerts."""

from fastapi import APIRouter, HTTPException, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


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
    """Register a device and translate duplicate IDs into HTTP 409."""
    try:
        return device_service.register(device)
    except DeviceAlreadyExistsError as error:
        raise HTTPException(status_code=409, detail="Device ID already exists") from error


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    """List all registered devices."""
    return device_service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "The requested device was not found."}},
)
def get_device(device_id: str) -> DeviceResponse:
    """Retrieve one device by its ID."""
    try:
        return device_service.get(device_id)
    except DeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail="Device not found") from error


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "The requested device was not found."}},
)
def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
    """Update a device status and translate missing IDs into HTTP 404."""
    try:
        return device_service.update_status(device_id, update.status)
    except DeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail="Device not found") from error


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    """List alerts created by device status transitions."""
    return device_service.list_alerts()