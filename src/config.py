from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
BASE_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE = BASE_DIR / ".env.example"

BOGOTA_TZ = timezone(timedelta(hours=-5))


def load_env(path: Path | None = None) -> dict[str, str]:
    candidates = [path] if path else [ENV_FILE, ENV_EXAMPLE]
    if FROZEN and path is None:
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        if meipass.is_dir():
            candidates.append(meipass / ".env")
    target = next((c for c in candidates if c and c.exists()), None)
    values: dict[str, str] = {}
    if target is None:
        return values
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


ENV = load_env()


def get(key: str, default: str = "") -> str:
    return os.environ.get(key) or ENV.get(key, default)


def logo_path() -> Path:
    candidates = [
        BASE_DIR / "assets" / "logo_sinfondo.png",
        BASE_DIR.parent / "public" / "img" / "logo_sinfondo.png",
    ]
    if FROZEN:
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        if meipass.is_dir():
            candidates.append(meipass / "public" / "img" / "logo_sinfondo.png")
    return next((c for c in candidates if c.exists()), candidates[0])


def now_bogota() -> datetime:
    return datetime.now(BOGOTA_TZ)


def db_settings() -> dict[str, object]:
    return {
        "host": get("DB_HOST"),
        "port": int(get("DB_PORT", "3306") or "3306"),
        "user": get("DB_USERNAME"),
        "password": get("DB_PASSWORD"),
        "database": get("DB_DATABASE"),
        "ssl_mode": get("DB_SSL_MODE", "REQUIRED").upper(),
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
    }
