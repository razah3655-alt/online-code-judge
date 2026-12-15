"""Passwords, login sessions and one-time email links."""
import hashlib
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import EmailToken, LoginSession, User, now

hasher = PasswordHasher()
# Checked when the account does not exist, so both cases take the same time.
DUMMY_HASH = hasher.hash(secrets.token_hex(16))
TOKEN_LIFETIME = {"verify": timedelta(hours=24), "reset": timedelta(hours=1), "invite": timedelta(days=7)}


def hash_password(password: str) -> str:
    return hasher.hash(password)


def check_password(stored_hash: str | None, password: str) -> bool:
    try:
        return hasher.verify(stored_hash or DUMMY_HASH, password) and stored_hash is not None
    except (Argon2Error, InvalidHashError):
        return False


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User) -> str:
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
    token = secrets.token_urlsafe(32)
    lifetime = timedelta(hours=get_settings().session_hours)
    db.add(LoginSession(token_hash=digest(token), user_id=user.id, expires_at=now() + lifetime))
    return token


def session_user(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    return db.scalar(
        select(User).join(LoginSession, LoginSession.user_id == User.id).where(
            LoginSession.token_hash == digest(token), LoginSession.expires_at > now(), User.is_active
        )
    )


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(token)))


def end_all_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))


def create_email_token(db: Session, user: User, purpose: str) -> str:
    """A new link makes older links for the same purpose useless."""
    db.execute(
        update(EmailToken).where(
            EmailToken.user_id == user.id, EmailToken.purpose == purpose, EmailToken.used_at.is_(None)
        ).values(used_at=now())
    )
    token = secrets.token_urlsafe(32)
    db.add(EmailToken(token_hash=digest(token), user_id=user.id, purpose=purpose,
                      expires_at=now() + TOKEN_LIFETIME[purpose]))
    return token


def use_email_token(db: Session, token: str, purposes: tuple[str, ...]) -> User | None:
    """Mark the link as used in the same statement that checks it, so it works exactly once."""
    user_id = db.scalar(
        update(EmailToken).where(
            EmailToken.token_hash == digest(token), EmailToken.purpose.in_(purposes),
            EmailToken.used_at.is_(None), EmailToken.expires_at > now(),
        ).values(used_at=now()).returning(EmailToken.user_id)
    )
    user = db.get(User, user_id) if user_id else None
    return user if user and user.is_active else None
