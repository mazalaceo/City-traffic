"""Only the discrepancy named by a test may count as an expected failure."""
import pytest


class Reproduced(AssertionError):
    """The original wrong result was observed again."""


def bug(reason):
    return pytest.mark.xfail(strict=True, raises=Reproduced, reason=reason)


def check(actual, expected, observed):
    """A fix is an unexpected pass. A different wrong answer is a new failure."""
    if actual == expected:
        return
    assert actual == observed, f"New result {actual!r}, expected {expected!r}"
    raise Reproduced(f"got {actual!r}, expected {expected!r}")


def require_refusal(status):
    if status in ("FAIL", "INCONCLUSIVE"):
        return
    check(status, "refusal", "PASS")
