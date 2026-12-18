"""FastAPI application entry point for NetPulse."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.db import models as db_models
from app.db.database import engine
from app.routes.devices import router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_models.Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="NetPulse API",
    description=(
        "A learning-oriented network-device monitoring API using SQLite. "
        "It does not contact real devices."
    ),
    lifespan=lifespan,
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