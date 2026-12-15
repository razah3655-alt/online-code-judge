# Answer of Claude Code (Claude Opus 5.5)

Date: 2026-12-16. Task: `task.md`. Written before qwen3:4b got the task, and saved without later changes to the code.
This was not a blank start: the same session had already worked on the project's own runner and knew its earlier mistakes.

```python
"""Sandbox runner: every compile and every test case gets its own locked-down container."""
import io
import tarfile
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass

import docker
from docker.errors import APIError, NotFound
from docker.types import LogConfig, Ulimit
from docker.utils.socket import frames_iter

MB = 1024 * 1024
USER = "10001:10001"
client = docker.from_env()


@dataclass(frozen=True)
class Language:
    image: str
    source: str
    compile: list[str] | None
    run: list[str]
    memory_errors: tuple[bytes, ...] = ()


LANGUAGES = {
    "python": Language("python:3.12-slim", "main.py", None, ["python", "-B", "/work/box/main.py"], (b"MemoryError",)),
    "cpp": Language("gcc:13", "main.cpp", ["g++", "-O2", "-std=c++17", "-o", "/work/box/main", "/work/box/main.cpp"],
                    ["/work/box/main"], (b"std::bad_alloc",)),
    "java": Language("eclipse-temurin:21", "Main.java", ["javac", "-d", "/work/box", "/work/box/Main.java"],
                     ["java", "-Xmx{heap}m", "-cp", "/work/box", "Main"], (b"java.lang.OutOfMemoryError",)),
}


@dataclass
class Result:
    status: str  # ok, runtime_error, time_limit, memory_limit, output_limit
    exit_code: int
    stdout: bytes
    stderr: bytes
    seconds: float


def _options(volume: str, writable: bool, memory_mb: int) -> dict:
    return dict(
        stdin_open=True, network_mode="none", user=USER, read_only=True, cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"], mem_limit=memory_mb * MB, memswap_limit=memory_mb * MB,
        nano_cpus=1_000_000_000, pids_limit=64, ipc_mode="none",
        ulimits=[Ulimit(name="nofile", soft=128, hard=128), Ulimit(name="core", soft=0, hard=0),
                 Ulimit(name="fsize", soft=64 * MB, hard=64 * MB)],
        tmpfs={"/tmp": "size=64m,mode=1777,nosuid,nodev,noexec"},
        volumes={volume: {"bind": "/work", "mode": "rw" if writable else "ro"}},
        log_config=LogConfig(type="none"), environment={"HOME": "/tmp"}, labels={"judge": "sandbox"},
    )


def _remove(container) -> None:
    for attempt in range(5):
        try:
            return container.remove(force=True)
        except NotFound:
            return None
        except APIError:
            time.sleep(0.2 * (attempt + 1))


def _execute(image: str, command: list[str], volume: str, *, writable: bool, stdin: bytes, seconds: float,
             memory_mb: int, output_limit: int, memory_errors: tuple[bytes, ...] = ()) -> Result:
    container = client.containers.create(image, command, **_options(volume, writable, memory_mb))
    stopped: list[str] = []

    def stop(reason: str) -> None:
        if not stopped:
            stopped.append(reason)
        try:
            container.kill()
        except APIError:
            pass  # it has already ended

    try:
        stream = container.attach_socket(params={"stdin": 1, "stdout": 1, "stderr": 1, "stream": 1})
        container.start()
        began = time.monotonic()
        timer = threading.Timer(seconds, stop, args=("time_limit",))
        timer.start()

        def feed() -> None:
            try:
                stream._sock.sendall(stdin)
                stream._sock.shutdown(1)  # end of input
            except OSError:
                pass  # the program ended without reading everything

        threading.Thread(target=feed, daemon=True).start()
        out, total = {1: bytearray(), 2: bytearray()}, 0
        for channel, data in frames_iter(stream, tty=False):
            room = output_limit - total
            out[channel] += data[:room]
            total += len(data)
            if total > output_limit:
                stream.close()  # first stop reading, so that Docker does not wait for us during the kill
                stop("output_limit")
                break
        code = container.wait(timeout=10)["StatusCode"]
        timer.cancel()
        elapsed = time.monotonic() - began
        container.reload()
        oom = container.attrs["State"]["OOMKilled"]
        if stopped:
            status = stopped[0]
        elif oom or (code != 0 and any(error in out[2] for error in memory_errors)):
            status = "memory_limit"
        else:
            status = "ok" if code == 0 else "runtime_error"
        return Result(status, code, bytes(out[1]), bytes(out[2]), elapsed)
    finally:
        _remove(container)


@contextmanager
def workspace(language: Language, source: str):
    """A named volume for one submission. The source is copied in through the Docker API, never with a bind mount."""
    volume = client.volumes.create(name=f"judge-{uuid.uuid4().hex}", labels={"judge": "workspace"})
    try:
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w") as tar:
            folder = tarfile.TarInfo("box")
            folder.type, folder.mode, folder.uid, folder.gid = tarfile.DIRTYPE, 0o755, 10001, 10001
            tar.addfile(folder)
            data = source.encode()
            file = tarfile.TarInfo(f"box/{language.source}")
            file.size, file.mode, file.uid, file.gid = len(data), 0o644, 10001, 10001
            tar.addfile(file, io.BytesIO(data))
        carrier = client.containers.create(language.image, ["true"], network_mode="none",
                                           volumes={volume.name: {"bind": "/work", "mode": "rw"}})
        try:
            carrier.put_archive("/work", archive.getvalue())  # the carrier is never started
        finally:
            _remove(carrier)
        yield volume.name
    finally:
        volume.remove(force=True)


def judge(name: str, source: str, inputs: list[bytes], *, seconds: float = 2, memory_mb: int = 256,
          output_limit: int = MB) -> tuple[Result | None, list[Result]]:
    """Returns the compile result (None if the language has no compiler) and one result per input.
    Expected outputs are not a parameter: the caller compares them outside the sandbox."""
    language = LANGUAGES[name]
    with workspace(language, source) as volume:
        compiled = None
        if language.compile:
            compiled = _execute(language.image, language.compile, volume, writable=True, stdin=b"", seconds=20,
                                memory_mb=512, output_limit=64 * 1024)
            if compiled.status != "ok":
                return compiled, []
        command = [part.format(heap=memory_mb) for part in language.run]
        extra = 128 if name == "java" else 0  # the Java machine needs memory next to the heap
        return compiled, [
            _execute(language.image, command, volume, writable=False, stdin=data, seconds=seconds,
                     memory_mb=memory_mb + extra, output_limit=output_limit, memory_errors=language.memory_errors)
            for data in inputs
        ]
```
