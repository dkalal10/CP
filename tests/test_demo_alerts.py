"""Isolated tests for backup, repeatable demo seeding, and targeted cleanup."""

import sqlite3
from datetime import datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from scripts.seed_demo_alerts import backup_database, cleanup_alerts, seed_alerts


def test_seed_repeat_cleanup_preserves_existing_data_and_backup(tmp_path):
    database = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{database}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            DeviceRow(device_id="RTR-103", name="Router", device_type="router", ip_address="1.1.1.1", status="offline"),
            DeviceRow(device_id="S1", name="Switch", device_type="switch", ip_address="1.1.1.2", status="online"),
            AlertRow(device_id="RTR-103", message="existing alert", timestamp=datetime(2024, 1, 1)),
        ])
        session.commit()
        backup = backup_database(database, tmp_path / "backups")
        with sqlite3.connect(backup) as connection:
            assert connection.execute("select count(*) from alerts").fetchone()[0] == 1
        ids, skipped = seed_alerts(session)
        assert len(ids) == 4 and skipped == 0
        session.commit()
        assert seed_alerts(session) == ([], 4)
        session.commit()
        alerts = session.scalars(select(AlertRow)).all()
        assert len(alerts) == 5
        assert sum(alert.device_id == "RTR-103" for alert in alerts) >= 3
        assert cleanup_alerts(session) == 4
        session.commit()
        assert [alert.message for alert in session.scalars(select(AlertRow))] == ["existing alert"]
        assert session.get(DeviceRow, "RTR-103").status == "offline"
    engine.dispose()


def test_seed_without_devices_and_missing_backup_source(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, pytest.raises(ValueError, match="existing device"):
        seed_alerts(session)
    with pytest.raises(FileNotFoundError):
        backup_database(tmp_path / "missing.db", tmp_path / "backups")
    engine.dispose()