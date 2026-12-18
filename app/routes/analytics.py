"""Read-only device analytics endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.auth import get_current_user
from app.models import DeviceAnalytics
from app.repositories.analytics_repository import get_device_analytics

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/analytics/devices", response_model=DeviceAnalytics)
def device_analytics(
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> DeviceAnalytics:
    return get_device_analytics(session)