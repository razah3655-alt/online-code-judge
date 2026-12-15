"""Problems of a judge: editing, test cases, reference check, publishing and AI test case proposals."""
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.access import CurrentUser, Db
from app.languages import LANGUAGES
from app.models import CaseProposal, Problem, Submission, TestCase, User
from app.schemas import Body, Code, Language, Line, Text
from app.services import audit, queue, reference
from app.services.case_files import BadFile, CaseBody, read_cases
from app.services.platform import get_setting

router = APIRouter(prefix="/api/staff/problems")


class ProblemBody(Body):
    title: Line
    statement: Text = ""
    input_format: Text = ""
    output_format: Text = ""
    constraints: Text = ""
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    tags: list[Line] = Field(default=[], max_length=10)
    time_limit_ms: int = Field(default=2000, ge=100)
    memory_limit_mb: int = Field(default=256, ge=32)
    marks: float = Field(default=10, gt=0, le=1000)
    starter_code: dict[Language, Code] = {}
    compare_mode: Literal["exact", "trailing", "token", "float"] = "trailing"
    float_tolerance: float = Field(default=1e-6, ge=0, le=1)
    public_cases_count: bool = False
    stop_on_first_failure: bool = False
    ai_weight: int = Field(default=20, ge=0, le=100)
    marking_notes: Text = ""
    reference_language: Language = "python"
    reference_code: Code = ""


JUDGING_FIELDS = ("time_limit_ms", "memory_limit_mb", "compare_mode", "float_tolerance",
                  "reference_language", "reference_code")


class ApproveBody(Body):
    is_public: bool
    weight: float = Field(default=1, ge=0, le=1000)


def owned_problem(db: Db, user: User, problem_id: int, lock: bool = False) -> Problem:
    """A judge sees only their own problems, an admin sees all of them."""
    problem = db.get(Problem, problem_id, with_for_update=lock)
    if problem is None or (user.role != "admin" and problem.owner_id != user.id):
        raise HTTPException(404, "Problem not found")
    return problem


def summary(problem: Problem) -> dict:
    return {
        "id": problem.id, "title": problem.title, "difficulty": problem.difficulty, "tags": problem.tags,
        "status": problem.status, "marks": problem.marks, "reference_status": problem.reference_status,
        "public_cases": sum(c.is_public for c in problem.cases),
        "hidden_cases": sum(not c.is_public for c in problem.cases),
    }


def full(db: Db, problem: Problem) -> dict:
    proposals = db.scalars(select(CaseProposal).where(
        CaseProposal.problem_id == problem.id, CaseProposal.status == "pending").order_by(CaseProposal.id))
    return {
        **summary(problem),
        **{name: getattr(problem, name) for name in ProblemBody.model_fields},
        "reference_report": problem.reference_report, "publish_blockers": reference.publish_blockers(problem),
        "cases": [{"id": c.id, "number": c.position, "is_public": c.is_public, "input": c.input,
                   "expected_output": c.expected_output, "weight": c.weight} for c in problem.cases],
        "proposal_status": problem.proposal_status, "proposal_error": problem.proposal_error,
        "proposals": [{"id": p.id, "input": p.input, "reason": p.reason, "expected_output": p.expected_output,
                       "error": p.error, "model": p.model, "prompt_version": p.prompt_version} for p in proposals],
    }


def check_limits(db: Db, body: ProblemBody) -> None:
    if body.time_limit_ms > (highest := get_setting(db, "max_time_limit_ms")):
        raise HTTPException(422, f"The highest allowed time limit is {highest} ms")
    if body.memory_limit_mb > (highest := get_setting(db, "max_memory_limit_mb")):
        raise HTTPException(422, f"The highest allowed memory limit is {highest} MB")


def add_cases(problem: Problem, cases: list[CaseBody]) -> None:
    position = max((c.position for c in problem.cases), default=0)
    for number, case in enumerate(cases, start=position + 1):
        problem.cases.append(TestCase(position=number, **case.model_dump()))
    reference.mark_changed(problem)


@router.get("")
def list_problems(db: Db, user: CurrentUser) -> list[dict]:
    query = select(Problem).order_by(Problem.id.desc())
    if user.role != "admin":
        query = query.where(Problem.owner_id == user.id)
    return [summary(p) for p in db.scalars(query)]


@router.get("/languages")
def languages() -> dict:
    return {key: {"label": value["label"], "starter": value["starter"]} for key, value in LANGUAGES.items()}


@router.post("", status_code=201)
def create_problem(db: Db, user: CurrentUser, body: ProblemBody) -> dict:
    check_limits(db, body)
    problem = Problem(owner_id=user.id, **body.model_dump())
    for language, details in LANGUAGES.items():
        problem.starter_code.setdefault(language, details["starter"])
    db.add(problem)
    db.commit()
    return full(db, problem)


@router.get("/{problem_id}")
def read_problem(db: Db, user: CurrentUser, problem_id: int) -> dict:
    return full(db, owned_problem(db, user, problem_id))


@router.put("/{problem_id}")
def edit_problem(db: Db, user: CurrentUser, problem_id: int, body: ProblemBody) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    check_limits(db, body)
    if any(getattr(problem, name) != getattr(body, name) for name in JUDGING_FIELDS):
        reference.mark_changed(problem)
    for name, value in body.model_dump().items():
        setattr(problem, name, value)
    db.commit()
    return full(db, problem)


