"""The count of a `replicate` (LRM 11.5.1.1 a): a non-negative integer.

An enum, bool or other non-integer count is refused; so is a count that
folds to a negative constant. Only literals and `const` fields fold: a plain
field's initializer may change before the activity runs.
"""
import pytest

from ..test_helpers import parse_collect


def messages(body):
    code = """\
component pss_top {
  enum e_t { E0, E1 };
  action P { }
  action T {
    %s
  }
}
""" % body
    _, ms = parse_collect(code)
    return [m["message"] for m in ms]


@pytest.mark.parametrize("body", [
    "activity { replicate (-2) { do P; } }",
    "static const int N = -2; activity { replicate (N) { do P; } }",
])
def test_a_negative_constant_count_is_refused(body):
    assert messages(body) == [
        "replicate count is -2; it must not be negative (LRM 11.5.1.1 a)"]


@pytest.mark.parametrize("decl, kind", [
    ("rand e_t k;", "e_t"),
    ("rand bool k;", "bool"),
])
def test_a_non_integer_count_is_refused(decl, kind):
    ms = messages("%s activity { replicate (k) { do P; } }" % decl)
    assert len(ms) == 1, ms
    assert ms[0].startswith(
        "replicate count must be an integer expression (int or bit) "
        "(LRM 11.5.1.1 a)"), ms
    assert kind in ms[0], ms


@pytest.mark.parametrize("body", [
    "int n = -1; activity { replicate (n) { do P; } }",
    "rand bit[4] n; activity { replicate (n) { do P; } }",
    "rand int n; activity { replicate (n) { do P; } }",
    "static const int N = 2; activity { replicate (N + 1) { do P; } }",
    "activity { replicate (0) { do P; } }",
])
def test_an_integer_count_is_accepted(body):
    assert messages(body) == []
