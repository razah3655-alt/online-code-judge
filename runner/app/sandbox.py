"""Starts one locked-down container per compile and per test case, and always removes it.

This module reports facts only (exit code, time, out-of-memory, ...). It is never told the expected output:
the worker compares the results outside the sandbox.
"""
import io
import logging
import math
import os
import re
import selectors
import socket
import tarfile
import threading
import time
import uuid
from datetime import datetime

import docker
from docker.errors import APIError, NotFound
from docker.types import LogConfig, Ulimit
from requests.exceptions import RequestException

log = logging.getLogger("runner")
client = docker.from_env(timeout=60, max_pool_size=40)

OWNER = os.environ["SANDBOX_OWNER"]
IMAGE_PREFIX = os.environ["SANDBOX_IMAGE_PREFIX"]
LABELS = {"online-judge.owner": OWNER}
MB = 1024 * 1024

OUTPUT_LIMIT = 1 * MB  # stdout and stderr together
COMPILE_SECONDS = 20
COMPILE_MEMORY_MB = 768
PROCESS_LIMIT = 64
WORKSPACE_LIFETIME = 900  # seconds; only matters if the worker dies and never asks for the cleanup

LANGUAGES = {
    "python": {
        "file": "main.py",
        "compile": ["python3", "-m", "py_compile", "main.py"],
        "run": ["python3", "/work/main.py"],
        "extra_memory_mb": 0,
    },
    "cpp": {
        "file": "main.cpp",
        "compile": ["g++", "-O2", "-std=c++17", "-o", "main", "main.cpp"],
        "run": ["/work/main"],
        "extra_memory_mb": 0,
    },
    "java": {
        "file": "Main.java",
        "compile": ["javac", "-J-Xmx512m", "-encoding", "UTF-8", "Main.java"],
        # The heap gets the memory limit of the problem. The Java machine itself needs some memory on top of that.
        "run": ["java", "-XX:+UseSerialGC", "-XX:-UsePerfData", "-XX:+ExitOnOutOfMemoryError", "-Xss64m",
                "-Xmx{memory}m", "-cp", "/work", "Main"],
        "extra_memory_mb": 128,
    },
}
REPORT = re.compile(rb"\n@@sandbox cpu_ms=(\d+) memory_kb=(\d+) oom_kills=(\d+)\n$")

workspaces: dict[str, float] = {}  # volume name -> time it was created
unremoved: set[str] = set()  # ids of containers that Docker could not remove yet; cleanup_loop tries again


class SandboxError(Exception):
    """A fault of the platform, never of the student. The worker tries again."""


def cpu_seconds(time_limit_ms: int) -> int:
    """The kernel counts CPU time in whole seconds. A program that uses more gets SIGXCPU, and SIGKILL one second
    later if it ignores that signal. The worker also compares the exact CPU time with the limit."""
    return math.ceil(time_limit_ms / 1000)


def sandbox_options(image: str, command: list[str], volume: str, writable: bool, memory_mb: int, tmp_mb: int,
                    cpu_limit_s: int) -> dict:
    """Every restriction in one place. The wall-time limit is enforced separately, in execute()."""
    return dict(
        image=f"{IMAGE_PREFIX}-{image}",
        command=command,
        stdin_open=True,
        network_mode="none",
        user="10001:10001",
        read_only=True,
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],  # Docker's default seccomp filter stays active as well
        mem_limit=memory_mb * MB,
        memswap_limit=memory_mb * MB,  # equal to mem_limit, so there is no swap
        nano_cpus=1_000_000_000,  # one CPU
        pids_limit=PROCESS_LIMIT,
        ulimits=[Ulimit(name="cpu", soft=cpu_limit_s, hard=cpu_limit_s + 1),
                 Ulimit(name="nofile", soft=128, hard=128), Ulimit(name="core", soft=0, hard=0),
                 Ulimit(name="fsize", soft=64 * MB, hard=64 * MB), Ulimit(name="stack", soft=64 * MB, hard=64 * MB)],
        ipc_mode="none",
        tmpfs={"/tmp": f"size={tmp_mb}m,mode=1777,noexec,nosuid,nodev"},
        volumes={volume: {"bind": "/work", "mode": "rw" if writable else "ro"}},
        log_config=LogConfig(type="none"),  # output is streamed to us and never written to the host's disk
        hostname="sandbox",
        labels=LABELS,
    )


