"""AI test case assistant. The AI proposes inputs, the reference solution produces the outputs, a teacher decides."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.languages import LANGUAGES
from app.models import CaseProposal, Problem
from app.services import llm, runner_client, verdicts
from app.services.ai_judge import format_examples, parse_reply


class ProposedCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    input: Annotated[str, StringConstraints(max_length=20_000)]
    reason: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class ProposalReply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cases: list[ProposedCase] = Field(min_length=1, max_length=20)


def propose(db: Session, problem_id: int) -> None:
    problem = db.get(Problem, problem_id)
    if problem is None or problem.proposal_status != "running":
        return
    version, model = get_settings().ai_testcase_prompt_version, llm.model_name()
    system, user = llm.render("test_case_assistant", version, {
        "count": "8", "title": problem.title, "statement": problem.statement,
        "input_format": problem.input_format or "not given", "output_format": problem.output_format or "not given",
        "constraints": problem.constraints or "none given", "examples": format_examples(problem),
        "language": LANGUAGES[problem.reference_language]["label"], "code": problem.reference_code[:30_000],
    })
    # Existing inputs stay on this server. They are only used here to drop duplicates.
    known = {c.input.strip() for c in problem.cases}
    known |= {p.strip() for p in db.scalars(select(CaseProposal.input).where(CaseProposal.problem_id == problem.id))}
    language, code = problem.reference_language, problem.reference_code
    time_limit, memory_limit = problem.time_limit_ms, problem.memory_limit_mb
    db.commit()

    reply = parse_reply(llm.complete(system, user), ProposalReply)
    proposals = []
    with runner_client.compiled(language, code) as program:
        if not program.ok:
            problem.proposal_status, problem.proposal_error = "failed", "The reference solution does not compile."
            return
        for case in reply.cases:
            if case.input.strip() in known:
                continue
            known.add(case.input.strip())
            result = program.run(case.input, time_limit, memory_limit)
            limit = runner_client.effective_limit(language, time_limit)
            problem_found = verdicts.failure(result, language, limit)
            proposals.append(CaseProposal(
                problem_id=problem_id, input=case.input, reason=case.reason, model=model, prompt_version=version,
                expected_output=None if problem_found else result["stdout"],
                error=f"The reference solution failed on this input: {problem_found}" if problem_found else "",
            ))
    db.add_all(proposals)
    problem.proposal_status = "done"
    problem.proposal_error = "" if proposals else "The AI proposed only inputs that you already have."


def give_up(db: Session, problem_id: int, reason: str) -> None:
    problem = db.get(Problem, problem_id)
    if problem:
        problem.proposal_status = "failed"
        problem.proposal_error = "The AI service is not available right now. Please try again later."
