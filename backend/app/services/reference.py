"""Runs a teacher's reference solution against every test case before the problem can be published."""
import hashlib
import json

from sqlalchemy.orm import Session

from app.models import Problem
from app.services import queue, runner_client, verdicts
from app.services.judge import run_case

MIN_PUBLIC, MIN_HIDDEN = 2, 8


def fingerprint(problem: Problem) -> str:
    """Changes whenever anything that affects judging changes."""
    cases = [[c.is_public, c.input, c.expected_output] for c in problem.cases]
    parts = [problem.reference_language, problem.reference_code, problem.time_limit_ms, problem.memory_limit_mb,
             problem.compare_mode, problem.float_tolerance, cases]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def mark_changed(problem: Problem) -> None:
    """After a change that affects judging, the problem needs a new check before it can be published again."""
    problem.reference_status, problem.reference_report = "none", {}
    if problem.status == "published":
        problem.status = "draft"


def publish_blockers(problem: Problem) -> list[str]:
    reasons = []
    if not problem.statement.strip():
        reasons.append("Write a statement.")
    if sum(c.is_public for c in problem.cases) < MIN_PUBLIC:
        reasons.append(f"Add at least {MIN_PUBLIC} public test cases.")
    if sum(not c.is_public for c in problem.cases) < MIN_HIDDEN:
        reasons.append(f"Add at least {MIN_HIDDEN} hidden test cases.")
    if problem.reference_status != "passed":
        reasons.append("The reference solution must pass every test case. Run the check.")
    return reasons


def start_check(db: Session, problem: Problem) -> None:
    problem.reference_status, problem.reference_report = "running", {}
    queue.enqueue(db, "judge", "reference_check", problem.id)


def check(db: Session, problem_id: int) -> None:
    problem = db.get(Problem, problem_id)
    if problem is None or problem.reference_status != "running":
        return
    before = fingerprint(problem)
    report = {"compile_output": "", "cases": []}
    with runner_client.compiled(problem.reference_language, problem.reference_code) as program:
        if not program.ok:
            report["compile_output"] = program.compile_output
        else:
            for case in problem.cases:
                verdict, result = run_case(program, problem, case)
                entry = {"number": case.position, "is_public": case.is_public, "verdict": verdict,
                         "time_ms": result["time_ms"], "memory_kb": result["memory_kb"]}
                if verdict != verdicts.ACCEPTED:
                    entry["output"] = (result["stderr"] or result["stdout"])[:2000]
                report["cases"].append(entry)
    db.rollback()  # look at the problem as it is now: the teacher may have changed it during the check
    db.refresh(problem, with_for_update=True)
    db.expire(problem, ["cases"])
    if problem.reference_status != "running" or fingerprint(problem) != before:
        return
    passed = bool(report["cases"]) and all(c["verdict"] == verdicts.ACCEPTED for c in report["cases"])
    problem.reference_status, problem.reference_report = "passed" if passed else "failed", report


def give_up(db: Session, problem_id: int, reason: str) -> None:
    problem = db.get(Problem, problem_id)
    if problem and problem.reference_status == "running":
        problem.reference_status = "failed"
        problem.reference_report = {"compile_output": "The platform could not run the check. Please try again.",
                                    "cases": []}
