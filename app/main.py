"""FastAPI application entry point for NetPulse."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routes.devices import router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


app = FastAPI(
    title="NetPulse API",
    description=(
        "A learning-oriented, in-memory network-device monitoring API. "
        "It does not contact real devices."
    ),
)
app.include_router(devices_router)


@app.exception_handler(DeviceAlreadyExistsError)
def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
def device_not_found_handler(request: Request, error: DeviceNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "Device not found"})


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok"}