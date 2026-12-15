import csv
import io
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import Field, TypeAdapter, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app import security
from app.access import CurrentUser, Db
from app.languages import LANGUAGES
from app.models import AuditLog, EmailLog, Job, Problem, Submission, Test, User
from app.schemas import Body, Email, Language, Line
from app.services import audit, health, mailer, queue
from app.services.platform import all_settings, set_setting

router = APIRouter(prefix="/api/admin")


class UserBody(Body):
    name: Line
    email: Email
    role: Literal["teacher", "student"]


class UserPatch(Body):
    name: Line | None = None
    email: Email | None = None
    is_active: bool | None = None


class SettingsBody(Body):
    enabled_languages: list[Language] = Field(min_length=1)
    max_time_limit_ms: int = Field(ge=100, le=20_000)
    max_memory_limit_mb: int = Field(ge=32, le=1024)
    runs_per_minute: int = Field(ge=1, le=120)
    ai_enabled: bool
    emails_enabled: bool
    self_registration: bool


def describe(user: User) -> dict:
    return {
        "id": user.id, "name": user.name, "email": user.email, "role": user.role,
        "is_active": user.is_active, "verified": user.email_verified_at is not None,
        "created_at": user.created_at,
    }


def managed_user(db: Db, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.role == "admin":
        raise HTTPException(403, "Admin accounts are managed with the seed command")
    return user


def create_user(db: Db, name: str, email: str, role: str) -> User:
    user = User(name=name, email=email, role=role)
    db.add(user)
    db.flush()
    mailer.send_invitation(db, user)
    return user


@router.get("/status")
def status(db: Db) -> dict:
    by_status = dict(db.execute(select(Submission.status, func.count()).group_by(Submission.status)).all())
    internal = db.scalar(select(func.count()).where(Submission.verdict == "Internal Error"))
    failed = db.scalars(select(Job).where(Job.status == "failed").order_by(Job.id.desc()).limit(10))
    return {
        "health": health.check(),
        "queue": queue.stats(db),
        "submissions": {
            "queued": by_status.get("queued", 0), "running": by_status.get("running", 0),
            "finished": by_status.get("finished", 0), "failed": internal,
        },
        "users": dict(db.execute(select(User.role, func.count()).group_by(User.role)).all()),
        "problems": db.scalar(select(func.count(Problem.id))),
        "tests": db.scalar(select(func.count(Test.id))),
        "failed_jobs": [
            {"id": j.id, "kind": j.kind, "ref_id": j.ref_id, "error": j.error, "finished_at": j.finished_at}
            for j in failed
        ],
    }


@router.get("/users")
def list_users(db: Db, q: str = "", role: str = "", page: int = 1) -> dict:
    query = select(User)
    if q:
        query = query.where(or_(User.name.icontains(q, autoescape=True), User.email.icontains(q, autoescape=True)))
    if role:
        query = query.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(query.order_by(User.role, User.name, User.id).offset((max(page, 1) - 1) * 50).limit(50))
    return {"total": total, "users": [describe(u) for u in users]}


@router.post("/users", status_code=201)
def add_user(db: Db, admin: CurrentUser, body: UserBody) -> dict:
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(409, "An account with this email already exists")
    user = create_user(db, body.name, body.email, body.role)
    audit.record(db, admin, f"created {body.role}", user.email)
    db.commit()
    return describe(user)


@router.post("/users/import")
def import_students(db: Db, admin: CurrentUser, file: UploadFile) -> dict:
    """CSV with the columns name and email. Good rows are imported even when other rows have mistakes."""
    raw = file.file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(413, "The file is larger than 1 MB")
    try:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error):
        raise HTTPException(400, "The file is not a valid UTF-8 CSV file") from None
    if not rows or not {"name", "email"} <= set(rows[0]):
        raise HTTPException(400, "The first line must contain the columns name and email")
    created, problems = 0, []
    for number, row in enumerate(rows, start=2):
        try:
            name = TypeAdapter(Line).validate_python(row["name"])
            email = TypeAdapter(Email).validate_python((row["email"] or "").strip())
        except ValidationError:
            problems.append(f"Line {number}: invalid name or email")
            continue
        if db.scalar(select(User.id).where(User.email == email)):
            problems.append(f"Line {number}: {email} already exists")
            continue
        create_user(db, name, email, "student")
        created += 1
    audit.record(db, admin, "imported students", f"{created} accounts")
    db.commit()
    return {"created": created, "problems": problems}


@router.patch("/users/{user_id}")
def edit_user(db: Db, admin: CurrentUser, user_id: int, body: UserPatch) -> dict:
    user = managed_user(db, user_id)
    if body.name is not None:
        user.name = body.name
    if body.email is not None and body.email != user.email:
        if db.scalar(select(User.id).where(User.email == body.email)):
            raise HTTPException(409, "An account with this email already exists")
        user.email, user.email_verified_at = body.email, None
        security.end_all_sessions(db, user.id)
        if user.password_hash:
            mailer.send_verification(db, user)
        else:
            mailer.send_invitation(db, user)
    action = "edited account"
    if body.is_active is not None and body.is_active != user.is_active:
        user.is_active = body.is_active
        action = "activated account" if body.is_active else "deactivated account"
        if not body.is_active:
            security.end_all_sessions(db, user.id)
    audit.record(db, admin, action, user.email)
    db.commit()
    return describe(user)


@router.post("/users/{user_id}/invite", status_code=202)
def invite_again(db: Db, user_id: int) -> dict:
    user = managed_user(db, user_id)
    if user.password_hash:
        raise HTTPException(409, "This user has already accepted the invitation")
    mailer.send_invitation(db, user)
    db.commit()
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(db: Db, admin: CurrentUser, user_id: int) -> dict:
    user = managed_user(db, user_id)
    email = user.email
    try:
        db.delete(user)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This judge owns problems or tests. Deactivate the account instead.") from None
    audit.record(db, admin, "deleted account", email)
    db.commit()
    return {"ok": True}


@router.get("/settings")
def read_settings(db: Db) -> dict:
    return {**all_settings(db), "languages": {key: value["label"] for key, value in LANGUAGES.items()}}


@router.put("/settings")
def write_settings(db: Db, admin: CurrentUser, body: SettingsBody) -> dict:
    for key, value in body.model_dump().items():
        set_setting(db, key, value)
    audit.record(db, admin, "changed platform settings")
    db.commit()
    return read_settings(db)


@router.get("/audit")
def audit_log(db: Db, page: int = 1) -> list[dict]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).offset((max(page, 1) - 1) * 100).limit(100))
    return [{"id": r.id, "actor": r.actor_email, "action": r.action, "target": r.target, "at": r.created_at}
            for r in rows]


@router.get("/emails")
def email_log(db: Db, page: int = 1) -> list[dict]:
    rows = db.scalars(select(EmailLog).order_by(EmailLog.id.desc()).offset((max(page, 1) - 1) * 100).limit(100))
    # The body is left out on purpose: before sending it can contain a one-time link.
    return [{"id": r.id, "recipient": r.recipient, "kind": r.kind, "subject": r.subject, "status": r.status,
             "error": r.error, "created_at": r.created_at, "sent_at": r.sent_at} for r in rows]
