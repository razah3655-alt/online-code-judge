"""Platform settings that the admin can change while the system runs."""
from typing import Any

from sqlalchemy.orm import Session

from app.languages import LANGUAGES
from app.models import PlatformSetting

DEFAULTS: dict[str, Any] = {
    "enabled_languages": list(LANGUAGES),
    "max_time_limit_ms": 10_000,
    "max_memory_limit_mb": 512,
    "runs_per_minute": 10,
    "ai_enabled": True,
    "emails_enabled": True,
    "self_registration": True,
}


def get_setting(db: Session, key: str) -> Any:
    row = db.get(PlatformSetting, key)
    return row.value if row else DEFAULTS[key]


def all_settings(db: Session) -> dict[str, Any]:
    return {key: get_setting(db, key) for key in DEFAULTS}


def set_setting(db: Session, key: str, value: Any) -> None:
    db.merge(PlatformSetting(key=key, value=value))