def exchange(stream: socket.socket, stdin: bytes, deadline: float) -> tuple[bytes, bytes, str]:
    """Feed stdin and collect output at the same time. Returns stdout, stderr and why it ended.

    Docker sends output in frames: 1 byte for the stream (1 = stdout, 2 = stderr), 3 empty bytes, 4 bytes length, data.
    """
    output = {1: bytearray(), 2: bytearray()}
    buffer = bytearray()
    waiting = memoryview(stdin)
    stream.setblocking(False)
    events = selectors.EVENT_READ | selectors.EVENT_WRITE
    with selectors.DefaultSelector() as selector:
        selector.register(stream, events)
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return bytes(output[1]), bytes(output[2]), "timeout"
            for _, ready in selector.select(left):
                if ready & selectors.EVENT_WRITE:
                    try:
                        waiting = waiting[stream.send(waiting[:65536]):] if waiting else waiting
                        if not waiting:
                            stream.shutdown(socket.SHUT_WR)  # end of input
                            selector.modify(stream, selectors.EVENT_READ)
                    except OSError:  # the program ended without reading all of its input
                        selector.modify(stream, selectors.EVENT_READ)
                if ready & selectors.EVENT_READ:
                    try:
                        data = stream.recv(65536)
                    except BlockingIOError:
                        continue
                    except ConnectionResetError:
                        data = b""
                    if not data:
                        return bytes(output[1]), bytes(output[2]), "finished"
                    buffer += data
                    while len(buffer) >= 8:
                        size = int.from_bytes(buffer[4:8], "big")
                        if len(buffer) < 8 + size:
                            break
                        output[2 if buffer[0] == 2 else 1] += buffer[8:8 + size]
                        del buffer[:8 + size]
                    if len(output[1]) + len(output[2]) + len(buffer) > OUTPUT_LIMIT:
                        return bytes(output[1][:OUTPUT_LIMIT]), bytes(output[2][:OUTPUT_LIMIT]), "output"


def seconds_between(started: str, finished: str) -> float:
    def parse(value: str) -> datetime:  # Docker writes nanoseconds, Python reads microseconds
        return datetime.fromisoformat(re.sub(r"(\.\d{6})\d*", r"\1", value).replace("Z", "+00:00"))

    return max(0.0, (parse(finished) - parse(started)).total_seconds())


def remove_container(container_id: str) -> None:
    try:
        client.api.remove_container(container_id, force=True, v=True)
    except NotFound:
        pass
    except (APIError, RequestException):
        log.warning("container %s could not be removed yet", container_id[:12])
        unremoved.add(container_id)
        return
    unremoved.discard(container_id)


def execute(options: dict, stdin: bytes, seconds: float, files: bytes | None = None) -> dict:
    container = client.containers.create(**options)
    try:
        if files:
            container.put_archive("/work", files)
        attached = client.api.attach_socket(
            container.id, params={"stdin": 1, "stdout": 1, "stderr": 1, "stream": 1}
        )
        stream = attached._sock
        try:
            container.start()
            started = time.monotonic()
            # A little more than the limit, because the exact time is measured from Docker's own timestamps below.
            stdout, stderr, ended = exchange(stream, stdin, started + seconds + 0.3)
            elapsed_ms = round((time.monotonic() - started) * 1000)
            if ended != "finished":
                # Hang up first. Docker finishes writing pending output before it completes a kill, so with a
                # connection that nobody reads any more the kill would hang.
                stream.shutdown(socket.SHUT_RDWR)
                try:
                    container.kill()
                except (APIError, RequestException):
                    pass  # it ended by itself at the same moment, or it is dying slowly, see below
        finally:
            stream.close()
            attached.close()
        try:
            container.wait(timeout=30 if ended == "finished" else 2)
        except RequestException:
            if ended == "finished":
                raise
        container.reload()
        state = container.attrs["State"]
        time_ms = round(seconds_between(state["StartedAt"], state["FinishedAt"]) * 1000)
        dying = state["Running"]
        if dying:
            # A fork bomb that filled its memory can need many seconds to die after the kill. We stopped it, so
            # the facts are known and the verdict does not have to wait. cleanup_loop removes the container.
            state["ExitCode"], time_ms = 137, elapsed_ms
            unremoved.add(container.id)
    except BaseException:
        remove_container(container.id)
        raise
    if not dying:
        remove_container(container.id)

    report = REPORT.search(stderr)
    if report:
        stderr = stderr[: report.start()]
    if ended == "finished" and not report and not state["OOMKilled"] and state["ExitCode"] not in (0, 137):
        raise SandboxError("the sandbox did not start correctly")
    return {
        "exit_code": state["ExitCode"],
        "stdout": stdout.decode("utf-8", "replace"),
        "stderr": stderr.decode("utf-8", "replace"),
        "time_ms": time_ms,
        "memory_kb": int(report[2]) if report else 0,
        "cpu_ms": int(report[1]) if report else 0,
        "timed_out": ended == "timeout",
        "output_exceeded": ended == "output",
        "out_of_memory": bool(state["OOMKilled"] or (report and int(report[3]) > 0)),
    }


