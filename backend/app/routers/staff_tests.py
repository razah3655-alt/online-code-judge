"""Tests of a judge, and the submissions made in them."""
import csv
import io
import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, Field, model_validator
from sqlalchemy import exists, func, select
from sqlalchemy.orm import joinedload

from app.access import CurrentUser, Db
from app.models import AiReview, Draft, Enrolment, Problem, Submission, Test, TestProblem, User, now
from app.schemas import Body, Email, Language, Line, Text
from app.security import hash_password
from app.services import audit, mailer, queue, timing
from app.services.results import effective_score, enrolment_results

router = APIRouter(prefix="/api/staff")
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # without letters that look alike


class TestBody(Body):
    title: Line
    description: Text = ""
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    duration_minutes: int = Field(ge=1, le=1440)
    access_code: str = Field(default="", pattern=r"^[A-Za-z0-9-]{0,20}$")  # empty: one is generated
    password: str | None = Field(default=None, max_length=100)  # None keeps the current one, "" removes it
    languages: list[Language] = Field(min_length=1)
    max_submissions: int = Field(default=20, ge=1, le=200)
    score_mode: Literal["partial", "all"] = "partial"
    count_mode: Literal["best", "last"] = "best"
    wrong_penalty: float = Field(default=0, ge=0, le=1000)
    show_ai_feedback: bool = True
    problem_ids: list[int] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def check(self):
        if self.closes_at <= self.opens_at:
            raise ValueError("the closing time must be after the opening time")
        if len(set(self.problem_ids)) != len(self.problem_ids):
            raise ValueError("a problem can be used only once in a test")
        return self


class AssignBody(Body):
    emails: list[Email] = Field(min_length=1, max_length=1000)


class ReviewBody(Body):
    override_score: float | None = Field(ge=0)
    feedback: Text = ""
    reviewed: bool = True


def owned_test(db: Db, user: User, test_id: int, lock: bool = False) -> Test:
    test = db.get(Test, test_id, with_for_update=lock)
    if test is None or (user.role != "admin" and test.owner_id != user.id):
        raise HTTPException(404, "Test not found")
    return test


def owned_submission(db: Db, user: User, submission_id: int, lock: bool = False) -> Submission:
    submission = db.get(Submission, submission_id, with_for_update=lock)
    if submission is None or submission.kind != "submit" or (
        user.role != "admin" and submission.enrolment.test.owner_id != user.id
    ):
        raise HTTPException(404, "Submission not found")
    return submission


def describe(db: Db, test: Test) -> dict:
    enrolments = db.scalars(select(Enrolment).where(Enrolment.test_id == test.id)
                            .options(joinedload(Enrolment.student)).order_by(Enrolment.id)).all()
    return {
        "id": test.id, "title": test.title, "description": test.description, "opens_at": test.opens_at,
        "closes_at": test.closes_at, "duration_minutes": test.duration_minutes, "access_code": test.access_code,
        "has_password": test.password_hash is not None, "languages": test.languages,
        "max_submissions": test.max_submissions, "score_mode": test.score_mode, "count_mode": test.count_mode,
        "wrong_penalty": test.wrong_penalty, "show_ai_feedback": test.show_ai_feedback,
        "results_released_at": test.results_released_at,
        "status": timing.test_status(test.opens_at, test.closes_at, now()),
        "problem_ids": [p.problem_id for p in test.problems],
        "problems": [{"id": p.problem_id, "title": p.problem.title, "marks": p.problem.marks} for p in test.problems],
        "students": [{"enrolment_id": e.id, "name": e.student.name, "email": e.student.email,
                      "started_at": e.started_at, "ends_at": e.ends_at} for e in enrolments],
    }


