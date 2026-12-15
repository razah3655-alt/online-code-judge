"""Everything a student can do. Problems and submissions leave this file only through services/student_view.py."""
from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.access import CurrentUser, Db
from app.languages import LANGUAGES
from app.models import Draft, Enrolment, Submission, Test, TestProblem, User, now
from app.redis_client import hit_limit
from app.schemas import Body, Code, Language
from app.security import check_password
from app.services import student_view, timing, verdicts
from app.services.attempts import create_submission
from app.services.platform import get_setting
from app.services.results import enrolment_results

router = APIRouter(prefix="/api/student")


class JoinBody(Body):
    access_code: str
    password: str = ""


class CodeBody(Body):
    language: Language
    code: Code


class RunBody(CodeBody):
    custom_input: Code | None = None


def own_enrolment(db: Db, user: User, test_id: int, lock: bool = False) -> Enrolment:
    query = select(Enrolment).where(Enrolment.test_id == test_id, Enrolment.student_id == user.id)
    enrolment = db.scalar(query.with_for_update() if lock else query)
    if enrolment is None:
        raise HTTPException(404, "Test not found")
    return enrolment


def working_enrolment(db: Db, user: User, test_id: int, problem_id: int, language: str) -> Enrolment:
    """The attempt, locked, if the student may still work on this problem in this language right now."""
    enrolment = own_enrolment(db, user, test_id, lock=True)
    if not timing.is_running(enrolment.started_at, enrolment.ends_at, now()):
        raise HTTPException(409, "Your time for this test is over, or you have not started it")
    if db.get(TestProblem, (test_id, problem_id)) is None:
        raise HTTPException(404, "Problem not found")
    if language not in usable_languages(db, enrolment.test):
        raise HTTPException(409, "This language is not allowed in this test")
    return enrolment


def usable_languages(db: Db, test: Test) -> list[str]:
    enabled = get_setting(db, "enabled_languages")
    return [language for language in LANGUAGES if language in test.languages and language in enabled]


def describe_test(enrolment: Enrolment) -> dict:
    test = enrolment.test
    return {
        "id": test.id, "title": test.title, "description": test.description, "opens_at": test.opens_at,
        "closes_at": test.closes_at, "duration_minutes": test.duration_minutes,
        "status": timing.test_status(test.opens_at, test.closes_at, now()), "problem_count": len(test.problems),
        "started_at": enrolment.started_at, "ends_at": enrolment.ends_at,
        "running": timing.is_running(enrolment.started_at, enrolment.ends_at, now()),
        "released": test.results_released_at is not None, "server_time": now(),
    }


@router.get("/tests")
def my_tests(db: Db, user: CurrentUser) -> list[dict]:
    enrolments = db.scalars(select(Enrolment).where(Enrolment.student_id == user.id).order_by(Enrolment.id.desc()))
    return [describe_test(e) for e in enrolments]


@router.post("/join")
def join(db: Db, user: CurrentUser, body: JoinBody) -> dict:
    if hit_limit(f"join:{user.id}", 20, 60):
        raise HTTPException(429, "Too many attempts. Please wait a minute.")
    test = db.scalar(select(Test).where(Test.access_code == body.access_code.strip().upper()))
    if test is None or (test.password_hash and not check_password(test.password_hash, body.password)):
        raise HTTPException(404, "Wrong access code or password")
    if timing.test_status(test.opens_at, test.closes_at, now()) == "closed":
        raise HTTPException(409, "This test is closed")
    # Locking the student makes two quick clicks wait for each other.
    db.get(User, user.id, with_for_update=True)
    enrolment = db.scalar(select(Enrolment).where(Enrolment.test_id == test.id, Enrolment.student_id == user.id))
    if enrolment is None:
        enrolment = Enrolment(test_id=test.id, student_id=user.id)
        db.add(enrolment)
    db.commit()
    return describe_test(enrolment)


@router.post("/tests/{test_id}/start")
def start(db: Db, user: CurrentUser, test_id: int) -> dict:
    enrolment = own_enrolment(db, user, test_id, lock=True)
    test = enrolment.test
    if enrolment.started_at is None:
        status = timing.test_status(test.opens_at, test.closes_at, now())
        if status != "open":
            raise HTTPException(409, "This test has not opened yet" if status == "upcoming" else "This test is closed")
        enrolment.started_at = now()
        enrolment.ends_at = timing.end_of_attempt(enrolment.started_at, test.duration_minutes, test.closes_at)
        db.commit()
    return describe_test(enrolment)


