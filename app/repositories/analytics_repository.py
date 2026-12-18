"""Read-only SQL analytics over the existing device and alert tables."""

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import AlertRow, DeviceRow
from app.models import DeviceAnalytics, DeviceAlertCount, DeviceTypeAnalytics, LatestDeviceAlert


def get_device_analytics(session: Session) -> DeviceAnalytics:
    grouped = session.execute(
        select(
            DeviceRow.device_type,
            func.count().label("total"),
            func.sum(case((DeviceRow.status == "online", 1), else_=0)).label("online"),
            func.sum(case((DeviceRow.status == "offline", 1), else_=0)).label("offline"),
        ).group_by(DeviceRow.device_type).order_by(DeviceRow.device_type)
    ).all()
    statuses = session.execute(
        select(DeviceRow.status, func.count()).group_by(DeviceRow.status).order_by(DeviceRow.status)
    ).all()
    count = func.count(AlertRow.id).label("alert_count")
    per_device = session.execute(
        select(DeviceRow.device_id, DeviceRow.name, count)
        .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .order_by(DeviceRow.device_id)
    ).all()
    repeated = session.execute(
        select(DeviceRow.device_id, DeviceRow.name, count)
        .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .having(func.count(AlertRow.id) > 1)
        .order_by(count.desc(), DeviceRow.device_id)
    ).all()
    newer = aliased(AlertRow)
    newer_alert = select(newer.id).where(
        and_(
            newer.device_id == AlertRow.device_id,
            or_(
                newer.timestamp > AlertRow.timestamp,
                and_(newer.timestamp == AlertRow.timestamp, newer.id > AlertRow.id),
            ),
        )
    ).exists()
    latest = session.execute(
        select(AlertRow.id, AlertRow.device_id, DeviceRow.name, AlertRow.message, AlertRow.timestamp)
        .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
        .where(~newer_alert)
        .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        .limit(10)
    ).all()
    by_status = dict(statuses)
    return DeviceAnalytics(
        total_devices=sum(row.total for row in grouped),
        online_devices=by_status.get("online", 0),
        offline_devices=by_status.get("offline", 0),
        by_type=[DeviceTypeAnalytics(**row._mapping) for row in grouped],
        by_status=by_status,
        total_alerts=session.scalar(select(func.count()).select_from(AlertRow)) or 0,
        alerts_per_device=[DeviceAlertCount(**row._mapping) for row in per_device],
        repeated_alert_devices=[DeviceAlertCount(**row._mapping) for row in repeated],
        latest_alerts=[LatestDeviceAlert(**row._mapping) for row in latest],
    )