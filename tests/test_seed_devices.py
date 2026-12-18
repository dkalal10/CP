"""Seed script tests using an isolated temporary SQLite database."""

from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow
from scripts.seed_devices import seed_devices


def test_seed_is_idempotent_and_preserves_existing_device(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'seed-test.db'}")
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        session.add(
            DeviceRow(
                device_id="EXISTING-DEVICE",
                name="Existing device",
                device_type="router",
                ip_address="192.168.1.1",
                status="online",
            )
        )
        session.commit()

    with Session(engine) as session:
        assert seed_devices(session) == (15, 0)
        session.commit()

    with Session(engine) as session:
        assert seed_devices(session) == (0, 15)
        session.commit()
        devices = session.scalars(select(DeviceRow)).all()

    assert len(devices) == 16
    existing = next(device for device in devices if device.device_id == "EXISTING-DEVICE")
    assert existing.name == "Existing device"
    assert existing.status == "online"
    assert sum(device.status == "online" for device in devices) == 12
    assert sum(device.status == "offline" for device in devices) == 4
    engine.dispose()