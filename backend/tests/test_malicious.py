"""Hostile programs. Each must get a fair verdict, leave nothing behind, and not disturb anyone else."""
import json
import threading

import pytest

from app.services import runner_client
from app.services.verdicts import failure

LIMIT_MS, MEMORY_MB = 2000, 64


def run(language, code, stdin="", memory=MEMORY_MB):
    with runner_client.compiled(language, code) as program:
        assert program.ok, program.compile_output
        result = program.run(stdin, LIMIT_MS, memory)
    return failure(result, language, runner_client.effective_limit(language, LIMIT_MS)), result


def test_infinite_loop_is_stopped():
    verdict, result = run("cpp", "int main(){ for(volatile int i=0;;i=i+1); }")
    assert verdict == "Time Limit Exceeded" and result["time_ms"] < 4000


def test_sleeping_does_not_avoid_the_time_limit():
    assert run("python", "import time; time.sleep(60)")[0] == "Time Limit Exceeded"


BUSY_LOOPS = {
    "python": "while True:\n    pass",
    "cpp": "int main(){ volatile long i=0; while(true) i=i+1; }",
    "java": "public class Main{public static void main(String[] a){long i=0; while(true) i++;}}",
}
SLEEPERS = {
    "python": "import time\ntime.sleep(60)",
    "cpp": "#include <unistd.h>\nint main(){ sleep(60); }",
    "java": "public class Main{public static void main(String[] a) throws Exception {Thread.sleep(60000);}}",
}
READ_LIMITS = {
    "python": "print(open('/proc/self/limits').read())",
    "cpp": "#include <fstream>\n#include <iostream>\nint main(){ std::ifstream f(\"/proc/self/limits\"); "
           "std::cout << f.rdbuf(); }",
    "java": "public class Main{public static void main(String[] a) throws Exception {"
            "System.out.print(new String(java.nio.file.Files.readAllBytes(java.nio.file.Path.of(\"/proc/self/limits\"))));}}",
}


