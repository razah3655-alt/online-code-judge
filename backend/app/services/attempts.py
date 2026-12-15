"""Creating submissions, and submitting saved work when the time is over."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Draft, Enrolment, Submission, now
from app.services import mailer, queue


def create_submission(db: Session, enrolment: Enrolment, problem_id: int, language: str, code: str, *,
                      kind: str = "submit", custom_input: str | None = None, is_auto: bool = False) -> Submission:
    submission = Submission(enrolment_id=enrolment.id, problem_id=problem_id, language=language, code=code,
                            kind=kind, custom_input=custom_input, is_auto=is_auto)
    db.add(submission)
    db.flush()
    queue.enqueue(db, "judge", "judge_submission", submission.id)
    if kind == "submit":
        mailer.send_submission_received(db, enrolment.student, submission.problem.title, submission.id, is_auto)
    return submission


def finish_attempt(db: Session, enrolment: Enrolment) -> None:
    """Submit the newest saved code of every problem, unless it is empty, untouched or already submitted."""
    for item in enrolment.test.problems:
        draft = db.scalar(
            select(Draft).where(Draft.enrolment_id == enrolment.id, Draft.problem_id == item.problem_id)
            .order_by(Draft.updated_at.desc()).limit(1)
        )
        if draft is None or not draft.code.strip():
            continue
        if draft.code == item.problem.starter_code.get(draft.language):
            continue
        sent = select(Submission).where(Submission.enrolment_id == enrolment.id, Submission.kind == "submit",
                                        Submission.problem_id == item.problem_id)
        last = db.scalar(sent.order_by(Submission.id.desc()).limit(1))
        if last and (last.language, last.code) == (draft.language, draft.code):
            continue
        if db.scalar(select(func.count()).select_from(sent.subquery())) >= enrolment.test.max_submissions:
            continue
        create_submission(db, enrolment, item.problem_id, draft.language, draft.code, is_auto=True)
    enrolment.finished_at = now()


def finish_due_attempts(db: Session) -> None:
    """Called every few seconds by the worker. Locked rows are skipped, so two workers never do the same one."""
    while True:
        enrolment = db.scalar(
            select(Enrolment).where(Enrolment.finished_at.is_(None), Enrolment.ends_at <= now())
            .order_by(Enrolment.id).limit(1).with_for_update(skip_locked=True)
        )
        if enrolment is None:
            db.rollback()
            return
        finish_attempt(db, enrolment)
        db.commit()