def pack(name: str, content: str) -> bytes:
    data = content.encode("utf-8", "replace")
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.uid, info.gid = len(data), 0o644, 10001, 10001
        tar.addfile(info, io.BytesIO(data))
    return archive.getvalue()


def compile_source(language: str, source: str) -> dict:
    """Create the workspace volume, put the source in it and compile it there."""
    spec = LANGUAGES[language]
    volume = f"{OWNER}-work-{uuid.uuid4().hex}"
    workspaces[volume] = time.time()
    client.volumes.create(volume, labels=LABELS)
    try:
        options = sandbox_options(language, spec["compile"], volume, True, COMPILE_MEMORY_MB, tmp_mb=128,
                                  cpu_limit_s=COMPILE_SECONDS)
        result = execute(options, b"", COMPILE_SECONDS, pack(spec["file"], source))
    except BaseException:
        delete_workspace(volume)
        raise
    message = (result["stderr"] + result["stdout"]).strip()[:20_000]
    if result["timed_out"]:
        message = f"Compilation took longer than {COMPILE_SECONDS} seconds."
    elif result["out_of_memory"]:
        message = "Compilation used too much memory."
    elif result["output_exceeded"]:
        message = "The compiler printed too many messages."
    ok = result["exit_code"] == 0 and not result["timed_out"] and not result["output_exceeded"]
    if not ok:
        delete_workspace(volume)
    return {"ok": ok, "workspace": volume if ok else None, "output": message}


def run_program(volume: str, language: str, stdin: str, time_limit_ms: int, memory_limit_mb: int) -> dict:
    spec = LANGUAGES[language]
    command = [part.format(memory=memory_limit_mb) for part in spec["run"]]
    options = sandbox_options(language, command, volume, False, memory_limit_mb + spec["extra_memory_mb"], tmp_mb=16,
                              cpu_limit_s=cpu_seconds(time_limit_ms))
    return execute(options, stdin.encode("utf-8", "replace"), time_limit_ms / 1000)


def delete_workspace(volume: str) -> None:
    try:
        client.volumes.get(volume).remove(force=True)
    except NotFound:
        pass
    except (APIError, RequestException):
        log.warning("volume %s could not be removed yet", volume)  # a dying container still uses it
        workspaces[volume] = 0  # old enough for cleanup_loop, which tries again
        return
    workspaces.pop(volume, None)


def remove_leftovers() -> None:
    """At start-up nothing can be in use, so everything with our label is left over from a crash."""
    labels = {"label": f"online-judge.owner={OWNER}"}
    for container in client.containers.list(all=True, filters=labels):
        remove_container(container.id)
    for volume in client.volumes.list(filters=labels):
        delete_workspace(volume.name)


def cleanup_loop() -> None:
    while True:
        time.sleep(60)
        for container_id in list(unremoved):
            remove_container(container_id)
        for volume, created in list(workspaces.items()):
            if time.time() - created > WORKSPACE_LIFETIME:
                delete_workspace(volume)


def start() -> None:
    remove_leftovers()
    threading.Thread(target=cleanup_loop, daemon=True).start()
