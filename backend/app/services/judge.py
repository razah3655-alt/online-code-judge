"""Judges one submission: compile, run every test case in its own sandbox, compare, save."""
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import AiReview, CaseResult, Problem, Submission, TestCase, now
from app.services import queue, runner_client, scoring, verdicts
from app.services.compare import outputs_match
from app.services.platform import get_setting

KEEP_OUTPUT = 20_000  # characters of output stored per test case


def run_case(program: runner_client.Program, problem: Problem, case: TestCase) -> tuple[str, dict]:
    result = program.run(case.input, problem.time_limit_ms, problem.memory_limit_mb)
    limit = runner_client.effective_limit(program.language, problem.time_limit_ms)
    verdict = verdicts.failure(result, program.language, limit)
    if verdict is None:
        same = outputs_match(problem.compare_mode, case.expected_output, result["stdout"], problem.float_tolerance)
        verdict = verdicts.ACCEPTED if same else verdicts.WRONG
    return verdict, result


def to_case_result(position: int, case: TestCase | None, verdict: str, result: dict) -> CaseResult:
    return CaseResult(
        test_case_id=case.id if case else None, position=position, is_public=case.is_public if case else True,
        verdict=verdict, time_ms=result["time_ms"], memory_kb=result["memory_kb"],
        stdout=result["stdout"][:KEEP_OUTPUT], stderr=result["stderr"][:KEEP_OUTPUT],
    )


def judge(db: Session, submission_id: int) -> None:
    """Job handler. The worker commits the result together with the job, so it is saved exactly once."""
    submission = db.get(Submission, submission_id)
    if submission is None:
        return
    submission.status = "running"
    db.commit()

    problem = submission.problem
    is_run = submission.kind == "run"
    cases = [c for c in problem.cases if c.is_public or not is_run]
    results: list[CaseResult] = []
    with runner_client.compiled(submission.language, submission.code) as program:
        submission.compile_output = program.compile_output
        if program.ok:
            for number, case in enumerate(cases, start=1):
                verdict, result = run_case(program, problem, case)
                results.append(to_case_result(number, case, verdict, result))
                if verdict != verdicts.ACCEPTED and problem.stop_on_first_failure and not is_run:
                    break
            if is_run and submission.custom_input is not None:
                result = program.run(submission.custom_input, problem.time_limit_ms, problem.memory_limit_mb)
                limit = runner_client.effective_limit(submission.language, problem.time_limit_ms)
                verdict = verdicts.failure(result, submission.language, limit) or verdicts.EXECUTED
                results.append(to_case_result(0, None, verdict, result))

    db.execute(delete(CaseResult).where(CaseResult.submission_id == submission.id))
    db.expire(submission, ["results"])
    submission.results = results
    case_results = [r for r in results if r.position > 0]
    submission.verdict = verdicts.overall([r.verdict for r in case_results]) if program.ok else verdicts.COMPILE
    submission.passed = sum(r.verdict == verdicts.ACCEPTED for r in case_results)
    submission.total = len(cases)
    submission.time_ms = max((r.time_ms for r in case_results), default=None)
    submission.memory_kb = max((r.memory_kb for r in case_results), default=None)
    submission.status = "finished"
    submission.finished_at = now()
    if not is_run:
        passed_ids = {r.test_case_id for r in case_results if r.verdict == verdicts.ACCEPTED}
        scored = [scoring.ScoredCase(c.weight, c.is_public, c.id in passed_ids) for c in cases]
        submission.exec_fraction = scoring.test_case_fraction(
            scored, submission.enrolment.test.score_mode, problem.public_cases_count
        )
        # The test case result stands on its own. The AI judge can only add to it later.
        submission.score = scoring.combined_score(problem.marks, submission.exec_fraction, problem.ai_weight, None)
        submission.flag_reasons, submission.reviewed = [], False
        wanted = problem.ai_weight > 0 and get_setting(db, "ai_enabled")
        db.merge(AiReview(submission_id=submission.id, status="pending" if wanted else "off", result=None,
                          raw_response="", error="", model="", prompt_version="", source=""))
        if wanted:
            queue.enqueue(db, "ai", "ai_judge", submission.id)


def give_up(db: Session, submission_id: int, reason: str) -> None:
    """All attempts failed because of the platform. The student is never blamed for this."""
    submission = db.get(Submission, submission_id)
    if submission is None:
        return
    db.execute(delete(CaseResult).where(CaseResult.submission_id == submission.id))
    submission.status, submission.verdict, submission.finished_at = "finished", verdicts.INTERNAL, now()
    submission.passed, submission.total, submission.score, submission.exec_fraction = 0, 0, None, None
    if submission.kind == "submit":
        submission.flag_reasons = ["The platform could not judge this submission. Please rejudge it."]
