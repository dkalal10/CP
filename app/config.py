"""Local authentication configuration."""

import os
import secrets
import tempfile
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = 30
CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def jwt_secret_key() -> str:
    configured = os.environ.get("JWT_SECRET_KEY")
    if configured:
        if len(configured) < 32:
            raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters")
        return configured
    path = ROOT / ".jwt-secret"
    if not path.exists():
        fd, temporary = tempfile.mkstemp(prefix=".jwt-secret-", dir=ROOT)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                file.write(secrets.token_urlsafe(48))
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary)
    key = path.read_text(encoding="utf-8").strip()
    if len(key) < 32:
        raise RuntimeError("Local JWT signing key is invalid")
    return key
