"""Analytics queries against isolated SQLite databases."""

from datetime import datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base, get_session
from app.auth import get_current_user
from app.db.models import AlertRow, DeviceRow
from app.main import app
from app.repositories.analytics_repository import get_device_analytics


def test_empty_analytics(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        result = get_device_analytics(session)
        assert result.total_devices == result.total_alerts == 0
        assert result.by_type == result.alerts_per_device == result.latest_alerts == []
        assert result.by_status == {}
    engine.dispose()


def test_grouped_join_having_latest_and_endpoint(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'analytics.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            DeviceRow(device_id="R1", name="Router", device_type="router", ip_address="1.1.1.1", status="online"),
            DeviceRow(device_id="R2", name="Router 2", device_type="router", ip_address="1.1.1.2", status="offline"),
            DeviceRow(device_id="S1", name="Switch", device_type="switch", ip_address="1.1.1.3", status="online"),
            AlertRow(device_id="R1", message="older", timestamp=datetime(2024, 1, 1)),
            AlertRow(device_id="R1", message="newer", timestamp=datetime(2024, 1, 2)),
            AlertRow(device_id="R1", message="tie winner", timestamp=datetime(2024, 1, 2)),
            AlertRow(device_id="S1", message="switch", timestamp=datetime(2024, 1, 1)),
        ])
        session.commit()
        result = get_device_analytics(session)
        assert (result.total_devices, result.online_devices, result.offline_devices, result.total_alerts) == (3, 2, 1, 4)
        assert [row.model_dump() for row in result.by_type] == [
            {"device_type": "router", "total": 2, "online": 1, "offline": 1},
            {"device_type": "switch", "total": 1, "online": 1, "offline": 0},
        ]
        assert result.by_status == {"offline": 1, "online": 2}
        assert [row.alert_count for row in result.alerts_per_device] == [3, 0, 1]
        assert [(row.device_id, row.alert_count) for row in result.repeated_alert_devices] == [("R1", 3)]
        assert [row.message for row in result.latest_alerts] == ["tie winner", "switch"]

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    try:
        response = TestClient(app).get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
        assert response.status_code == 200
        assert response.headers["X-Request-ID"] == "analytics-test"
        assert response.json()["repeated_alert_devices"][0]["device_id"] == "R1"
    finally:
        app.dependency_overrides.pop(get_session, None)
        app.dependency_overrides.pop(get_current_user, None)
        engine.dispose()