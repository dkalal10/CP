"""Demonstrate CRUD against a disposable SQLite database."""

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory() as directory:
        engine = create_engine(f"sqlite:///{Path(directory) / 'crud.db'}")
        try:
            Base.metadata.create_all(bind=engine)
            with Session(engine) as session:
                with session.begin():
                    device = DeviceRow(
                        device_id="DEMO-1",
                        name="Demo device",
                        device_type="router",
                        ip_address="192.168.10.1",
                        status="online",
                    )
                    session.add(device)
                    session.flush()
                    print(f"Create: added {device.device_id}")
                    device = session.scalar(select(DeviceRow).where(DeviceRow.device_id == "DEMO-1"))
                    assert device is not None
                    print(f"Read: {device.device_id} is {device.status}")
                    device.status = "offline"
                    session.flush()
                    print(f"Update: {device.device_id} is {device.status}")
                    session.delete(device)
                    session.flush()
                    print(f"Delete: DEMO-1 exists: {session.get(DeviceRow, 'DEMO-1') is not None}")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()