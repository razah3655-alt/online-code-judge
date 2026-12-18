"""Background worker: threads that take jobs from the queue lanes, plus one housekeeping thread."""
import logging
import signal
import threading
import time

from sqlalchemy import update

from app.config import get_settings
from app.db import SessionLocal
from app.logs import setup_logging
from app.models import Job, now
from app.redis_client import client
from app.services import health, llm, queue, runner_client
from app.services.attempts import finish_due_attempts
from app.services.handlers import HANDLERS

log = logging.getLogger("worker")
stopping = threading.Event()
active: set[int] = set()  # ids of the jobs this process is working on


def work(lane: str) -> None:
    while not stopping.is_set():
        try:
            item = client.brpop(f"jobs:{lane}", timeout=2)
            if item:
                run_job(int(item[1]))
        except Exception:
            log.exception("worker loop error in lane %s", lane)
            time.sleep(2)


def run_job(job_id: int) -> None:
    with SessionLocal() as db:
        job = queue.claim(db, job_id)
        if job is None:
            return  # already taken, or not due yet
        handler = HANDLERS[job.kind]
        active.add(job.id)
        started = time.monotonic()
        try:
            handler.run(db, job.ref_id)
            queue.finish(db, job)
            log.info("job %s %s done in %.1fs", job.id, job.kind, time.monotonic() - started)
        except Exception as error:
            log.exception("job %s %s failed on attempt %s", job.id, job.kind, job.attempts)
            db.rollback()
            reason = type(error).__name__
            if job.attempts < handler.max_attempts:
                queue.retry_later(db, job, reason, seconds=2 * job.attempts)
            else:
                handler.give_up(db, job.ref_id, reason)
                queue.finish(db, job, "failed", reason)
        finally:
            active.discard(job.id)


def housekeeping() -> None:
    while not stopping.is_set():
        try:
            health.report_heartbeat(runner_client.health())
            with SessionLocal() as db:
                if active:
                    db.execute(update(Job).where(Job.id.in_(list(active))).values(heartbeat_at=now()))
                    db.commit()
                finish_due_attempts(db)
                queue.recover(db)
        except Exception:
            log.exception("housekeeping error")
        stopping.wait(5)


def main() -> None:
    setup_logging()
    settings = get_settings()
    settings.check_production()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stopping.set())
    lanes = ["judge"] * settings.judge_concurrency + ["ai"] * settings.ai_concurrency + ["mail"]
    threads = [threading.Thread(target=work, args=(lane,)) for lane in lanes]
    threads.append(threading.Thread(target=housekeeping))
    for thread in threads:
        thread.start()
    log.info("worker started with lanes %s", lanes)
    log.info("AI judge and test case assistant use %s", llm.describe())
    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