def apply(db: Db, user: User, test: Test, body: TestBody) -> None:
    code = body.access_code.upper() or test.access_code or "".join(secrets.choice(CODE_LETTERS) for _ in range(8))
    if db.scalar(select(Test.id).where(Test.access_code == code, Test.id != test.id)):
        raise HTTPException(409, "This access code is already used by another test")
    current = {p.problem_id for p in test.problems}
    for problem_id in body.problem_ids:
        problem = db.get(Problem, problem_id)
        if problem is None or problem.owner_id != user.id:
            raise HTTPException(404, "Problem not found")
        if problem.status != "published" and problem_id not in current:
            raise HTTPException(409, f"\"{problem.title}\" must be published before it can be used in a test")
    removed = current - set(body.problem_ids)
    if removed and db.scalar(select(exists().where(
            Submission.enrolment_id == Enrolment.id, Enrolment.test_id == test.id, Submission.problem_id.in_(removed)))):
        raise HTTPException(409, "A problem with submissions cannot be removed from the test")
    for name in ("title", "description", "opens_at", "closes_at", "duration_minutes", "languages", "max_submissions",
                 "score_mode", "count_mode", "wrong_penalty", "show_ai_feedback"):
        setattr(test, name, getattr(body, name))
    test.access_code = code
    if body.password is not None:
        test.password_hash = hash_password(body.password) if body.password else None
    existing = {p.problem_id: p for p in test.problems}
    test.problems = [existing.get(i) or TestProblem(problem_id=i, position=0) for i in body.problem_ids]
    for position, item in enumerate(test.problems, start=1):
        item.position = position


@router.get("/tests")
def list_tests(db: Db, user: CurrentUser) -> list[dict]:
    query = select(Test).order_by(Test.id.desc())
    if user.role != "admin":
        query = query.where(Test.owner_id == user.id)
    counts = dict(db.execute(select(Enrolment.test_id, func.count()).group_by(Enrolment.test_id)).all())
    return [{
        "id": t.id, "title": t.title, "opens_at": t.opens_at, "closes_at": t.closes_at, "access_code": t.access_code,
        "status": timing.test_status(t.opens_at, t.closes_at, now()), "problems": len(t.problems),
        "students": counts.get(t.id, 0), "results_released_at": t.results_released_at,
    } for t in db.scalars(query)]


@router.post("/tests", status_code=201)
def create_test(db: Db, user: CurrentUser, body: TestBody) -> dict:
    test = Test(owner_id=user.id, access_code="")
    with db.no_autoflush:
        apply(db, user, test, body)
    db.add(test)
    db.commit()
    return describe(db, test)


@router.get("/tests/{test_id}")
def read_test(db: Db, user: CurrentUser, test_id: int) -> dict:
    return describe(db, owned_test(db, user, test_id))


@router.put("/tests/{test_id}")
def edit_test(db: Db, user: CurrentUser, test_id: int, body: TestBody) -> dict:
    test = owned_test(db, user, test_id, lock=True)
    if test.results_released_at:
        raise HTTPException(409, "The results are released, so the test can no longer be changed")
    apply(db, user, test, body)
    # Attempts that are still running follow the new times. Finished ones stay finished.
    for enrolment in db.scalars(select(Enrolment).where(
            Enrolment.test_id == test.id, Enrolment.started_at.is_not(None), Enrolment.finished_at.is_(None))):
        enrolment.ends_at = timing.end_of_attempt(enrolment.started_at, test.duration_minutes, test.closes_at)
    db.commit()
    return describe(db, test)


@router.delete("/tests/{test_id}")
def delete_test(db: Db, user: CurrentUser, test_id: int) -> dict:
    test = owned_test(db, user, test_id, lock=True)
    if db.scalar(select(exists().where(Enrolment.test_id == test.id, Enrolment.started_at.is_not(None)))):
        raise HTTPException(409, "Students have already started this test")
    db.delete(test)
    audit.record(db, user, "deleted test", test.title)
    db.commit()
    return {"ok": True}


@router.get("/students")
def list_students(db: Db) -> list[dict]:
    users = db.scalars(select(User).where(User.role == "student", User.is_active).order_by(User.name, User.id))
    return [{"name": u.name, "email": u.email} for u in users]


@router.post("/tests/{test_id}/students")
def assign_students(db: Db, user: CurrentUser, test_id: int, body: AssignBody) -> dict:
    test = owned_test(db, user, test_id, lock=True)
    enrolled = set(db.scalars(select(Enrolment.student_id).where(Enrolment.test_id == test.id)))
    unknown, added = [], 0
    for email in dict.fromkeys(body.emails):
        student = db.scalar(select(User).where(User.email == email, User.role == "student", User.is_active))
        if student is None:
            unknown.append(email)
        elif student.id not in enrolled:
            db.add(Enrolment(test_id=test.id, student_id=student.id))
            mailer.send_test_assigned(db, student, test)
            added += 1
    db.commit()
    return {"added": added, "unknown": unknown}


