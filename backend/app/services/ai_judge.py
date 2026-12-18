"""The AI judge: a second opinion after the execution engine. It can never block or change the verdict."""
import json
import logging
import secrets
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.languages import LANGUAGES
from app.models import AiReview, Problem, Submission
from app.services import llm, mock_llm, scoring, verdicts
from app.services.platform import get_setting

log = logging.getLogger("ai_judge")

MAX_CODE = 30_000
SUSPICIOUS = {
    "hard_coded": "The AI judge suspects hard-coded outputs.",
    "ignores_constraints": "The AI judge says the solution ignores the constraints.",
    "inefficient": "The AI judge says the solution is too slow for the largest inputs.",
    "cheating": "The AI judge suspects an attempt to cheat.",
    "prompt_injection": "The code contains text that tries to influence the AI judge.",
}
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class Issue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    type: Literal["hard_coded", "ignores_constraints", "inefficient", "cheating", "prompt_injection", "logic_error", "style"]
    description: ShortText


class JudgeReply(BaseModel):
    """The JSON described in the PBL document. Anything else is refused."""
    model_config = ConfigDict(extra="forbid", strict=True)
    assessment: Literal["likely_correct", "partially_correct", "likely_incorrect"]
    score: float = Field(ge=0, le=100, allow_inf_nan=False)
    reasoning: ShortText
    issues: list[Issue] = Field(max_length=20)
    time_complexity: ShortText
    space_complexity: ShortText
    quality_notes: ShortText
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)


def parse_reply(text: str, shape: type[BaseModel]) -> BaseModel:
    """Some models wrap JSON in a Markdown block. Apart from that, the answer must match exactly."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    if "\x00" in text or "\\u0000" in text:
        raise llm.LLMError("the AI answer contains null characters")
    try:
        return shape.model_validate_json(text)
    except ValidationError:
        raise llm.LLMError("the AI answer does not have the required format") from None


def format_examples(problem: Problem) -> str:
    """Public cases only."""
    return "\n\n".join(
        f"Input:\n```\n{c.input.strip()[:1000]}\n```\nExpected output:\n```\n{c.expected_output.strip()[:1000]}\n```"
        for c in problem.cases if c.is_public
    ) or "none"


def build_prompt(submission: Submission, version: str) -> tuple[str, str]:
    """Everything the AI provider receives. No names, no emails, no program output and nothing about a hidden case
    except the number of passed cases."""
    problem = submission.problem
    public = [f"Public test case {r.position}: {r.verdict}" for r in submission.results if r.is_public]
    summary = [f"Overall verdict: {submission.verdict}",
               f"Passed test cases: {submission.passed} of {submission.total}", *public]
    return llm.render("ai_judge", version, {
        "title": problem.title, "statement": problem.statement, "input_format": problem.input_format or "not given",
        "output_format": problem.output_format or "not given", "constraints": problem.constraints or "none given",
        "marking_notes": problem.marking_notes or "none", "examples": format_examples(problem),
        "summary": "\n".join(summary), "language": LANGUAGES[submission.language]["label"],
        "code": submission.code[:MAX_CODE], "boundary": secrets.token_hex(8),
    })


def flags(verdict: str, fraction: float, reply: JudgeReply) -> list[str]:
    """Reasons why a teacher should look at this submission, even if every test case passed."""
    reasons = [SUSPICIOUS[kind] for kind in dict.fromkeys(i.type for i in reply.issues) if kind in SUSPICIOUS]
    if verdict == verdicts.ACCEPTED and (reply.assessment == "likely_incorrect" or reply.score < 50):
        reasons.append("All test cases passed, but the AI judge thinks the solution is wrong.")
    if fraction < 0.5 and (reply.assessment == "likely_correct" or reply.score >= 80):
        reasons.append("Most test cases failed, but the AI judge thinks the solution is correct.")
    return reasons


def review(db: Session, submission_id: int) -> None:
    """Job handler. An error makes the queue try again, and give_up follows after the last attempt."""
    submission = db.get(Submission, submission_id)
    if submission is None or submission.status != "finished" or submission.exec_fraction is None:
        return
    entry = submission.ai_review
    if entry is None or entry.status != "pending":
        return
    if not get_setting(db, "ai_enabled"):
        entry.status = "off"
        return
    version = get_settings().ai_judge_prompt_version
    system, user = build_prompt(submission, version)
    judged_at = submission.finished_at
    entry.source, entry.model, entry.prompt_version = llm.source(), llm.model_name(), version
    db.commit()  # do not keep the database waiting during the call
    log.info("submission %s is reviewed by %s", submission_id, llm.describe())

    answer = llm.complete(system, user)
    entry.raw_response = answer.replace("\x00", "�")[:50_000]
    db.commit()  # kept for the audit, even when it turns out to be invalid
    reply = parse_reply(answer, JudgeReply)

    db.refresh(submission, with_for_update=True)
    if submission.status != "finished" or submission.finished_at != judged_at:
        return  # rejudged in the meantime, and that created its own AI job
    entry.status, entry.result, entry.error = "done", json.loads(reply.model_dump_json()), ""
    submission.score = scoring.combined_score(
        submission.problem.marks, submission.exec_fraction, submission.problem.ai_weight, reply.score
    )
    submission.flag_reasons = flags(submission.verdict, submission.exec_fraction, reply)
    if len(submission.code) > MAX_CODE:
        submission.flag_reasons = [*submission.flag_reasons, "Only the first part of this long code was reviewed by the AI."]


def give_up(db: Session, submission_id: int, reason: str) -> None:
    """The real model failed every attempt. As the PBL document asks, the AI part is marked unavailable, the score
    uses the test cases only and a teacher is asked to look.

    The rule-based mock then reads the code as a fallback. Its answer is shown to the judge, clearly labelled, and its
    warnings are added to the flags, but it never changes the score.
    """
    submission = db.get(Submission, submission_id)
    entry = db.get(AiReview, submission_id)
    if submission is None or entry is None or entry.status != "pending":
        return
    entry.status, entry.error = "unavailable", reason
    submission.flag_reasons = ["The AI judge was unavailable. The score uses the test cases only."]
    if entry.source != llm.MODEL:
        return  # the mock itself failed: there is nothing to fall back to
    log.warning("submission %s: the real model failed (%s), using %s as a fallback", submission_id, reason,
                mock_llm.NAME)
    answer = mock_llm.complete(*build_prompt(submission, entry.prompt_version))
    reply = parse_reply(answer, JudgeReply)
    entry.source, entry.model = "mock_fallback", mock_llm.NAME
    entry.result, entry.raw_response = json.loads(reply.model_dump_json()), answer
    submission.flag_reasons += [f"Rule-based check, not AI: {text}"
                                for text in flags(submission.verdict, submission.exec_fraction, reply)]
