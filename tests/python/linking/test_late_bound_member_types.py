"""A member's type declared after the code that reaches through it.

Declarations are order-independent (18.2): a component declared before a
package of types, and extended after it, has the extension's bodies resolved
where the component is -- before the package's struct fields have their types
bound. Paths through such a field were already retried once every type is
bound (deferUntilTypesBound); two places decided early instead:

- a loop iterator took no type, its collection's element type not being
  bound yet, so `it.val` was "not a composite scope";
- the left side of `==` had no type yet, so a bare item on the right had no
  expected type, and was reported as an item where none is expected (PSS130).

Each case is held to the same model with the package declared first.
"""
import pytest

from ..test_helpers import parse_collect


HEAD_LATE = "component dev_c { }\n"

TYPES = """\
package types_pkg {
    enum  state_e { INITIAL, RANDOMIZED };
    enum  other_e { O_A, O_B };
    struct item_s { rand bit[32] val; rand state_e st; }
    struct cfg_s  { list<item_s> items; rand item_s a; rand item_s arr[4]; }
}
"""


def model(body, late=True):
    ext = """\
extend component dev_c {
    import types_pkg::*;
    action probe_a {
        rand cfg_s c;
        bit[32] r;
        %s
    }
}
""" % body
    if late:
        return HEAD_LATE + TYPES + ext
    return TYPES + HEAD_LATE + ext


def errors(code):
    _, ms = parse_collect(code)
    return [(m.get("code"), m["message"]) for m in ms if m["severity"] == "error"]


ACCEPTED = [
    "exec post_solve { foreach (it : c.items[i]) { r = it.val; } }",
    "exec post_solve { foreach (it : c.items) { r = it.val; } }",
    "exec post_solve { foreach (it : c.arr[i]) { r = it.val; } }",
    "constraint foreach (it : c.items[i]) { it.val == 1; }",
    "constraint foreach (it : c.arr) { it.st == RANDOMIZED; }",
    "constraint c.a.st == RANDOMIZED;",
    "constraint c.a.st != INITIAL;",
    "constraint c.a.st == state_e::RANDOMIZED;",
]


@pytest.mark.parametrize("late", [True, False], ids=["late", "early"])
@pytest.mark.parametrize("body", ACCEPTED)
def test_order_does_not_matter(body, late):
    assert errors(model(body, late)) == []


@pytest.mark.parametrize("late", [True, False], ids=["late", "early"])
def test_item_of_another_enum_is_still_reported(late):
    # The decision is deferred, not dropped: once the left side is typed, an
    # item of a different enum is reported as before.
    errs = errors(model("constraint c.a.st == O_B;", late))
    assert len(errs) == 1
    assert errs[0][0] == "PSS130"
    assert "'state_e' is expected, but it is an item of 'other_e'" in errs[0][1]


@pytest.mark.parametrize("late", [True, False], ids=["late", "early"])
def test_unknown_member_through_iterator_is_still_reported(late):
    errs = errors(model(
        "exec post_solve { foreach (it : c.items[i]) { r = it.nosuch; } }", late))
    assert len(errs) == 1
    assert "nosuch" in errs[0][1]
