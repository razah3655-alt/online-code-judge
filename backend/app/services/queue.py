"""Durable job queue.

The jobs table is the truth and Redis is the fast signal:
  enqueue -> row in "jobs" in the same transaction as the submission, then its id is pushed to Redis
  claim   -> one atomic UPDATE, so a job that is delivered twice still runs once
  recover -> jobs of a crashed worker, and ids lost by Redis, are put back
"""
import logging
from datetime import timedelta

from sqlalchemy import event, func, select, update
from sqlalchemy.orm import Session

from app.models import Job, now
from app.redis_client import client

log = logging.getLogger("queue")
LANES = ("judge", "ai", "mail")
STUCK_AFTER = timedelta(seconds=60)


def enqueue(db: Session, lane: str, kind: str, ref_id: int) -> Job:
    job = Job(lane=lane, kind=kind, ref_id=ref_id)
    db.add(job)
    db.flush()
    db.info.setdefault("new_jobs", []).append((lane, job.id))
    return job


@event.listens_for(Session, "after_commit")
def _push_new_jobs(db: Session) -> None:
    for lane, job_id in db.info.pop("new_jobs", []):
        push(lane, job_id)


@event.listens_for(Session, "after_rollback")
def _forget_new_jobs(db: Session) -> None:
    db.info.pop("new_jobs", None)


def push(lane: str, job_id: int) -> None:
    try:
        client.lpush(f"jobs:{lane}", job_id)
    except Exception:  # the row is saved, so recover() delivers it when Redis is back
        log.warning("redis unavailable, job %s waits for recovery", job_id)


def claim(db: Session, job_id: int) -> Job | None:
    job = db.scalar(
        update(Job)
        .where(Job.id == job_id, Job.status == "queued", Job.run_after <= now())
        .values(status="running", attempts=Job.attempts + 1, heartbeat_at=now())
        .returning(Job)
    )
    db.commit()
    return job


def finish(db: Session, job: Job, status: str = "done", error: str = "") -> bool:
    """Commit the work of a job. If the job was given to another worker meanwhile, discard the work."""
    db.flush()
    done = db.execute(
        update(Job)
        .where(Job.id == job.id, Job.status == "running", Job.attempts == job.attempts)
        .values(status=status, error=error, finished_at=now())
        .execution_options(synchronize_session=False)
    )
    if done.rowcount != 1:
        db.rollback()
        return False
    db.commit()
    return True


def retry_later(db: Session, job: Job, error: str, seconds: int) -> None:
    db.execute(
        update(Job)
        .where(Job.id == job.id, Job.status == "running", Job.attempts == job.attempts)
        .values(status="queued", error=error, run_after=now() + timedelta(seconds=seconds))
        .execution_options(synchronize_session=False)
    )
    db.commit()


def recover(db: Session) -> None:
    db.execute(
        update(Job)
        .where(Job.status == "running", Job.heartbeat_at < now() - STUCK_AFTER)
        .values(status="queued", error="worker stopped, job restarted")
        .execution_options(synchronize_session=False)
    )
    db.commit()
    for lane in LANES:
        if client.llen(f"jobs:{lane}") == 0:
            due = db.scalars(
                select(Job.id)
                .where(Job.lane == lane, Job.status == "queued", Job.run_after <= now())
                .order_by(Job.id).limit(500)
            )
            for job_id in due:
                push(lane, job_id)


def stats(db: Session) -> dict:
    rows = db.execute(select(Job.lane, Job.status, func.count()).group_by(Job.lane, Job.status)).all()
    result = {lane: {"queued": 0, "running": 0, "done": 0, "failed": 0} for lane in LANES}
    for lane, status, count in rows:
        result[lane][status] = count
    oldest = db.scalar(select(func.min(Job.created_at)).where(Job.status == "queued", Job.lane == "judge"))
    return {"lanes": result, "oldest_waiting_seconds": int((now() - oldest).total_seconds()) if oldest else 0}
