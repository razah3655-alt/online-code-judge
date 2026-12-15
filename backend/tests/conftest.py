"""Shared test setup. Tests use their own database and Redis index, so the demo data is never touched."""
import os

os.environ["POSTGRES_DB"] = "judge_test"
os.environ["REDIS_URL"] = os.environ["REDIS_URL"].rsplit("/", 1)[0] + "/1"
os.environ["LLM_PROVIDER"] = "mock"  # tests never call a real AI provider
os.environ["APP_ENV"] = "development"

import subprocess  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from app import worker  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Job, User, now  # noqa: E402
from app.redis_client import client as redis_client  # noqa: E402
from app.security import hash_password  # noqa: E402

PASSWORD = "Correct-horse-42"
PASSWORD_HASH = hash_password(PASSWORD)


def recreate_database(name: str) -> None:
    settings = get_settings()
    with psycopg.connect(host=settings.postgres_host, user=settings.postgres_user,
                         password=settings.postgres_password, dbname="postgres", autocommit=True) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        connection.execute(f'CREATE DATABASE "{name}"')
    subprocess.run(["alembic", "upgrade", "head"], check=True, cwd="/srv/backend",
                   env={**os.environ, "POSTGRES_DB": name})


@pytest.fixture(scope="session", autouse=True)
def database():
    recreate_database("judge_test")


@pytest.fixture(autouse=True)
def clean(database):
    """Every test starts with empty tables and an empty queue."""
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    redis_client.flushdb()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def new_client() -> TestClient:
    return TestClient(app, headers={"X-Requested-With": "judge"}, raise_server_exceptions=False)


@pytest.fixture
def anonymous() -> TestClient:
    return new_client()


def make_user(db, role: str, email: str | None = None, **values) -> User:
    user = User(email=email or f"{role}@example.com", name=f"{role.title()} Person", role=role,
                password_hash=PASSWORD_HASH, email_verified_at=now())
    for key, value in values.items():
        setattr(user, key, value)
    db.add(user)
    db.commit()
    return user


def login(email: str, admin: bool = False) -> TestClient:
    client = new_client()
    response = client.post("/api/auth/admin-login" if admin else "/api/auth/login",
                           json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return client


@pytest.fixture
def admin(db):
    return login(make_user(db, "admin").email, admin=True)


@pytest.fixture
def teacher(db):
    return login(make_user(db, "teacher").email)


@pytest.fixture
def student(db):
    return login(make_user(db, "student").email)


class FakeMail:
    """Stands in for smtplib.SMTP and keeps the messages."""
    messages: list = []
    broken = False

    def __init__(self, *args, **kwargs):
        if FakeMail.broken:
            raise ConnectionRefusedError("mail server is down")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def send_message(self, message):
        FakeMail.messages.append(message)


@pytest.fixture(autouse=True)
def mail(monkeypatch):
    FakeMail.messages, FakeMail.broken = [], False
    monkeypatch.setattr("app.services.mailer.smtplib.SMTP", FakeMail)
    return FakeMail


def run_jobs(*lanes: str) -> None:
    """Do the waiting jobs now, in this process, with the same code the worker uses."""
    for _ in range(200):
        with SessionLocal() as db:
            query = select(Job.id).where(Job.status == "queued").order_by(Job.id)
            if lanes:
                query = query.where(Job.lane.in_(lanes))
            job_id = db.scalar(query)
            if job_id is None:
                return
            db.execute(text("UPDATE jobs SET run_after = now() - interval '1 second' WHERE id = :id"), {"id": job_id})
            db.commit()
        worker.run_job(job_id)
    raise AssertionError("jobs never finished")
