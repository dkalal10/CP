"""Create local demo users without changing existing accounts."""

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ROOT
from app.db.database import Base, engine, get_session
from app.db.models import UserRow
from app.security import hash_password
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")


def seed_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    if any(not 12 <= len(password) <= 1024 for password in (admin_password, viewer_password)):
        raise ValueError("Both demo passwords must be between 12 and 1024 characters")
    inserted = skipped = 0
    for username, role, password in (
        ("admin", "admin", admin_password), ("viewer", "viewer", viewer_password)
    ):
        if session.scalar(select(UserRow).where(UserRow.username == username)):
            skipped += 1
            continue
        session.add(UserRow(username=username, role=role, hashed_password=hash_password(password), is_active=True))
        inserted += 1
    session.flush()
    return inserted, skipped


def main() -> None:
    admin_password = os.getenv("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.getenv("DEMO_VIEWER_PASSWORD", "")
    if any(not 12 <= len(password) <= 1024 for password in (admin_password, viewer_password)):
        raise SystemExit("Set both demo passwords locally (12 to 1024 characters each).")
    Base.metadata.create_all(bind=engine)
    from contextlib import contextmanager

    with contextmanager(get_session)() as session:
        inserted, skipped = seed_users(session, admin_password, viewer_password)
    print(f"Seed complete: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
