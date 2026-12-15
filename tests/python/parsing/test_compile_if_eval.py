"""The compile-time evaluator of `compile if` conditions.

- `&&` and `||` are lazy (8.5.2): `compile has(X) && X == 1` is the guard for
  a constant that may not be declared (one given on a command line, say), and
  the right side must not be evaluated when the left decides.
- An enum item may be written unqualified where its enum is the expected type
  (7.5.1 i, 8.4.3): the right side of `==`/`!=` whose left side is of that
  enum, and an enum constant's initializer. The left side has none (ruling
  R22), as in the linker.
"""
import pytest

from ..test_helpers import parse_collect


def run(body):
    root, ms = parse_collect("package cfg_pkg {\n%s\n}\n" % body)
    errs = [m["message"] for m in ms if m["severity"] == "error"]
    return root, errs




@pytest.mark.parametrize("cond, taken", [
    ("compile has(OPT) && OPT == 1", False),
    ("!compile has(OPT) || OPT == 0", True),
    ("compile has(OPT) ? OPT == 1 : 0", False),
    ("compile has(K) && K == 4", True),
    ("compile has(K) || NOSUCH == 1", True),
])
def test_logical_operators_are_lazy(cond, taken):
    body = "const int K = 4;\ncompile if (%s) { const int N = 1; } else { const int N = 2; }" % cond
    _, errs = run(body)
    assert errs == []
    _, errs = run(body + "\ncompile assert (N == %d);" % (1 if taken else 2))
    assert errs == []


def test_an_undeclared_name_the_left_side_does_not_guard_is_reported():
    _, errs = run("compile if (compile has(OPT) || OPT == 1) { const int N = 1; }")
    assert len(errs) == 1
    assert "cannot be evaluated at compile time" in errs[0]


ENUM = """\
enum mode_e { MODE_OFF = 0, MODE_ON = 1 };
const mode_e CUR_MODE = MODE_OFF;
"""


@pytest.mark.parametrize("cond, taken", [
    ("CUR_MODE == MODE_OFF", True),
    ("CUR_MODE != MODE_OFF", False),
    ("CUR_MODE == MODE_ON", False),
    ("CUR_MODE == mode_e::MODE_OFF", True),
    ("mode_e::MODE_ON == CUR_MODE", False),
    ("(CUR_MODE == MODE_OFF) && (CUR_MODE != MODE_ON)", True),
])
def test_enum_items_in_a_condition(cond, taken):
    body = ENUM + ("compile if (%s) { const int N = 1; } else { const int N = 2; }\n"
                   "compile assert (N == %d);" % (cond, 1 if taken else 2))
    _, errs = run(body)
    assert errs == []


def test_an_unqualified_item_on_the_left_has_no_expected_type():
    _, errs = run(ENUM + "compile if (MODE_OFF == CUR_MODE) { const int N = 1; }")
    assert any("cannot be evaluated at compile time" in e for e in errs)
