"""The only place that turns problems and submissions into something a student receives.

Every field is listed by hand. Nothing here reads the input or expected output of a hidden test case.
"""
from app.models import Problem, Submission
from app.services.results import effective_score
from app.services.runner_client import effective_limit


def problem(item: Problem, languages: list[str]) -> dict:
    return {
        "id": item.id, "title": item.title, "statement": item.statement, "input_format": item.input_format,
        "output_format": item.output_format, "constraints": item.constraints, "difficulty": item.difficulty,
        "tags": item.tags, "memory_limit_mb": item.memory_limit_mb, "marks": item.marks,
        "time_limit_ms": {language: effective_limit(language, item.time_limit_ms) for language in languages},
        "starter_code": {language: item.starter_code.get(language, "") for language in languages},
        "examples": [{"input": c.input, "expected_output": c.expected_output} for c in item.cases if c.is_public],
    }


def _case(result, examples: dict) -> dict:
    """On a hidden case: number and verdict. Time and memory are left out too, because a program could use them to
    send out what it read, for example by sleeping as long as the value of the first input character."""
    if not result.is_public:
        return {"number": result.position, "hidden": True, "verdict": result.verdict}
    example = examples.get(result.test_case_id)
    return {
        "number": result.position, "hidden": False, "verdict": result.verdict,
        "input": example.input if example else None, "expected_output": example.expected_output if example else None,
        "stdout": result.stdout, "stderr": result.stderr, "time_ms": result.time_ms, "memory_kb": result.memory_kb,
    }


def submission(item: Submission, detail: bool = True) -> dict:
    test = item.enrolment.test
    released = test.results_released_at is not None
    public = [r for r in item.results if r.is_public and r.position > 0]
    data = {
        "id": item.id, "kind": item.kind, "problem_id": item.problem_id, "problem": item.problem.title,
        "test_id": test.id, "test": test.title, "language": item.language, "status": item.status,
        "verdict": item.verdict, "passed": item.passed, "total": item.total, "is_auto": item.is_auto,
        "created_at": item.created_at, "finished_at": item.finished_at,
        "time_ms": max((r.time_ms for r in public), default=None),
        "memory_kb": max((r.memory_kb for r in public), default=None),
        "released": released and item.kind == "submit",
    }
    if data["released"]:
        data["score"], data["marks"] = effective_score(item), item.problem.marks
    if not detail:
        return data
    # A case that a teacher turned from public to hidden after judging must disappear here as well.
    examples = {c.id: c for c in item.problem.cases if c.is_public}
    custom_input = item.custom_input
    results = []
    for result in item.results:
        if result.is_public and result.position > 0 and result.test_case_id not in examples:
            results.append({"number": result.position, "hidden": True, "verdict": result.verdict})
        else:
            results.append(_case(result, examples))
    data.update(code=item.code, compile_output=item.compile_output, custom_input=custom_input, results=results)
    if data["released"]:
        data["feedback"] = item.feedback
        review = item.ai_review
        if test.show_ai_feedback and review and review.status == "done":
            data["ai_feedback"] = {key: review.result[key] for key in (
                "assessment", "reasoning", "time_complexity", "space_complexity", "quality_notes")}
            data["ai_feedback"]["issues"] = [issue["description"] for issue in review.result["issues"]]
            data["ai_feedback"]["by_real_ai"] = review.source == "model"
    return data
