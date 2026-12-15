"""Output comparison. It runs in the worker, never inside a sandbox."""
import re

NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def _lines(text: str) -> list[str]:
    """Lines without trailing spaces, and without empty lines at the end."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _close(expected: str, actual: str, tolerance: float) -> bool:
    if expected == actual:
        return True
    if not NUMBER.fullmatch(expected) or not NUMBER.fullmatch(actual):
        return False
    a, b = float(expected), float(actual)
    return abs(a - b) <= tolerance * max(1.0, abs(a))


def outputs_match(mode: str, expected: str, actual: str, tolerance: float = 1e-6) -> bool:
    if mode == "exact":
        return expected == actual
    if mode == "trailing":
        return _lines(expected) == _lines(actual)
    left, right = expected.split(), actual.split()
    if mode == "token":
        return left == right
    if mode == "float":
        return len(left) == len(right) and all(_close(a, b, tolerance) for a, b in zip(left, right))
    raise ValueError(f"unknown comparison mode {mode}")
