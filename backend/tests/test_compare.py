import pytest

from app.services.compare import outputs_match


@pytest.mark.parametrize("mode, expected, actual, same", [
    ("exact", "1 2\n", "1 2\n", True),
    ("exact", "1 2\n", "1 2", False),
    ("trailing", "1 2\n3\n", "1 2  \n3\n\n\n", True),
    ("trailing", "1 2\n", "1 2\r\n", True),
    ("trailing", "1 2\n", "1  2\n", False),      # spaces in the middle matter
    ("trailing", "1\n2\n", "1\n\n2\n", False),   # so do empty lines in the middle
    ("trailing", "a\n", " a\n", False),
    ("trailing", "a\n", "A\n", False),
    ("trailing", "", "\n", True),
    ("token", "1 2\n3\n", "1\n2   3", True),
    ("token", "1 2 3", "1 2", False),
    ("token", "1.0", "1", False),
    ("float", "0.333333333", "0.3333333", True),
    ("float", "1000000000", "1000000001", True),  # relative tolerance for large numbers
    ("float", "1.0", "1.1", False),
    ("float", "yes 2", "yes 2.0000001", True),
    ("float", "yes 2", "no 2", False),
    ("float", "1 2", "1", False),
    ("float", "1.0", "nan", False),
    ("float", "1.0", "inf", False),
    ("float", "10", "1_0", False),                # Python's float() would accept this
])
def test_modes(mode, expected, actual, same):
    assert outputs_match(mode, expected, actual, 1e-6) is same


def test_unknown_mode_is_an_error():
    with pytest.raises(ValueError):
        outputs_match("magic", "", "")
