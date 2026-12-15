"""Fill the database. Safe to run again: everything is looked up before it is created.

    python -m app.seed          admin account and platform settings only
    python -m app.seed --demo   also judges, students, problems, a ready test and sample submissions
"""
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DEMO_PREFIX, get_settings
from app.db import SessionLocal
from app.models import PlatformSetting, User, now
from app.security import hash_password
from app.services.platform import DEFAULTS


def ensure_user(db: Session, email: str, name: str, role: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        user = User(email=email.lower(), name=name, role=role, password_hash=hash_password(password),
                    email_verified_at=now())
        db.add(user)
        db.flush()
    return user


def seed_essentials(db: Session) -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD before seeding.")
    if settings.app_env == "production" and settings.admin_password.startswith(DEMO_PREFIX):
        raise SystemExit("ADMIN_PASSWORD still has the public demo value. Set a private one for production.")
    ensure_user(db, settings.admin_email, "Administrator", "admin", settings.admin_password)
    for key, value in DEFAULTS.items():
        if db.get(PlatformSetting, key) is None:
            db.add(PlatformSetting(key=key, value=value))
    db.commit()
    print(f"Admin account ready: {settings.admin_email}")


def main() -> None:
    with SessionLocal() as db:
        seed_essentials(db)


if __name__ == "__main__":
    main()