@router.get("/tests/{test_id}")
def open_test(db: Db, user: CurrentUser, test_id: int) -> dict:
    """The solve view. The problems are sent only after the student has started the timer."""
    enrolment = own_enrolment(db, user, test_id)
    data = describe_test(enrolment)
    if enrolment.started_at is None:
        return data
    test = enrolment.test
    languages = usable_languages(db, test)
    sent = db.execute(select(Submission.problem_id, Submission.verdict, func.count()).where(
        Submission.enrolment_id == enrolment.id, Submission.kind == "submit"
    ).group_by(Submission.problem_id, Submission.verdict)).all()
    drafts = db.scalars(select(Draft).where(Draft.enrolment_id == enrolment.id).order_by(Draft.updated_at))
    saved: dict[int, dict] = {}
    for draft in drafts:
        entry = saved.setdefault(draft.problem_id, {"code": {}, "language": None})
        entry["code"][draft.language], entry["language"] = draft.code, draft.language
    problems = []
    for item in test.problems:
        mine = {verdict: count for problem_id, verdict, count in sent if problem_id == item.problem_id}
        problems.append({
            **student_view.problem(item.problem, languages),
            "progress": "solved" if verdicts.ACCEPTED in mine else "attempted" if mine else "not attempted",
            "submissions_left": max(0, test.max_submissions - sum(mine.values()) + mine.get(verdicts.INTERNAL, 0)),
            "drafts": saved.get(item.problem_id, {}).get("code", {}),
            "last_language": saved.get(item.problem_id, {}).get("language"),
        })
    return {**data, "languages": {key: LANGUAGES[key]["label"] for key in languages}, "problems": problems}


@router.put("/tests/{test_id}/problems/{problem_id}/draft")
def save_draft(db: Db, user: CurrentUser, test_id: int, problem_id: int, body: CodeBody) -> dict:
    enrolment = working_enrolment(db, user, test_id, problem_id, body.language)
    draft = db.scalar(select(Draft).where(Draft.enrolment_id == enrolment.id, Draft.problem_id == problem_id,
                                          Draft.language == body.language))
    if draft is None:
        draft = Draft(enrolment_id=enrolment.id, problem_id=problem_id, language=body.language)
        db.add(draft)
    draft.code, draft.updated_at = body.code, now()
    db.commit()
    return {"saved_at": draft.updated_at}


def send(db: Db, user: User, test_id: int, problem_id: int, kind: str, body: CodeBody,
         custom_input: str | None = None) -> dict:
    enrolment = working_enrolment(db, user, test_id, problem_id, body.language)
    if not body.code.strip():
        raise HTTPException(422, "Write some code first")
    # The attempt is locked, so two quick clicks cannot both pass these checks.
    mine = select(func.count()).where(Submission.enrolment_id == enrolment.id, Submission.kind == kind,
                                      Submission.problem_id == problem_id)
    if db.scalar(mine.where(Submission.status != "finished")):
        raise HTTPException(409, "Please wait until your previous code has been judged")
    if kind == "submit":
        # Platform faults do not use up an attempt.
        used = db.scalar(mine.where(Submission.verdict.is_distinct_from(verdicts.INTERNAL)))
        if used >= enrolment.test.max_submissions:
            raise HTTPException(409, "You have used all submissions for this problem")
    elif hit_limit(f"run:{user.id}", get_setting(db, "runs_per_minute"), 60):
        raise HTTPException(429, "You are running code too often. Please wait a minute.")
    submission = create_submission(db, enrolment, problem_id, body.language, body.code,
                                   kind=kind, custom_input=custom_input)
    db.commit()
    return student_view.submission(submission)


@router.post("/tests/{test_id}/problems/{problem_id}/run", status_code=202)
def run_code(db: Db, user: CurrentUser, test_id: int, problem_id: int, body: RunBody) -> dict:
    """Public test cases and optional custom input only. It never changes the mark."""
    return send(db, user, test_id, problem_id, "run", body, body.custom_input)


@router.post("/tests/{test_id}/problems/{problem_id}/submit", status_code=202)
def submit_code(db: Db, user: CurrentUser, test_id: int, problem_id: int, body: CodeBody) -> dict:
    return send(db, user, test_id, problem_id, "submit", body)


@router.get("/submissions")
def history(db: Db, user: CurrentUser, test_id: int | None = None, problem_id: int | None = None) -> list[dict]:
    query = select(Submission).join(Enrolment).where(Enrolment.student_id == user.id, Submission.kind == "submit")
    if test_id is not None:
        query = query.where(Enrolment.test_id == test_id)
    if problem_id is not None:
        query = query.where(Submission.problem_id == problem_id)
    rows = db.scalars(query.options(joinedload(Submission.enrolment), joinedload(Submission.problem))
                      .order_by(Submission.id.desc()).limit(200))
    return [student_view.submission(s, detail=False) for s in rows]


@router.get("/submissions/{submission_id}")
def read_submission(db: Db, user: CurrentUser, submission_id: int) -> dict:
    """Also used for the live status: the page asks again until the status is finished."""
    submission = db.get(Submission, submission_id)
    if submission is None or submission.enrolment.student_id != user.id:
        raise HTTPException(404, "Submission not found")
    return student_view.submission(submission)


@router.get("/tests/{test_id}/results")
def my_results(db: Db, user: CurrentUser, test_id: int) -> dict:
    enrolment = own_enrolment(db, user, test_id)
    if enrolment.test.results_released_at is None:
        raise HTTPException(409, "The results have not been released yet")
    return {"test": enrolment.test.title, **enrolment_results(db, enrolment)}
