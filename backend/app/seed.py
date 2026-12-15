"""Fill the database. Safe to run again: everything is looked up before it is created.

    python -m app.seed          admin account and platform settings only
    python -m app.seed --demo   also judges, students, problems, a ready test and sample submissions
"""
import sys
import time
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import DEMO_PREFIX, get_settings
from app.db import SessionLocal
from app.languages import LANGUAGES
from app.models import Enrolment, Job, PlatformSetting, Problem, Submission, Test, TestCase, TestProblem, User, now
from app.security import hash_password
from app.seed_data import PROBLEMS, SAMPLE_SUBMISSIONS, TEST_PROBLEMS
from app.services import mailer, reference
from app.services.attempts import create_submission
from app.services.platform import DEFAULTS
from app.services.timing import end_of_attempt

DEMO_CODE = "DEMO2026"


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


def starter_code() -> dict[str, str]:
    return {language: details["starter"] for language, details in LANGUAGES.items()}


def ensure_problem(db: Session, owner: User, data: dict) -> Problem:
    problem = db.scalar(select(Problem).where(Problem.owner_id == owner.id, Problem.title == data["title"]))
    if problem is None:
        fields = {key: value for key, value in data.items() if key not in ("solve", "public", "hidden")}
        problem = Problem(owner_id=owner.id, starter_code=starter_code(), **fields)
        inputs = [(True, text) for text in data["public"]] + [(False, text) for text in data["hidden"]]
        problem.cases = [TestCase(position=number, is_public=public, input=text, expected_output=data["solve"](text) + "\n")
                         for number, (public, text) in enumerate(inputs, start=1)]
        db.add(problem)
        db.flush()
    if problem.status == "draft" and problem.reference_status in ("none", "failed"):
        reference.start_check(db, problem)
    return problem


def ensure_test(db: Session, owner: User, problems: list[Problem], students: list[User]) -> Test:
    test = db.scalar(select(Test).where(Test.access_code == DEMO_CODE))
    if test is None:
        test = Test(
            owner_id=owner.id, title="Programming Basics: Demo Test", access_code=DEMO_CODE,
            description="Six problems. Run your code on the examples first, then submit it.",
            opens_at=now() - timedelta(hours=1), closes_at=now() + timedelta(days=365), duration_minutes=90,
            languages=list(LANGUAGES), max_submissions=20,
        )
        test.problems = [TestProblem(problem_id=p.id, position=i) for i, p in enumerate(problems, start=1)]
        db.add(test)
        db.flush()
    enrolled = set(db.scalars(select(Enrolment.student_id).where(Enrolment.test_id == test.id)))
    for student in students:
        if student.id not in enrolled:
            db.add(Enrolment(test_id=test.id, student_id=student.id))
            mailer.send_test_assigned(db, student, test)
    db.flush()
    return test


def ensure_samples(db: Session, test: Test, students: list[User], problems: dict[str, Problem]) -> None:
    for number in sorted({row[0] for row in SAMPLE_SUBMISSIONS}):
        student = students[number - 1]
        enrolment = db.scalar(select(Enrolment).where(Enrolment.test_id == test.id, Enrolment.student_id == student.id))
        if enrolment.started_at is not None:
            continue  # seeded before, or this student has really started
        enrolment.started_at = now()
        enrolment.ends_at = end_of_attempt(enrolment.started_at, test.duration_minutes, test.closes_at)
        for owner, title, language, code in SAMPLE_SUBMISSIONS:
            if owner == number:
                create_submission(db, enrolment, problems[title].id, language, code)


def wait_for_worker(db: Session) -> None:
    """The real worker and sandbox do the judging, so the demo data shows real verdicts."""
    waiting = select(func.count()).where(Job.lane.in_(("judge", "ai")), Job.status.in_(("queued", "running")))
    deadline = time.monotonic() + 900
    while (left := db.scalar(waiting)) > 0:
        db.rollback()
        if time.monotonic() > deadline:
            raise SystemExit("The worker did not finish in time. Check 'docker compose ps' and run the seed again.")
        print(f"  waiting for the judge, {left} jobs left", flush=True)
        time.sleep(3)
    db.rollback()


def seed_demo(db: Session, wait=wait_for_worker) -> None:
    password = get_settings().demo_password
    if not password:
        raise SystemExit("Set DEMO_PASSWORD before seeding demo accounts.")
    if get_settings().app_env == "production" and password.startswith(DEMO_PREFIX):
        raise SystemExit("DEMO_PASSWORD still has the public demo value. Do not seed demo data in production.")
    judges = [ensure_user(db, f"judge{i}@example.com", f"Judge {i}", "teacher", password) for i in (1, 2)]
    students = [ensure_user(db, f"student{i}@example.com", f"Student {i}", "student", password) for i in range(1, 11)]
    print("Checking every reference solution in the real sandbox")
    problems = {data["title"]: ensure_problem(db, judges[0], data) for data in PROBLEMS}
    db.commit()
    wait(db)
    for problem in problems.values():
        db.refresh(problem)
        if problem.status == "draft":
            if reasons := reference.publish_blockers(problem):
                raise SystemExit(f"{problem.title} cannot be published: {' '.join(reasons)}")
            problem.status = "published"
    test = ensure_test(db, judges[0], [problems[title] for title in TEST_PROBLEMS], students)
    db.commit()
    print("Judging the sample submissions")
    ensure_samples(db, test, students, problems)
    db.commit()
    wait(db)


def print_counts(db: Session) -> None:
    parts = [f"{db.scalar(select(func.count()).where(User.role == role))} {name}"
             for role, name in (("admin", "admins"), ("teacher", "judges"), ("student", "students"))]
    parts += [f"{db.scalar(select(func.count()).select_from(table))} {name}" for table, name in
              ((Problem, "problems"), (TestCase, "test cases"), (Test, "tests"), (Submission, "submissions"))]
    print("Database now has: " + ", ".join(parts))


def main() -> None:
    with SessionLocal() as db:
        seed_essentials(db)
        if "--demo" in sys.argv[1:]:
            seed_demo(db)
            print(f"Demo test access code: {DEMO_CODE}")
        print_counts(db)


if __name__ == "__main__":
    main()
