import pytest

from app.services import verdicts

GOOD = {"exit_code": 0, "stdout": "", "stderr": "", "time_ms": 10, "timed_out": False, "output_exceeded": False,
        "out_of_memory": False}


@pytest.mark.parametrize("change, language, expected", [
    ({}, "python", None),
    ({"exit_code": 1}, "python", "Runtime Error"),
    ({"exit_code": 139}, "cpp", "Runtime Error"),
    ({"time_ms": 1001}, "python", "Time Limit Exceeded"),
    ({"timed_out": True, "exit_code": 137}, "python", "Time Limit Exceeded"),
    ({"cpu_ms": 1001}, "python", "Time Limit Exceeded"),  # CPU time over the limit, even if the wall time was not
    ({"cpu_ms": 1000, "exit_code": 152}, "java", "Time Limit Exceeded"),  # stopped by the kernel's CPU limit
    ({"cpu_ms": 3000, "exit_code": 137}, "cpp", "Time Limit Exceeded"),  # ignored SIGXCPU, killed at the hard limit
    ({"out_of_memory": True, "exit_code": 137}, "cpp", "Memory Limit Exceeded"),
    ({"exit_code": 137}, "cpp", "Runtime Error"),  # 137 alone does not prove a memory problem
    ({"exit_code": 1, "stderr": "MemoryError"}, "python", "Memory Limit Exceeded"),
    ({"exit_code": 134, "stderr": "what():  std::bad_alloc"}, "cpp", "Memory Limit Exceeded"),
    ({"exit_code": 3, "stdout": "Terminating due to java.lang.OutOfMemoryError: Java heap space"}, "java",
     "Memory Limit Exceeded"),
    ({"exit_code": 0, "stderr": "MemoryError"}, "python", None),  # printed, but the program did not fail
    ({"output_exceeded": True, "timed_out": True, "exit_code": 137}, "python", "Output Limit Exceeded"),
])
def test_mapping(change, language, expected):
    assert verdicts.failure({**GOOD, **change}, language, 1000) == expected


def test_overall_is_the_first_failure():
    assert verdicts.overall(["Accepted", "Accepted"]) == "Accepted"
    assert verdicts.overall(["Accepted", "Runtime Error", "Wrong Answer"]) == "Runtime Error"
