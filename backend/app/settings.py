"""Local configuration loaded from environment variables and the repository .env."""

from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./storage/urban_skin.db")
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    JWT_SECRET = secrets.token_urlsafe(32)
    logging.getLogger(__name__).warning(
        "JWT_SECRET is unset; using an ephemeral key. "
        "Set it in .env to keep sessions across restarts."
    )
JWT_ACCESS_TOKEN_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "30"))
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_IMAGE_PIXELS = int(os.getenv("MAX_IMAGE_PIXELS", "40000000"))
STORAGE_ROOT = Path(os.getenv("STORAGE_ROOT", "storage")).expanduser()
if not STORAGE_ROOT.is_absolute():
    STORAGE_ROOT = PROJECT_ROOT / STORAGE_ROOT
STORAGE_ROOT = STORAGE_ROOT.resolve()

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    ).split(",")
    if origin.strip()
]

