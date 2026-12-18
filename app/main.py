"""FastAPI application entry point for NetPulse."""

from fastapi import FastAPI

from app.routes.devices import router as devices_router


app = FastAPI(
    title="NetPulse API",
    description=(
        "A learning-oriented, in-memory network-device monitoring API. "
        "It does not contact real devices."
    ),
)
app.include_router(devices_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok"}