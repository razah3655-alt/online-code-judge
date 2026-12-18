"""The seed on an empty database, with every reference solution going through the real sandbox."""
from collections import Counter

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.db import Base
from app.languages import LANGUAGES
from app.models import AiReview, Enrolment, Problem, Submission, Test, User
from app.seed import seed_demo, seed_essentials
from tests.conftest import run_jobs


def counts(db) -> dict[str, int]:
    return {table.name: db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables}


def test_seed_creates_everything_and_twice_changes_nothing(db):
    seed_essentials(db)
    assert counts(db)["users"] == 1  # the essentials can be seeded alone
    seed_demo(db, wait=lambda _: run_jobs("judge", "ai"))

    assert Counter(db.scalars(select(User.role))) == {"admin": 1, "teacher": 2, "student": 10}
    problems = db.scalars(select(Problem)).all()
    assert len(problems) == 10
    for problem in problems:
        assert sum(c.is_public for c in problem.cases) >= 2 and sum(not c.is_public for c in problem.cases) >= 8
        assert set(problem.starter_code) == set(LANGUAGES) and problem.reference_code
        assert (problem.reference_status, problem.status) == ("passed", "published"), problem.reference_report
    assert [p.title for p in problems if p.stop_on_first_failure] == ["Prime Check"]  # for the demo, see seed_data
    test = db.scalar(select(Test))
    assert test.access_code and db.scalar(select(func.count(Enrolment.id)).where(Enrolment.test_id == test.id)) == 10

    verdicts = Counter(db.scalars(select(Submission.verdict)))
    assert {"Accepted", "Wrong Answer", "Compilation Error", "Runtime Error", "Time Limit Exceeded",
            "Output Limit Exceeded"} <= set(verdicts)

    before = counts(db)
    seed_essentials(db)
    seed_demo(db, wait=lambda _: run_jobs("judge", "ai"))
    assert counts(db) == before


def test_seed_refuses_public_passwords_in_production(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    with pytest.raises(SystemExit):
        seed_essentials(db)
    with pytest.raises(SystemExit):
        seed_demo(db)
    monkeypatch.setattr(get_settings(), "admin_password", "")
    with pytest.raises(SystemExit):
        seed_essentials(db)
    assert counts(db)["users"] == 0
