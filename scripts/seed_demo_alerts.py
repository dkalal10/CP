"""Seed or remove only the explicitly marked Hands-on 7 demo alerts."""

import argparse
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGES = (
    "[DEMO Hands-on 7:01] Link availability warning",
    "[DEMO Hands-on 7:02] Repeated link availability warning",
    "[DEMO Hands-on 7:03] Interface utilization warning",
    "[DEMO Hands-on 7:04] Device health warning",
)


def seed_alerts(session: Session) -> tuple[list[int], int]:
    devices = list(session.scalars(select(DeviceRow.device_id).order_by(DeviceRow.device_id)))
    if not devices:
        raise ValueError("At least one existing device is required to seed demo alerts.")
    if "RTR-103" in devices:
        devices.remove("RTR-103")
        devices.insert(0, "RTR-103")
    existing = set(session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES))))
    inserted = []
    for index, message in enumerate(DEMO_MESSAGES):
        if message in existing:
            continue
        device_index = 0 if index < 2 else (index - 1) % len(devices)
        alert = AlertRow(device_id=devices[device_index], message=message, timestamp=datetime.now(timezone.utc))
        session.add(alert)
        session.flush()
        inserted.append(alert.id)
    return inserted, len(DEMO_MESSAGES) - len(inserted)


def cleanup_alerts(session: Session) -> int:
    result = session.execute(delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))
    return result.rowcount


def backup_database(database: Path, backup_dir: Path) -> Path:
    if not database.is_file():
        raise FileNotFoundError(f"Database does not exist: {database}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"netpulse-before-lab7-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.db"
    with sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True) as source:
        with sqlite3.connect(backup) as destination:
            source.backup(destination)
    return backup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("netpulse.db"))
    parser.add_argument("--backup-dir", type=Path, default=Path.home() / "netpulse-backups")
    parser.add_argument("--cleanup", action="store_true")
    args = parser.parse_args()
    backup = backup_database(args.db, args.backup_dir)
    print(f"Backup: {backup}")
    engine = create_engine(f"sqlite:///{args.db.resolve()}")
    try:
        with Session(engine) as session, session.begin():
            if args.cleanup:
                print(f"Demo alerts removed: {cleanup_alerts(session)}")
            else:
                inserted, skipped = seed_alerts(session)
                print(f"Demo alert IDs inserted: {inserted}; already present: {skipped}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()