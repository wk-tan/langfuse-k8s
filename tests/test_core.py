import pytest

all_cases = [
    (1, 1, 2),
    (2, 2, 4),
    (3, 3, 6),
    (4, 4, 8),
]


@pytest.mark.parametrize("a, b, expected", all_cases)
def test_transform(a, b, expected):
    x = a + b
    assert x == expected
