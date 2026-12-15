from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from app import security
from app.access import COOKIE, CurrentUser, Db
from app.config import get_settings
from app.models import User, now
from app.redis_client import hit_limit
from app.schemas import Body, Email, Line, NewPassword
from app.services import audit, mailer
from app.services.platform import get_setting

router = APIRouter(prefix="/api/auth")


class LoginBody(Body):
    email: Email
    password: str


class RegisterBody(Body):
    name: Line
    email: Email
    password: NewPassword


class EmailBody(Body):
    email: Email


class TokenBody(Body):
    token: str


class SetPasswordBody(Body):
    token: str
    password: NewPassword


def limit_by_address(request: Request, action: str, limit: int) -> None:
    address = request.client.host if request.client else "unknown"
    if hit_limit(f"{action}:{address}", limit, 60):
        raise HTTPException(429, "Too many requests. Please wait a minute.")


def describe(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def log_in(request: Request, response: Response, db: Db, body: LoginBody, roles: set[str]) -> dict:
    limit_by_address(request, "login", 120)
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == body.email).with_for_update())
    locked = bool(user and user.locked_until and user.locked_until > now())
    password_ok = security.check_password(user.password_hash if user else None, body.password)
    if user is None or locked or not password_ok or not user.is_active or user.role not in roles:
        if user and not locked and not password_ok:
            user.failed_logins += 1
            if user.failed_logins >= settings.login_max_failures:
                user.locked_until = now() + timedelta(minutes=settings.login_lock_minutes)
                user.failed_logins = 0
                audit.record(db, user, "account locked", user.email)
        db.commit()
        # One message for every reason, so the page does not reveal which accounts exist.
        raise HTTPException(401, "Wrong email or password, or the account is locked for a few minutes")
    if user.email_verified_at is None:
        raise HTTPException(403, "Please verify your email address first")
    user.failed_logins, user.locked_until = 0, None
    token = security.create_session(db, user)
    audit.record(db, user, "login", user.email)
    db.commit()
    response.set_cookie(COOKIE, token, max_age=settings.session_hours * 3600, httponly=True,
                        samesite="lax", secure=settings.cookie_secure)
    return describe(user)


@router.post("/login")
def login(request: Request, response: Response, db: Db, body: LoginBody) -> dict:
    return log_in(request, response, db, body, {"teacher", "student"})


@router.post("/admin-login")
def admin_login(request: Request, response: Response, db: Db, body: LoginBody) -> dict:
    return log_in(request, response, db, body, {"admin"})


@router.post("/logout")
def logout(request: Request, response: Response, db: Db) -> dict:
    security.end_session(db, request.cookies.get(COOKIE))
    db.commit()
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser) -> dict:
    return {"user": describe(user) if user else None}


@router.post("/register", status_code=202)
def register(request: Request, db: Db, body: RegisterBody) -> dict:
    limit_by_address(request, "register", 30)
    if not get_setting(db, "self_registration"):
        raise HTTPException(403, "Registration is closed. Ask your administrator for an invitation.")
    if db.scalar(select(User.id).where(User.email == body.email)) is None:
        user = User(name=body.name, email=body.email, role="student",
                    password_hash=security.hash_password(body.password))
        db.add(user)
        db.flush()
        mailer.send_verification(db, user)
        db.commit()
    return {"message": "Check your email for a link to verify your address."}


@router.post("/resend-verification", status_code=202)
def resend_verification(request: Request, db: Db, body: EmailBody) -> dict:
    limit_by_address(request, "mail", 30)
    user = db.scalar(select(User).where(User.email == body.email, User.is_active))
    if user and user.email_verified_at is None and user.password_hash:
        mailer.send_verification(db, user)
        db.commit()
    return {"message": "If this address needs verification, a new link is on its way."}


@router.post("/verify-email")
def verify_email(db: Db, body: TokenBody) -> dict:
    user = security.use_email_token(db, body.token, ("verify",))
    if user is None:
        raise HTTPException(400, "This link is invalid or has expired")
    user.email_verified_at = now()
    mailer.send_welcome(db, user)
    audit.record(db, user, "email verified", user.email)
    db.commit()
    return {"message": "Your email address is verified. You can log in now."}


@router.post("/forgot-password", status_code=202)
def forgot_password(request: Request, db: Db, body: EmailBody) -> dict:
    limit_by_address(request, "mail", 30)
    user = db.scalar(select(User).where(User.email == body.email, User.is_active))
    if user and user.password_hash:
        mailer.send_reset(db, user)
        db.commit()
    return {"message": "If an account exists for this address, a reset link is on its way."}


@router.post("/set-password")
def set_password(db: Db, body: SetPasswordBody) -> dict:
    """Used by the links in invitation and reset emails. Receiving the link also proves the address."""
    user = security.use_email_token(db, body.token, ("reset", "invite"))
    if user is None:
        raise HTTPException(400, "This link is invalid or has expired")
    user.password_hash = security.hash_password(body.password)
    user.email_verified_at = user.email_verified_at or now()
    user.failed_logins, user.locked_until = 0, None
    security.end_all_sessions(db, user.id)
    audit.record(db, user, "password set", user.email)
    db.commit()
    return {"message": "Your password is saved. You can log in now.", "role": user.role}