@router.post("/tests/{test_id}/close")
def close_test(db: Db, user: CurrentUser, test_id: int) -> dict:
    """End the test now. The worker then submits the saved work of everyone who was still busy."""
    test = owned_test(db, user, test_id, lock=True)
    moment = now()
    if test.opens_at >= moment:
        raise HTTPException(409, "The test has not opened yet")
    if test.closes_at > moment:
        test.closes_at = moment
        for enrolment in db.scalars(select(Enrolment).where(Enrolment.test_id == test.id, Enrolment.ends_at > moment)):
            enrolment.ends_at = moment
        audit.record(db, user, "closed test", test.title)
    db.commit()
    return describe(db, test)


@router.post("/tests/{test_id}/release")
def release_results(db: Db, user: CurrentUser, test_id: int) -> dict:
    test = owned_test(db, user, test_id, lock=True)
    if test.results_released_at:
        raise HTTPException(409, "The results are already released")
    if test.closes_at > now():
        raise HTTPException(409, "Close the test before releasing the results")
    unfinished = exists().where(Enrolment.test_id == test.id, Enrolment.started_at.is_not(None),
                                Enrolment.finished_at.is_(None))
    judging = exists().where(Submission.enrolment_id == Enrolment.id, Enrolment.test_id == test.id,
                             Submission.status != "finished")
    reviewing = exists().where(AiReview.submission_id == Submission.id, AiReview.status == "pending",
                               Submission.enrolment_id == Enrolment.id, Enrolment.test_id == test.id)
    if db.scalar(select(unfinished | judging | reviewing)):
        raise HTTPException(409, "Some submissions are still being judged. Please try again in a moment.")
    test.results_released_at = now()
    for enrolment in db.scalars(select(Enrolment).where(
            Enrolment.test_id == test.id, Enrolment.started_at.is_not(None)).options(joinedload(Enrolment.student))):
        mailer.send_results_released(db, enrolment.student, test)
    audit.record(db, user, "released results", test.title)
    db.commit()
    return describe(db, test)


def standings(db: Db, test: Test) -> list[dict]:
    rows = []
    for enrolment in db.scalars(select(Enrolment).where(Enrolment.test_id == test.id)
                                .options(joinedload(Enrolment.student))):
        rows.append({"enrolment_id": enrolment.id, "name": enrolment.student.name, "email": enrolment.student.email,
                     "started_at": enrolment.started_at, "finished_at": enrolment.finished_at,
                     **enrolment_results(db, enrolment)})
    return sorted(rows, key=lambda row: (-row["total"], row["name"]))


@router.get("/tests/{test_id}/results")
def read_results(db: Db, user: CurrentUser, test_id: int) -> list[dict]:
    return standings(db, owned_test(db, user, test_id))


