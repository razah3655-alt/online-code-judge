"""Marks of a student in a test."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Enrolment, Submission
from app.services import scoring, verdicts

NOT_WRONG = {verdicts.ACCEPTED, verdicts.COMPILE, verdicts.INTERNAL}  # these cost no penalty


def effective_score(submission: Submission) -> float:
    """The teacher always has the final say."""
    return submission.override_score if submission.override_score is not None else submission.score or 0.0


def enrolment_results(db: Session, enrolment: Enrolment) -> dict:
    test = enrolment.test
    submissions = db.scalars(
        select(Submission).where(Submission.enrolment_id == enrolment.id, Submission.kind == "submit")
        .order_by(Submission.id)
    ).all()
    problems = []
    for item in test.problems:
        mine = [s for s in submissions if s.problem_id == item.problem_id and s.status == "finished"
                and (s.score is not None or s.override_score is not None)]
        counted = scoring.counted_attempt(
            [effective_score(s) for s in mine], [s.verdict not in NOT_WRONG for s in mine],
            test.count_mode, test.wrong_penalty,
        )
        problems.append({
            "problem_id": item.problem_id, "title": item.problem.title, "marks": item.problem.marks,
            "score": counted[1] if counted else 0.0,
            "submission_id": mine[counted[0]].id if counted else None,
            "attempts": sum(s.problem_id == item.problem_id for s in submissions),
        })
    return {"problems": problems, "total": round(sum(p["score"] for p in problems), 2),
            "marks": sum(p["marks"] for p in problems)}
