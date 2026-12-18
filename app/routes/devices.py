"""HTTP endpoints for devices and alerts."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
import structlog

from app.db.dependencies import get_device_service
from app.auth import get_current_user, require_admin
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter(dependencies=[Depends(get_current_user)])
logger = structlog.get_logger(__name__)

def get_probe_device(
    device_id: str, service: Annotated[DeviceService, Depends(get_device_service)]
) -> DeviceResponse:
    return service.get(device_id)


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    responses={409: {"description": "A device with this ID already exists."}},
)
def register_device(
    device: DeviceCreate, service: Annotated[DeviceService, Depends(get_device_service)]
) -> DeviceResponse:
    """Register a device."""
    logger.info(
        "device_registration_requested",
        device_id=safe_device_id(device.device_id),
    )
    return service.register(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(
    service: Annotated[DeviceService, Depends(get_device_service)],
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
) -> list[DeviceResponse]:
    """List devices with optional filters and pagination."""
    return service.list(
        status=status,
        device_type=device_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/devices/summary", response_model=DeviceSummary)
def get_device_summary(service: Annotated[DeviceService, Depends(get_device_service)]) -> DeviceSummary:
    """Summarize registered devices."""
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "The requested device was not found."}},
)
def get_device(
    device_id: str, service: Annotated[DeviceService, Depends(get_device_service)]
) -> DeviceResponse:
    """Retrieve one device by its ID."""
    return service.get(device_id)


@router.get(
    "/devices/{device_id}/probe",
    responses={404: {"description": "The requested device was not found."}},
)
async def probe_device(
    device_id: str, device: Annotated[DeviceResponse, Depends(get_probe_device)]
) -> dict[str, str | bool]:
    """Simulate a probe for a registered device without changing state."""
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    dependencies=[Depends(require_admin)],
    responses={404: {"description": "The requested device was not found."}},
)
def update_device_status(
    device_id: str, update: StatusUpdate,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    """Update a device status."""
    return service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: Annotated[DeviceService, Depends(get_device_service)]) -> list[AlertResponse]:
    """List alerts created by device status transitions."""
    return service.list_alerts()