@router.get("/tests/{test_id}/results.csv")
def export_results(db: Db, user: CurrentUser, test_id: int) -> Response:
    test = owned_test(db, user, test_id)

    def safe(text: str) -> str:  # a spreadsheet would run a cell that starts with = as a formula
        return "'" + text if text[:1] in "=+-@" else text

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["name", "email", *[safe(p.problem.title) for p in test.problems], "total"])
    for row in standings(db, test):
        writer.writerow([safe(row["name"]), safe(row["email"]), *[p["score"] for p in row["problems"]], row["total"]])
    return Response(output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="results-{test.id}.csv"'})


@router.get("/tests/{test_id}/drafts/{enrolment_id}")
def read_drafts(db: Db, user: CurrentUser, test_id: int, enrolment_id: int) -> list[dict]:
    """Saved work that the student has not submitted (yet)."""
    test = owned_test(db, user, test_id)
    drafts = db.execute(
        select(Draft, Problem.title).join(Problem, Problem.id == Draft.problem_id)
        .join(Enrolment, Enrolment.id == Draft.enrolment_id)
        .where(Enrolment.id == enrolment_id, Enrolment.test_id == test.id).order_by(Draft.problem_id, Draft.language)
    )
    return [{"problem": title, "language": d.language, "code": d.code, "updated_at": d.updated_at}
            for d, title in drafts]


def submission_row(submission: Submission) -> dict:
    return {
        "id": submission.id, "student": submission.enrolment.student.name,
        "email": submission.enrolment.student.email, "problem": submission.problem.title,
        "problem_id": submission.problem_id, "test": submission.enrolment.test.title,
        "test_id": submission.enrolment.test_id, "language": submission.language, "status": submission.status,
        "verdict": submission.verdict, "passed": submission.passed, "total": submission.total,
        "score": effective_score(submission) if submission.status == "finished" else None,
        "marks": submission.problem.marks, "overridden": submission.override_score is not None,
        "flagged": bool(submission.flag_reasons) and not submission.reviewed,
        "created_at": submission.created_at, "is_auto": submission.is_auto,
    }


@router.get("/submissions")
def list_submissions(db: Db, user: CurrentUser, test_id: int | None = None, problem_id: int | None = None,
                     flagged: bool = False, page: int = 1) -> dict:
    query = select(Submission).join(Enrolment).join(Test).where(Submission.kind == "submit")
    if user.role != "admin":
        query = query.where(Test.owner_id == user.id)
    if test_id is not None:
        query = query.where(Test.id == test_id)
    if problem_id is not None:
        query = query.where(Submission.problem_id == problem_id)
    if flagged:
        query = query.where(func.json_array_length(Submission.flag_reasons) > 0, Submission.reviewed.is_(False))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.options(joinedload(Submission.enrolment).joinedload(Enrolment.student),
                                    joinedload(Submission.problem))
                      .order_by(Submission.id.desc()).offset((max(page, 1) - 1) * 50).limit(50))
    return {"total": total, "submissions": [submission_row(s) for s in rows]}


@router.get("/submissions/{submission_id}")
def read_submission(db: Db, user: CurrentUser, submission_id: int) -> dict:
    """Staff see everything, including the hidden test cases."""
    submission = owned_submission(db, user, submission_id)
    cases = {c.id: c for c in submission.problem.cases}
    results = []
    for r in submission.results:
        case = cases.get(r.test_case_id)
        results.append({
            "number": r.position, "hidden": not r.is_public, "verdict": r.verdict, "time_ms": r.time_ms,
            "memory_kb": r.memory_kb, "stdout": r.stdout, "stderr": r.stderr,
            "input": case.input[:20_000] if case else None,
            "expected_output": case.expected_output[:20_000] if case else None,
        })
    review = submission.ai_review
    return {
        **submission_row(submission), "code": submission.code, "compile_output": submission.compile_output,
        "time_ms": submission.time_ms, "memory_kb": submission.memory_kb, "results": results,
        "exec_fraction": submission.exec_fraction, "automatic_score": submission.score,
        "override_score": submission.override_score, "feedback": submission.feedback,
        "flag_reasons": submission.flag_reasons, "reviewed": submission.reviewed,
        "ai_weight": submission.problem.ai_weight,
        "ai": {"status": review.status, "source": review.source, "result": review.result, "model": review.model,
               "prompt_version": review.prompt_version, "raw_response": review.raw_response,
               "error": review.error} if review else None,
    }


@router.post("/submissions/{submission_id}/rejudge", status_code=202)
def rejudge(db: Db, user: CurrentUser, submission_id: int) -> dict:
    submission = owned_submission(db, user, submission_id, lock=True)
    if submission.status != "finished":
        raise HTTPException(409, "This submission is already being judged")
    submission.status = "queued"
    queue.enqueue(db, "judge", "judge_submission", submission.id)
    audit.record(db, user, "rejudged submission", f"#{submission.id}")
    db.commit()
    return {"ok": True}


@router.put("/submissions/{submission_id}/review")
def review(db: Db, user: CurrentUser, submission_id: int, body: ReviewBody) -> dict:
    """Override the mark (null goes back to the automatic one), write feedback and clear the flag."""
    submission = owned_submission(db, user, submission_id, lock=True)
    if body.override_score is not None and body.override_score > submission.problem.marks:
        raise HTTPException(422, f"The highest mark for this problem is {submission.problem.marks:g}")
    if body.override_score != submission.override_score:
        audit.record(db, user, "overrode mark",
                     f"#{submission.id}: {submission.override_score} to {body.override_score}")
    submission.override_score = body.override_score
    submission.feedback, submission.reviewed = body.feedback, body.reviewed
    db.commit()
    return read_submission(db, user, submission_id)
