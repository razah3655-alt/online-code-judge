"""All marks are calculated here. Plain functions without a database, so they are easy to test and explain."""
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass
class ScoredCase:
    weight: float
    is_public: bool
    passed: bool


def test_case_fraction(cases: Sequence[ScoredCase], mode: str, public_cases_count: bool) -> float:
    """How much of the test case marks was earned, from 0 to 1."""
    if mode == "all":
        return 1.0 if cases and all(c.passed for c in cases) else 0.0
    counted = [c for c in cases if public_cases_count or not c.is_public]
    total = sum(c.weight for c in counted)
    return sum(c.weight for c in counted if c.passed) / total if total else 0.0


def combined_score(marks: float, fraction: float, ai_weight: int, ai_score: float | None) -> float:
    """Mix both judges with the teacher's weights. Without an AI score the test cases count for everything."""
    if ai_score is None or ai_weight == 0:
        return round(marks * fraction, 2)
    return round(marks * ((100 - ai_weight) * fraction + ai_weight * ai_score / 100) / 100, 2)


def counted_attempt(scores: Sequence[float], wrong: Sequence[bool], mode: str, penalty: float) -> tuple[int, float] | None:
    """Pick the submission that counts, in the order they were sent. Returns its index and the mark after penalties.

    Each wrong attempt before a submission takes the penalty off that submission.
    """
    if not scores:
        return None
    after = [max(0.0, round(score - penalty * sum(wrong[:i]), 2)) for i, score in enumerate(scores)]
    index = len(after) - 1 if mode == "last" else max(range(len(after)), key=lambda i: after[i])
    return index, after[index]
