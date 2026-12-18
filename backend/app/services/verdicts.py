"""Turns what the runner measured into a verdict."""

ACCEPTED = "Accepted"
WRONG = "Wrong Answer"
COMPILE = "Compilation Error"
RUNTIME = "Runtime Error"
TIME = "Time Limit Exceeded"
MEMORY = "Memory Limit Exceeded"
OUTPUT = "Output Limit Exceeded"
INTERNAL = "Internal Error"
EXECUTED = "Executed"  # custom input in Run: there is no expected output to compare with

CPU_SIGNAL_EXIT = 128 + 24  # killed by SIGXCPU: the kernel's CPU-time limit of the sandbox
MEMORY_MESSAGES = {"python": "MemoryError", "cpp": "std::bad_alloc", "java": "java.lang.OutOfMemoryError"}


def failure(result: dict, language: str, time_limit_ms: int) -> str | None:
    """The verdict of a run that failed, or None if the output can be compared."""
    if result["output_exceeded"]:
        return OUTPUT
    failed = result["exit_code"] != 0
    # Exit code 137 alone only says "killed". Memory is blamed only with proof from the kernel or the language.
    if result["out_of_memory"] or (failed and MEMORY_MESSAGES[language] in result["stdout"][-2000:] + result["stderr"]):
        return MEMORY
    # Two limits: wall time (also catches a program that sleeps or waits) and CPU time (measured by the launcher).
    if result["timed_out"] or result["time_ms"] > time_limit_ms:
        return TIME
    if result.get("cpu_ms", 0) > time_limit_ms or result["exit_code"] == CPU_SIGNAL_EXIT:
        return TIME
    return RUNTIME if failed else None


def overall(verdicts: list[str]) -> str:
    """Accepted if everything passed, otherwise the verdict of the first failed test case."""
    return next((v for v in verdicts if v != ACCEPTED), ACCEPTED)
