"""FastAPI application entry point for NetPulse."""

from contextlib import asynccontextmanager
import re
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
import structlog

from app.db import models as db_models
from app.db.database import engine
from app.config import CORS_ORIGINS
from app.logging_config import configure_logging, safe_device_id
from app.routes.analytics import router as analytics_router
from app.routes.devices import router as devices_router
from app.routes.auth import router as auth_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


configure_logging()
logger = structlog.get_logger(__name__)
SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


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
app.add_middleware(
    CORSMiddleware, allow_origins=list(CORS_ORIGINS),
    allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.include_router(auth_router)
app.include_router(devices_router)
app.include_router(analytics_router)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    structlog.contextvars.clear_contextvars()
    supplied_id = request.headers.get("X-Request-ID", "")
    request_id = supplied_id if SAFE_REQUEST_ID.fullmatch(supplied_id) else uuid4().hex
    structlog.contextvars.bind_contextvars(request_id=request_id)
    request.state.request_id = request_id
    started_at = perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/auth/"):
            response.headers["Cache-Control"] = "no-store"
        return response
    except Exception as error:
        logger.exception("request_failed", error_type=type(error).__name__)
        raise
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        logger.info(
            "request_completed",
            method=request.method,
            path=path,
            status_code=status_code,
            duration_ms=round((perf_counter() - started_at) * 1000, 3),
        )
        structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "device_already_exists",
        error_type=type(error).__name__,
        device_id=safe_device_id(error.args[0] if error.args else None),
    )
    return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(RequestValidationError)
def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]})


@app.exception_handler(DeviceNotFoundError)
def device_not_found_handler(request: Request, error: DeviceNotFoundError) -> JSONResponse:
    logger.warning(
        "device_not_found",
        error_type=type(error).__name__,
        device_id=safe_device_id(error.args[0] if error.args else None),
    )
    return JSONResponse(status_code=404, content={"detail": "Device not found"})


@app.exception_handler(Exception)
def unexpected_error_handler(request: Request, error: Exception) -> PlainTextResponse:
    request_id = getattr(request.state, "request_id", None)
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    if request_id:
        headers["X-Request-ID"] = request_id
    return PlainTextResponse("Internal Server Error", status_code=500, headers=headers)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok"}