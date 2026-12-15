"""Connects each kind of job to the code that does it."""
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.services import ai_cases, ai_judge, judge, mailer, reference


@dataclass
class Handler:
    run: Callable[[Session, int], None]
    give_up: Callable[[Session, int, str], None]  # called once when all attempts have failed
    max_attempts: int


HANDLERS: dict[str, Handler] = {
    "judge_submission": Handler(judge.judge, judge.give_up, max_attempts=3),
    "reference_check": Handler(reference.check, reference.give_up, max_attempts=3),
    "ai_judge": Handler(ai_judge.review, ai_judge.give_up, max_attempts=3),
    "ai_test_cases": Handler(ai_cases.propose, ai_cases.give_up, max_attempts=3),
    "send_email": Handler(mailer.deliver, mailer.give_up, max_attempts=4),
}
