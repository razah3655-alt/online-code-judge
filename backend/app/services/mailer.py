"""Emails are saved to email_log and sent by the worker, so a mail problem never blocks a user."""
import smtplib
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import EmailLog, Test, User, now
from app.security import create_email_token
from app.services import queue
from app.services.platform import get_setting


def _queue(db: Session, user: User, kind: str, subject: str, lines: list[str]) -> None:
    body = "\n\n".join([f"Hello {user.name},", *lines, "Online Judge"])
    email = EmailLog(recipient=user.email, kind=kind, subject=subject[:200], body=body)
    db.add(email)
    db.flush()
    queue.enqueue(db, "mail", "send_email", email.id)


def _link(page: str, token: str) -> str:
    # The part after "#" is never sent to a server, so the token stays out of access logs.
    return f"{get_settings().app_base_url}/{page}#token={token}"


def send_verification(db: Session, user: User) -> None:
    link = _link("verify-email", create_email_token(db, user, "verify"))
    _queue(db, user, "verify", "Verify your email address",
           ["Please confirm your email address within 24 hours:", link])


def send_invitation(db: Session, user: User) -> None:
    link = _link("set-password", create_email_token(db, user, "invite"))
    role = "judge" if user.role == "teacher" else user.role
    _queue(db, user, "invite", "You are invited to the Online Judge",
           [f"An account with the role {role} was created for you.",
            "Choose your password within 7 days to start:", link])


def send_reset(db: Session, user: User) -> None:
    link = _link("set-password", create_email_token(db, user, "reset"))
    _queue(db, user, "reset", "Reset your password",
           ["Use this link within one hour to choose a new password:", link,
            "If you did not ask for this, ignore this email."])


def send_welcome(db: Session, user: User) -> None:
    _queue(db, user, "welcome", "Welcome to the Online Judge",
           ["Your email address is confirmed and your account is ready:", f"{get_settings().app_base_url}/login"])


def send_test_assigned(db: Session, user: User, test: Test) -> None:
    _queue(db, user, "test_assigned", f"Test assigned: {test.title}",
           [f"You can take the test \"{test.title}\" between {test.opens_at:%d %b %Y %H:%M} and "
            f"{test.closes_at:%d %b %Y %H:%M} UTC. You have {test.duration_minutes} minutes once you start.",
            f"{get_settings().app_base_url}/student"])


def send_submission_received(db: Session, user: User, problem_title: str, submission_id: int, auto: bool) -> None:
    first = "Time is up, so your saved work was submitted for you." if auto else "We received your submission."
    _queue(db, user, "submission", f"Submission #{submission_id} received",
           [first, f"Problem: {problem_title}",
            f"{get_settings().app_base_url}/student/submissions/{submission_id}"])


def send_results_released(db: Session, user: User, test: Test) -> None:
    _queue(db, user, "results", f"Results released: {test.title}",
           [f"Your results for \"{test.title}\" are ready:",
            f"{get_settings().app_base_url}/student/tests/{test.id}/results"])


def deliver(db: Session, email_id: int) -> None:
    """Job handler: an exception here makes the queue try again later."""
    email = db.get(EmailLog, email_id)
    if email is None or email.status == "sent":
        return
    if not get_setting(db, "emails_enabled"):
        email.status, email.error, email.body = "failed", "emails are switched off by the admin", ""
        return
    settings = get_settings()
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, email.recipient, email.subject
    message.set_content(email.body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)
    email.status, email.sent_at, email.error = "sent", now(), ""
    email.body = ""  # it can contain a one-time link


def give_up(db: Session, email_id: int, reason: str) -> None:
    email = db.get(EmailLog, email_id)
    if email:
        email.status, email.error, email.body = "failed", reason, ""
