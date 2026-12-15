from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(db: Session, actor: User | None, action: str, target: str = "") -> None:
    """Saved in the same transaction as the action itself. Never put passwords or test data in target."""
    db.add(AuditLog(actor_id=actor.id if actor else None, actor_email=actor.email if actor else "",
                    action=action, target=target[:200]))
