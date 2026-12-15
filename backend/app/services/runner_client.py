"""HTTP client for the runner service. Only the worker uses it."""
from collections.abc import Iterator
from contextlib import contextmanager

import httpx

from app.config import get_settings
from app.languages import LANGUAGES

settings = get_settings()
http = httpx.Client(
    base_url=settings.runner_url,
    headers={"X-Runner-Token": settings.runner_token},
    timeout=httpx.Timeout(180, connect=5),
    limits=httpx.Limits(max_connections=50),
    trust_env=False,
)


def health() -> dict:
    try:
        return http.get("/health", timeout=5).json()
    except (httpx.HTTPError, ValueError):
        return {"status": "down"}


def _post(path: str, body: dict) -> dict:
    response = http.post(path, json=body)
    response.raise_for_status()  # a platform fault: the job is retried and never blamed on the student
    return response.json()


class Program:
    """A compiled program. ok is False when the compiler refused the code."""

    def __init__(self, language: str, compiled: dict):
        self.language = language
        self.ok: bool = compiled["ok"]
        self.compile_output: str = clean(compiled["output"])
        self.workspace: str | None = compiled["workspace"]

    def run(self, stdin: str, time_limit_ms: int, memory_limit_mb: int) -> dict:
        result = _post("/run", {
            "workspace": self.workspace, "language": self.language, "stdin": stdin,
            "time_limit_ms": effective_limit(self.language, time_limit_ms), "memory_limit_mb": memory_limit_mb,
        })
        return {**result, "stdout": clean(result["stdout"]), "stderr": clean(result["stderr"])}


@contextmanager
def compiled(language: str, source: str) -> Iterator[Program]:
    program = Program(language, _post("/compile", {"language": language, "source": source}))
    try:
        yield program
    finally:
        if program.workspace:
            try:
                _post("/delete", {"workspace": program.workspace})
            except httpx.HTTPError:
                pass  # the runner removes old workspaces by itself


def effective_limit(language: str, time_limit_ms: int) -> int:
    return time_limit_ms * LANGUAGES[language]["time_factor"]


def clean(text: str) -> str:
    return text.replace("\x00", "�")  # PostgreSQL cannot store null characters
