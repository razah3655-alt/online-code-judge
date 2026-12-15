import pytest

from app.services import scoring
from app.services.scoring import ScoredCase

CASES = [ScoredCase(1, True, True), ScoredCase(1, False, True), ScoredCase(3, False, False)]


def test_partial_uses_weights_of_hidden_cases():
    assert scoring.test_case_fraction(CASES, "partial", False) == 0.25


def test_partial_can_include_public_cases():
    assert scoring.test_case_fraction(CASES, "partial", True) == 0.4


def test_all_or_nothing():
    assert scoring.test_case_fraction(CASES, "all", False) == 0
    assert scoring.test_case_fraction([ScoredCase(1, False, True)] * 3, "all", False) == 1
    assert scoring.test_case_fraction([], "all", False) == 0


def test_no_countable_cases_gives_zero():
    assert scoring.test_case_fraction([ScoredCase(1, True, True)], "partial", False) == 0


@pytest.mark.parametrize("fraction, weight, ai, expected", [
    (1.0, 20, 100, 10), (1.0, 20, 50, 9), (0.5, 20, 100, 6), (0.0, 20, 0, 0),
    (1.0, 0, 0, 10),      # weight 0 switches the AI part off
    (0.5, 20, None, 5),   # AI unavailable: test cases only
    (0.2, 100, 70, 7),
])
def test_final_score_combines_both_judges(fraction, weight, ai, expected):
    assert scoring.combined_score(10, fraction, weight, ai) == expected


def test_best_and_last_attempt():
    scores, wrong = [4, 10, 6], [True, False, True]
    assert scoring.counted_attempt(scores, wrong, "best", 0) == (1, 10)
    assert scoring.counted_attempt(scores, wrong, "last", 0) == (2, 6)


def test_penalty_counts_wrong_attempts_before_the_submission():
    assert scoring.counted_attempt([0, 0, 10], [True, True, False], "best", 2) == (2, 6)
    assert scoring.counted_attempt([1, 3], [True, True], "last", 5) == (1, 0)  # never below zero


def test_nothing_submitted():
    assert scoring.counted_attempt([], [], "best", 0) is None
