"""Health of each part. The web app cannot reach the runner, so the worker reports for it through Redis."""
import json
import time

from sqlalchemy import text

from app.db import engine
from app.redis_client import client

HEARTBEAT_KEY = "worker:heartbeat"


def report_heartbeat(runner: dict) -> None:
    client.set(HEARTBEAT_KEY, json.dumps({"at": time.time(), "runner": runner}), ex=30)


def check() -> dict:
    parts = {"database": "down", "queue": "down", "worker": "down", "runner": "down"}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT version_num FROM alembic_version"))
        parts["database"] = "ok"
    except Exception:
        pass
    try:
        beat = client.get(HEARTBEAT_KEY)
        parts["queue"] = "ok"
        if beat:
            parts["worker"] = "ok"
            parts["runner"] = "ok" if json.loads(beat)["runner"].get("status") == "ok" else "down"
    except Exception:
        pass
    healthy = all(value == "ok" for value in parts.values())
    return {"status": "ok" if healthy else "degraded", **parts}