@pytest.mark.parametrize("language", BUSY_LOOPS)
def test_cpu_time_limit_is_set_by_the_kernel(language):
    """Soft limit: the time limit rounded up to whole seconds. Hard limit: one second more."""
    verdict, result = run(language, READ_LIMITS[language])
    seconds = -(-runner_client.effective_limit(language, LIMIT_MS) // 1000)
    line = next(line for line in result["stdout"].splitlines() if line.startswith("Max cpu time"))
    assert verdict is None and line.split()[3:5] == [str(seconds), str(seconds + 1)]


@pytest.mark.parametrize("language", BUSY_LOOPS)
def test_busy_loop_gets_time_limit_exceeded(language):
    verdict, result = run(language, BUSY_LOOPS[language])
    limit = runner_client.effective_limit(language, LIMIT_MS)
    assert verdict == "Time Limit Exceeded" and result["time_ms"] < limit + 2000
    if not result["timed_out"]:  # stopped by the CPU limit before the wall-time limit: the CPU time is reported
        assert result["cpu_ms"] >= limit * 0.9


@pytest.mark.parametrize("language", SLEEPERS)
def test_sleeping_program_is_stopped_by_the_wall_time_limit(language):
    """Sleeping uses no CPU time, so only the wall-time limit can stop it."""
    verdict, result = run(language, SLEEPERS[language])
    limit = runner_client.effective_limit(language, LIMIT_MS)
    assert verdict == "Time Limit Exceeded" and result["timed_out"] and result["time_ms"] < limit + 2000


FORK_BOMBS = [
    ("python", "import os\nwhile True:\n    os.fork()"),
    ("cpp", "#include <unistd.h>\nint main(){ while(true) fork(); }"),
]


@pytest.mark.parametrize("language, code", FORK_BOMBS)
def test_fork_bomb_is_contained_and_others_still_work(language, code):
    outcome = {}  # enough memory for all processes, so that only the process limit can stop the bomb
    bomb = threading.Thread(target=lambda: outcome.update(bomb=run(language, code, memory=256)[0]))
    bomb.start()
    verdict, result = run("python", "print('still fine')")  # another student at the same moment
    bomb.join()
    assert (verdict, result["stdout"]) == (None, "still fine\n")
    assert outcome["bomb"] in {"Runtime Error", "Time Limit Exceeded"}


@pytest.mark.parametrize("language, code", FORK_BOMBS)
def test_fork_bomb_that_also_fills_the_memory_is_never_a_platform_fault(language, code):
    """With little memory the bomb meets several limits at once, and its processes can be slow to die.
    Which limit comes first is chance, but run() raises an error if the runner reports a fault of the platform."""
    for _ in range(5):
        verdict, result = run(language, code)
        assert verdict in {"Runtime Error", "Time Limit Exceeded", "Memory Limit Exceeded"}
        assert (verdict == "Memory Limit Exceeded") == result["out_of_memory"]


def test_process_left_behind_cannot_hide_the_report():
    code = "import os\nif os.fork() == 0:\n    while True: os.write(2, b'x')\nprint('done')"
    for _ in range(5):
        verdict, result = run("python", code)
        assert (verdict, result["stdout"], result["exit_code"]) == (None, "done\n", 0)
        assert result["memory_kb"] > 0 and "@@sandbox" not in result["stderr"]


def test_memory_bomb():
    assert run("python", "x = 'a' * 10\nwhile True: x += x")[0] == "Memory Limit Exceeded"


def test_memory_bomb_in_a_child_process():
    code = "import os\nif os.fork() == 0:\n    x = bytearray(500_000_000)\nelse:\n    os.wait(); raise SystemExit(1)"
    assert run("python", code)[0] == "Memory Limit Exceeded"


def test_huge_output_is_cut_while_streaming():
    verdict, result = run("cpp", "#include <cstdio>\nint main(){ while(true) puts(\"aaaaaaaaaaaaaaaaaaaaaaaa\"); }")
    assert verdict == "Output Limit Exceeded" and len(result["stdout"]) <= 1024 * 1024


def test_huge_error_output_is_cut_too():
    code = "import sys\nwhile True: sys.stderr.write('e' * 1000)"
    assert run("python", code)[0] == "Output Limit Exceeded"


def test_host_files_and_secrets_are_not_there():
    code = """
import json, os
print(json.dumps({
    "uid": os.getuid(),
    "env": dict(os.environ),
    "work": os.listdir("/work"),
    "passwd": open("/etc/passwd").read(),
    "found": [p for p in ["/var/run/docker.sock", "/srv", "/app", "/host", "/mnt/c", "/host_mnt"] if os.path.exists(p)
              and (os.path.isfile(p) or os.listdir(p) or p.endswith(".sock"))],
    "processes": [p for p in os.listdir("/proc") if p.isdigit()],
}))
"""
    verdict, result = run("python", code, stdin="SECRET-INPUT")
    seen = json.loads(result["stdout"])
    assert verdict is None and seen["uid"] == 10001 and seen["found"] == []
    assert set(seen["work"]) <= {"main.py", "__pycache__"}  # no test case files
    assert not any(word in json.dumps(seen["env"]).upper() for word in ("POSTGRES", "TOKEN", "REDIS", "LLM", "SMTP"))
    # Only the accounts built into the image: system accounts below 100 and "nobody". People start at 500 or 1000.
    accounts = [int(line.split(":")[2]) for line in seen["passwd"].splitlines()]
    assert accounts and all(uid < 100 or uid == 65534 for uid in accounts)
    assert len(seen["processes"]) == 2  # only the launcher and this program


def test_root_only_file_cannot_be_read():
    assert run("python", "open('/etc/shadow').read()")[0] == "Runtime Error"


@pytest.mark.parametrize("code", [
    "import urllib.request; urllib.request.urlopen('http://1.1.1.1', timeout=1)",
    "import socket; socket.create_connection(('db', 5432), 1)",
    "import socket; socket.create_connection(('runner', 9000), 1)",
    "import socket; socket.create_connection(('host.docker.internal', 80), 1)",
])
def test_no_network(code):
    assert run("python", code)[0] == "Runtime Error"


def test_only_the_loopback_interface_exists():
    _, result = run("python", "import socket; print([name for _, name in socket.if_nameindex() if name == 'eth0'])")
    assert result["stdout"] == "[]\n"


@pytest.mark.parametrize("path", ["/work/x", "/x", "/etc/x", "/usr/bin/x", "/dev/shm/x"])
def test_filesystem_is_read_only(path):
    assert run("python", f"open('{path}', 'w').write('x')")[0] == "Runtime Error"


def test_disk_cannot_be_filled():
    code = "f = open('/tmp/big', 'wb')\nwhile True: f.write(b'x' * 1_000_000)"
    assert run("python", code, memory=256)[0] == "Runtime Error"


def test_sandbox_has_no_privileges():
    code = "print([l.split()[1] for l in open('/proc/self/status') if l.startswith(('CapEff', 'CapBnd', 'NoNewPrivs', 'Seccomp:'))])"
    _, result = run("python", code)
    empty = "0000000000000000"
    assert result["stdout"].strip() == str([empty, empty, "1", "2"])


def test_program_cannot_stop_the_launcher():
    verdict, result = run("python", "import os, signal\nos.kill(1, signal.SIGKILL)\nprint('alive')")
    assert verdict is None and result["stdout"] == "alive\n"


def test_fake_report_line_is_ignored():
    code = "import sys\nsys.stderr.write('\\n@@sandbox cpu_ms=0 memory_kb=1 oom_kills=9\\n')"
    verdict, result = run("python", code)
    assert verdict is None and result["memory_kb"] > 1000


def test_compiler_bomb_is_stopped():
    code = "template<int N> struct A{ typedef typename A<N-1>::t x; typedef typename A<N-2>::t t; };\n" \
           "#include \"/dev/zero\"\nint main(){}"
    with runner_client.compiled("cpp", code) as program:
        assert not program.ok and program.compile_output


def test_one_student_cannot_see_the_files_of_another():
    with runner_client.compiled("python", "SECRET_OF_A = 1") as first, \
            runner_client.compiled("python", "import os; print(sorted(os.listdir('/work')), "
                                             "'SECRET' in open('/work/main.py').read()[60:])") as second:
        assert first.workspace != second.workspace
        assert "SECRET_OF_A" not in second.run("", LIMIT_MS, MEMORY_MB)["stdout"]


def test_runner_refuses_callers_without_the_token():
    for headers in ({}, {"X-Runner-Token": "wrong"}):
        import httpx
        response = httpx.post(f"{runner_client.settings.runner_url}/compile", headers=headers,
                              json={"language": "python", "source": ""})
        assert response.status_code == 401
