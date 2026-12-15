"""Small internal API in front of the sandbox. Only the worker can reach it, and it needs the shared token."""
import logging
import os
import secrets
import threading
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from docker.errors import DockerException
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from requests.exceptions import RequestException

from app import sandbox

TOKEN = os.environ["RUNNER_TOKEN"]
slots = threading.BoundedSemaphore(8)  # never more than this many sandboxes at once, whatever the callers do
Language = Literal["python", "cpp", "java"]
Workspace = Annotated[str, Field(pattern=r"^[a-z0-9_.-]+-work-[0-9a-f]{32}$")]


@asynccontextmanager
async def lifespan(_: FastAPI):
    sandbox.start()
    yield


def check_token(x_runner_token: Annotated[str, Header()] = "") -> None:
    if not secrets.compare_digest(x_runner_token.encode(), TOKEN.encode()):
        raise HTTPException(401, "wrong token")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
protected = [Depends(check_token)]


@app.exception_handler(sandbox.SandboxError)
@app.exception_handler(DockerException)
@app.exception_handler(RequestException)
def platform_fault(_: Request, error: Exception) -> JSONResponse:
    """A normal answer. An unhandled error would also cut the connection, and the next request on it would fail too."""
    logging.getLogger("runner").error("platform fault", exc_info=error)
    return JSONResponse({"detail": "platform fault"}, 503)


class CompileRequest(BaseModel):
    language: Language
    source: str = Field(max_length=200_000)


class RunRequest(BaseModel):
    workspace: Workspace
    language: Language
    stdin: str = Field(max_length=4_000_000)
    time_limit_ms: int = Field(ge=100, le=40_000)
    memory_limit_mb: int = Field(ge=16, le=1024)


class DeleteRequest(BaseModel):
    workspace: Workspace


def known(workspace: str) -> str:
    if workspace not in sandbox.workspaces:
        raise HTTPException(404, "unknown workspace")
    return workspace


@app.get("/health")
def health() -> dict:
    sandbox.client.ping()
    return {"status": "ok"}


@app.post("/compile", dependencies=protected)
def compile_source(body: CompileRequest) -> dict:
    with slots:
        return sandbox.compile_source(body.language, body.source)


@app.post("/run", dependencies=protected)
def run(body: RunRequest) -> dict:
    with slots:
        return sandbox.run_program(
            known(body.workspace), body.language, body.stdin, body.time_limit_ms, body.memory_limit_mb
        )


@app.post("/delete", dependencies=protected)
def delete(body: DeleteRequest) -> dict:
    sandbox.delete_workspace(known(body.workspace))
    return {"ok": True}