@router.delete("/{problem_id}")
def delete_problem(db: Db, user: CurrentUser, problem_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    try:
        db.delete(problem)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This problem is used in a test. Archive it instead.") from None
    return {"ok": True}


@router.post("/{problem_id}/cases", status_code=201)
def add_case(db: Db, user: CurrentUser, problem_id: int, body: CaseBody) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    add_cases(problem, [body])
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/cases/import", status_code=201)
def import_cases(db: Db, user: CurrentUser, problem_id: int, file: UploadFile) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    try:
        cases = read_cases(file.filename or "", file.file.read(20_000_001))
    except BadFile as error:
        raise HTTPException(400, str(error)) from None
    add_cases(problem, cases)
    db.commit()
    return full(db, problem)


@router.put("/{problem_id}/cases/{case_id}")
def edit_case(db: Db, user: CurrentUser, problem_id: int, case_id: int, body: CaseBody) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    case = next((c for c in problem.cases if c.id == case_id), None)
    if case is None:
        raise HTTPException(404, "Test case not found")
    for name, value in body.model_dump().items():
        setattr(case, name, value)
    reference.mark_changed(problem)
    db.commit()
    return full(db, problem)


@router.delete("/{problem_id}/cases/{case_id}")
def delete_case(db: Db, user: CurrentUser, problem_id: int, case_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    kept = [c for c in problem.cases if c.id != case_id]
    if len(kept) == len(problem.cases):
        raise HTTPException(404, "Test case not found")
    problem.cases = kept
    for number, case in enumerate(kept, start=1):
        case.position = number
    reference.mark_changed(problem)
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/check", status_code=202)
def check_reference(db: Db, user: CurrentUser, problem_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    if not problem.reference_code.strip() or not problem.cases:
        raise HTTPException(409, "Add a reference solution and test cases first")
    if problem.reference_status != "running":
        reference.start_check(db, problem)
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/publish")
def publish(db: Db, user: CurrentUser, problem_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    if reasons := reference.publish_blockers(problem):
        raise HTTPException(409, " ".join(reasons))
    problem.status = "published"
    audit.record(db, user, "published problem", problem.title)
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/archive")
def archive(db: Db, user: CurrentUser, problem_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    problem.status = "draft" if problem.status == "archived" else "archived"
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/rejudge", status_code=202)
def rejudge_problem(db: Db, user: CurrentUser, problem_id: int) -> dict:
    """For example after fixing a wrong test case."""
    problem = owned_problem(db, user, problem_id)
    submissions = db.scalars(select(Submission).where(
        Submission.problem_id == problem.id, Submission.kind == "submit", Submission.status == "finished"
    ).with_for_update()).all()
    for submission in submissions:
        submission.status = "queued"
        queue.enqueue(db, "judge", "judge_submission", submission.id)
    audit.record(db, user, "rejudged problem", f"{problem.title} ({len(submissions)} submissions)")
    db.commit()
    return {"count": len(submissions)}


@router.post("/{problem_id}/proposals", status_code=202)
def propose_cases(db: Db, user: CurrentUser, problem_id: int) -> dict:
    """Ask the AI for more test inputs. The reference solution produces the expected outputs."""
    problem = owned_problem(db, user, problem_id, lock=True)
    if not get_setting(db, "ai_enabled"):
        raise HTTPException(409, "AI features are switched off by the admin")
    if not problem.reference_code.strip() or not problem.statement.strip():
        raise HTTPException(409, "Write the statement and the reference solution first")
    if problem.proposal_status != "running":
        problem.proposal_status, problem.proposal_error = "running", ""
        queue.enqueue(db, "ai", "ai_test_cases", problem.id)
    db.commit()
    return full(db, problem)


def pending_proposal(db: Db, problem: Problem, proposal_id: int) -> CaseProposal:
    proposal = db.get(CaseProposal, proposal_id, with_for_update=True)
    if proposal is None or proposal.problem_id != problem.id or proposal.status != "pending":
        raise HTTPException(404, "Proposal not found")
    return proposal


@router.post("/{problem_id}/proposals/{proposal_id}/approve")
def approve_proposal(db: Db, user: CurrentUser, problem_id: int, proposal_id: int, body: ApproveBody) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    proposal = pending_proposal(db, problem, proposal_id)
    if proposal.expected_output is None:
        raise HTTPException(409, "The reference solution failed on this input, so it has no expected output")
    add_cases(problem, [CaseBody(input=proposal.input, expected_output=proposal.expected_output,
                                 is_public=body.is_public, weight=body.weight)])
    proposal.status = "approved"
    audit.record(db, user, "approved AI test case", problem.title)
    db.commit()
    return full(db, problem)


@router.post("/{problem_id}/proposals/{proposal_id}/reject")
def reject_proposal(db: Db, user: CurrentUser, problem_id: int, proposal_id: int) -> dict:
    problem = owned_problem(db, user, problem_id, lock=True)
    pending_proposal(db, problem, proposal_id).status = "rejected"
    db.commit()
    return full(db, problem)
