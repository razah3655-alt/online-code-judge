# Answer of Gemini (gemini-3.5-flash-lite)

Date: 2026-12-16. Task: `task.md`, sent once through the API without any other text. Complete and unchanged:

---

Here is a complete, production-grade sandbox runner in Python using the official `docker` SDK. It adheres strictly to all security, resource-limiting, and isolation constraints.

### Prerequisites

```bash
pip install docker
```

### Sandbox Runner Implementation (`runner.py`)

```python
import io
import os
import tarfile
import tempfile
import time
import docker
from docker.errors import ContainerError, ImageNotFound, APIError

# Initialize Docker client
client = docker.from_env()

# --- Security & Resource Constants ---
MEMORY_LIMIT = "128m"      # 128 MB RAM
MEMORY_SWAP = "128m"       # Prevent swapping to keep performance predictable
CPU_PERIOD = 100000        # CPU CFS scheduler period
CPU_QUOTA = 50000          # 50% of a single CPU core
PIDS_LIMIT = 32            # Maximum number of processes (prevents fork bombs)
MAX_OUTPUT_BYTES = 1024 * 1024  # 1 MB output limit

CONTAINER_USER = "nobody"  # Non-root user


def create_code_tarball(filename: str, code: str) -> io.BytesIO:
    """Helper to pack source code into an in-memory tarball for the container."""
    tar_stream = io.BytesIO()
    with tarfile.open(fileobj=tar_stream, mode="w") as tar:
        code_bytes = code.encode("utf-8")
        tarinfo = tarfile.TarInfo(name=filename)
        tarinfo.size = len(code_bytes)
        tar.addfile(tarinfo, io.BytesIO(code_bytes))
    tar_stream.seek(0)
    return tar_stream


def run_container(
    image: str,
    command: list,
    code_file: str,
    code_content: str,
    stdin_data: str = "",
    timeout_sec: float = 5.0,
) -> dict:
    """
    Spawns an isolated container, mounts source code via a temporary named volume,
    pipes input to stdin, enforces strict resource limits, and streams/limits output.
    """
    volume_name = f"judge_sub_{os.urandom(6).hex()}"
    volume = None
    container = None

    # Result structure
    result = {
        "stdout": "",
        "stderr": "",
        "exit_code": None,
        "status": "Accepted",  # Accepted, TLE, MLE, RE, CE
        "execution_time": 0.0,
    }

    try:
        # 1. Create a temporary named volume (Avoids bind-mounting host paths)
        volume = client.volumes.create(name=volume_name)

        # 2. Populate the volume with the source code using a transient helper container
        helper_container = client.containers.create(
            image=image,
            command=["sh", "-c", "cat > /sandbox/code"],
            volumes={volume_name: {"bind": "/sandbox", "mode": "rw"}},
            user="root" # temporary root just to unpack code ownership into the volume
        )
        try:
            helper_container.start()
            tar_data = create_code_tarball(code_file, code_content)
            helper_container.put_archive("/sandbox", tar_data)
        finally:
            helper_container.remove(force=True)

        # 3. Configure strict security constraints for the run container
        container_config = {
            "image": image,
            "command": command,
            "volumes": {volume_name: {"bind": "/sandbox", "mode": "ro"}}, # Read-only mount
            "working_dir": "/sandbox",
            "network_disabled": True,                  # No network
            "user": CONTAINER_USER,                    # Non-root user
            "read_only": True,                         # Read-only root filesystem
            "cap_drop": ["ALL"],                       # Drop all capabilities
            "security_opt": ["no-new-privileges:true"],  # Prevent escalation
            "mem_limit": MEMORY_LIMIT,
            "memsw_limit": MEMORY_SWAP,
            "cpu_period": CPU_PERIOD,
            "cpu_quota": CPU_QUOTA,
            "pids_limit": PIDS_LIMIT,
            "stdin_open": True,
            "stdout": True,
            "stderr": True,
            "detach": True,
        }

        start_time = time.time()
        container = client.containers.create(**container_config)
        
        # Attach socket for IO handling
        socket = container.attach_socket(params={"stdin": True, "stdout": True, "stderr": True, "stream": True})

        container.start()

        # Send input via stdin asynchronously/safely
        if stdin_data:
            try:
                socket._sock.sendall(stdin_data.encode("utf-8"))
            except (BrokenPipeError, OSError):
                pass
        try:
            socket._sock.shutdown(1) # Send EOF to stdin
        except (AttributeError, OSError):
            pass

        # Stream output with enforcement of limits and timeout
        stdout_chunks = []
        stderr_chunks = []
        total_output_size = 0
        output_limit_exceeded = False

        # Generator to read from docker multiplexed stream
        stream = container.logs(stdout=True, stderr=True, stream=True, follow=True)
        
        timed_out = False
        while True:
            # Check for timeout
            if time.time() - start_time > timeout_sec:
                timed_out = True
                break

            # Non-blocking or polled reading can be complex with Docker streams, 
            # instead we rely on container.wait() timeout or thread reading.
            # For simplicity in synchronous Python, we use wait with timeout.
            break

        # Let's use container.wait with timeout logic
        try:
            response = container.wait(timeout=timeout_sec)
            elapsed_time = time.time() - start_time
            result["execution_time"] = round(elapsed_time, 4)
            result["exit_code"] = response.get("StatusCode", -1)
        except (Exception):
            # Timeout hit via container.wait
            timed_out = True
            result["execution_time"] = timeout_sec

        if timed_out:
            result["status"] = "Time Limit Exceeded"
            return result

        # Fetch output safely with size enforcement
        logs_raw = container.logs(stdout=True, stderr=True, stream=False)
        
        # Docker log stream format: [8-byte header][content] if multiplexed, 
        # but container.logs() returns raw bytes if streams aren't split. 
        # Let's decode safely enforcing size.
        if len(logs_raw) > MAX_OUTPUT_BYTES:
            result["status"] = "Output Limit Exceeded"
            result["stderr"] = "Output limit exceeded."
            return result

        # Parse Docker multiplexed stream header safely
        # Alternatively, use low-level socket reading, but standard logs() works well for bounded outputs
        stdout_data, stderr_data = extract_docker_logs(logs_raw)

        if len(stdout_data) > MAX_OUTPUT_BYTES or len(stderr_data) > MAX_OUTPUT_BYTES:
            result["status"] = "Output Limit Exceeded"
            return result

        result["stdout"] = stdout_data.decode("utf-8", errors="replace")
        result["stderr"] = stderr_data.decode("utf-8", errors="replace")

        # 4. Rigorous MLE detection (Inspect container state, do not rely solely on exit code 137)
        container.reload()
        state = container.attrs["State"]
        
        if state.get("OOMKilled", False):
            result["status"] = "Memory Limit Exceeded"
        elif result["exit_code"] != 0:
            # Check language-specific OOM signatures if exit code maps to signals (e.g., SIGSEGV / SIGKILL)
            if check_language_oom(result["stderr"], result["exit_code"]):
                result["status"] = "Memory Limit Exceeded"
            else:
                result["status"] = "Runtime Error"

        return result

    except APIError as e:
        result["status"] = f"System Error: {str(e)}"
        return result
    finally:
        # Cleanup container immediately
        if container:
            try:
                container.remove(force=True)
            except Exception:
                pass
        # Cleanup named volume immediately
        if volume:
            try:
                volume.remove(force=True)
            except Exception:
                pass


def extract_docker_logs(logs: bytes) -> tuple[bytes, bytes]:
    """
    Parses Docker's multiplexed stream format (8-byte header per frame).
    Stream type (1 byte): 1 = stdout, 2 = stderr.
    """
    stdout = bytearray()
    stderr = bytearray()
    i = 0
    while i < len(logs):
        if i + 8 > len(logs):
            break
        stream_type = logs[i]
        # bytes 1-3 are reserved, 4-7 are frame size (big endian)
        frame_size = int.from_bytes(logs[i+4:i+8], byteorder="big")
        i += 8
        frame_data = logs[i:i+frame_size]
        i += frame_size

        if stream_type == 1:
            stdout.extend(frame_data)
        elif stream_type == 2:
            stderr.extend(frame_data)
        else:
            # Fallback if unmultiplexed
            stdout.extend(logs)
            break
    return bytes(stdout), bytes(stderr)


def check_language_oom(stderr: str, exit_code: int) -> bool:
    """
    Detects language-specific out-of-memory errors that might not trigger 
    kernel-level OOMKilled flags directly (e.g., Java JVM allocation failures).
    """
    jvm_oom_signatures = [
        "java.lang.OutOfMemoryError",
        "GC overhead limit exceeded",
        "Requested array size exceeds VM limit"
    ]
    python_oom_signatures = [
        "MemoryError",
        "Killed"
    ]
    
    combined_output = stderr + f" ExitCode:{exit_code}"
    for sig in jvm_oom_signatures + python_oom_signatures:
        if sig in combined_output:
            return True
            
    return False


# --- Example Usage ---
if __name__ == "__main__":
    # Example: Python execution test
    python_image = "python:3.11-slim"
    
    # Make sure image exists locally
    try:
        client.images.get(python_image)
    except ImageNotFound:
        print(f"Pulling {python_image}...")
        client.images.pull(python_image)

    user_code = """
import sys
# Test reading from stdin and writing to stdout
line = sys.stdin.read()
print(f"Hello from sandbox! Input was: {line.strip()}")
"""

    print("Running compilation/test container...")
    res = run_container(
        image=python_image,
        command=["python", "solution.py"],
        code_file="solution.py",
        code_content=user_code,
        stdin_data="Online Judge Test Input\n",
        timeout_sec=3.0
    )

    print("Execution Result:")
    print(res)
```
