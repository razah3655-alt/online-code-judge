"""Database tables. All times are stored in UTC and come from the server clock."""
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


TS = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)  # always stored in lower case
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10))  # admin, teacher, student
    password_hash: Mapped[str | None] = mapped_column(String(200))  # empty until an invitation is accepted
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(TS)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class LoginSession(Base):
    """Only the hash of the cookie is stored, so a database leak does not give away live sessions."""
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(TS)


class EmailToken(Base):
    """One-time link sent by email: verify, reset or invite."""
    __tablename__ = "email_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(10))
    expires_at: Mapped[datetime] = mapped_column(TS)
    used_at: Mapped[datetime | None] = mapped_column(TS)


class PlatformSetting(Base):
    __tablename__ = "platform_settings"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_email: Mapped[str] = mapped_column(String(254), default="")
    action: Mapped[str] = mapped_column(String(60))
    target: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=now, index=True)


class EmailLog(Base):
    __tablename__ = "email_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(254))
    kind: Mapped[str] = mapped_column(String(30))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)  # cleared after sending because it can contain a one-time link
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued, sent, failed
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    sent_at: Mapped[datetime | None] = mapped_column(TS)


class Job(Base):
    """Durable queue. Redis only carries job ids, so nothing is lost if Redis or a worker restarts."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    lane: Mapped[str] = mapped_column(String(10))  # judge, ai, mail
    kind: Mapped[str] = mapped_column(String(30))
    ref_id: Mapped[int] = mapped_column(Integer)  # id of the submission, problem or email
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued, running, done, failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    run_after: Mapped[datetime] = mapped_column(TS, default=now)
    heartbeat_at: Mapped[datetime | None] = mapped_column(TS)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(TS)
    __table_args__ = (Index("ix_jobs_status", "status", "lane"),)


class Problem(Base):
    __tablename__ = "problems"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    statement: Mapped[str] = mapped_column(Text, default="")  # Markdown
    input_format: Mapped[str] = mapped_column(Text, default="")
    output_format: Mapped[str] = mapped_column(Text, default="")
    constraints: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[str] = mapped_column(String(10), default="easy")
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=256)
    marks: Mapped[float] = mapped_column(Float, default=10)
    starter_code: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft, published, archived
    compare_mode: Mapped[str] = mapped_column(String(20), default="trailing")  # exact, trailing, token, float
    float_tolerance: Mapped[float] = mapped_column(Float, default=1e-6)
    public_cases_count: Mapped[bool] = mapped_column(Boolean, default=False)
    stop_on_first_failure: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_weight: Mapped[int] = mapped_column(Integer, default=20)  # percent; the test cases get the rest
    marking_notes: Mapped[str] = mapped_column(Text, default="")
    reference_language: Mapped[str] = mapped_column(String(10), default="python")
    reference_code: Mapped[str] = mapped_column(Text, default="")
    # Any change that affects judging sets this back to "none", and publishing needs "passed".
    reference_status: Mapped[str] = mapped_column(String(10), default="none")  # none, running, passed, failed
    reference_report: Mapped[Any] = mapped_column(JSON, default=dict)
    proposal_status: Mapped[str] = mapped_column(String(10), default="none")  # none, running, done, failed
    proposal_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    cases: Mapped[list["TestCase"]] = relationship(
        order_by="TestCase.position", cascade="all, delete-orphan", back_populates="problem"
    )


class TestCase(Base):
    __test__ = False  # tells pytest this is not a test class
    __tablename__ = "test_cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    input: Mapped[str] = mapped_column(Text, default="")
    expected_output: Mapped[str] = mapped_column(Text, default="")
    weight: Mapped[float] = mapped_column(Float, default=1)
    problem: Mapped[Problem] = relationship(back_populates="cases")


class CaseProposal(Base):
    """Test input suggested by the AI. It becomes a test case only when a teacher approves it."""
    __tablename__ = "case_proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), index=True)
    input: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str | None] = mapped_column(Text)  # produced by the reference solution only
    error: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending, approved, rejected
    model: Mapped[str] = mapped_column(String(100), default="")
    prompt_version: Mapped[str] = mapped_column(String(20), default="")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Test(Base):
    __test__ = False
    __tablename__ = "tests"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default="")
    opens_at: Mapped[datetime] = mapped_column(TS)
    closes_at: Mapped[datetime] = mapped_column(TS)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    access_code: Mapped[str] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(200))
    languages: Mapped[list[str]] = mapped_column(JSON)
    max_submissions: Mapped[int] = mapped_column(Integer, default=20)  # per problem
    score_mode: Mapped[str] = mapped_column(String(10), default="partial")  # partial, all
    count_mode: Mapped[str] = mapped_column(String(10), default="best")  # best, last
    wrong_penalty: Mapped[float] = mapped_column(Float, default=0)  # marks taken off per wrong attempt
    show_ai_feedback: Mapped[bool] = mapped_column(Boolean, default=True)
    results_released_at: Mapped[datetime | None] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    problems: Mapped[list["TestProblem"]] = relationship(
        order_by="TestProblem.position", cascade="all, delete-orphan"
    )


class TestProblem(Base):
    __test__ = False
    __tablename__ = "test_problems"
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"), primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    problem: Mapped[Problem] = relationship()


class Enrolment(Base):
    """A student in a test. The timer starts when started_at is set, on the server."""
    __tablename__ = "enrolments"
    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    started_at: Mapped[datetime | None] = mapped_column(TS)
    ends_at: Mapped[datetime | None] = mapped_column(TS)
    finished_at: Mapped[datetime | None] = mapped_column(TS)  # set once saved work has been auto-submitted
    test: Mapped[Test] = relationship()
    student: Mapped[User] = relationship()
    __table_args__ = (UniqueConstraint("test_id", "student_id"),)


class Draft(Base):
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(primary_key=True)
    enrolment_id: Mapped[int] = mapped_column(ForeignKey("enrolments.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(10))
    code: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now)
    __table_args__ = (UniqueConstraint("enrolment_id", "problem_id", "language"),)


class Submission(Base):
    """One click on Run (public cases only) or Submit (all cases)."""
    __tablename__ = "submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    enrolment_id: Mapped[int] = mapped_column(ForeignKey("enrolments.id", ondelete="CASCADE"), index=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # run, submit
    language: Mapped[str] = mapped_column(String(10))
    code: Mapped[str] = mapped_column(Text)
    custom_input: Mapped[str | None] = mapped_column(Text)  # only for Run
    is_auto: Mapped[bool] = mapped_column(Boolean, default=False)  # submitted by the server at time-up
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued, running, finished
    verdict: Mapped[str | None] = mapped_column(String(30))
    passed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    time_ms: Mapped[int | None] = mapped_column(Integer)
    memory_kb: Mapped[int | None] = mapped_column(Integer)
    compile_output: Mapped[str] = mapped_column(Text, default="")
    exec_fraction: Mapped[float | None] = mapped_column(Float)  # 0..1 from the test cases
    score: Mapped[float | None] = mapped_column(Float)  # marks after combining with the AI judge
    override_score: Mapped[float | None] = mapped_column(Float)
    feedback: Mapped[str] = mapped_column(Text, default="")
    flag_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(TS)

    enrolment: Mapped[Enrolment] = relationship()
    problem: Mapped[Problem] = relationship()
    results: Mapped[list["CaseResult"]] = relationship(
        order_by="CaseResult.position", cascade="all, delete-orphan"
    )
    ai_review: Mapped["AiReview | None"] = relationship(cascade="all, delete-orphan", uselist=False)


class CaseResult(Base):
    __tablename__ = "case_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    test_case_id: Mapped[int | None] = mapped_column(ForeignKey("test_cases.id", ondelete="SET NULL"))
    position: Mapped[int] = mapped_column(Integer)  # 0 is the student's own custom input
    is_public: Mapped[bool] = mapped_column(Boolean)
    verdict: Mapped[str] = mapped_column(String(30))
    time_ms: Mapped[int] = mapped_column(Integer, default=0)
    memory_kb: Mapped[int] = mapped_column(Integer, default=0)
    stdout: Mapped[str] = mapped_column(Text, default="")  # staff only when is_public is false
    stderr: Mapped[str] = mapped_column(Text, default="")  # staff only when is_public is false


class AiReview(Base):
    __tablename__ = "ai_reviews"
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(15), default="pending")  # pending, done, unavailable, off
    # Who answered: "model" (a real AI), "mock" (rule-based, no AI), or "mock_fallback" (the real model failed, the
    # mock's answer is shown to the judge but does not count). Empty while pending or off.
    source: Mapped[str] = mapped_column(String(15), default="")
    result: Mapped[Any] = mapped_column(JSON, default=None, nullable=True)
    model: Mapped[str] = mapped_column(String(100), default="")
    prompt_version: Mapped[str] = mapped_column(String(20), default="")
    raw_response: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)
