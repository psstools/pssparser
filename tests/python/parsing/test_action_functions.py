"""Functions declared in an action: a pssc extension (not in LRM B.5).

Template-method test fixtures: a base action defines the flow in its exec
body and derived actions override steps.  The parser accepts a
``function_decl`` as an ``action_body_item``; the linker scopes the
function's body in the action, so it sees the action's fields, inherited
functions and ``super``.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from test_helpers import assert_marker, assert_no_marker, parse_collect


TEMPLATE = """
component pss_top {
    abstract action base_a {
        rand int in [0..7] ch;
        function void arrange() { ch = 2; }
        function void act();
        function int count(int n) { return n + ch; }
        exec body { arrange(); act(); }
    }
    action d_a : base_a {
        function void act() { super.arrange(); arrange(); ch = count(1); }
    }
}
"""


def _errors(markers):
    return [m for m in markers if m.get("severity") == "error"]


def test_action_functions_parse_and_link():
    root, markers = parse_collect(TEMPLATE)
    assert root is not None
    assert _errors(markers) == []


def test_action_function_body_is_scoped_in_the_action():
    src = TEMPLATE.replace("ch = count(1);", "ch = count(1); nosuch();")
    assert_marker(src, marker_id="PSS002", severity="error",
                  text="unknown identifier 'nosuch'")


def test_exec_body_calls_an_unknown_function():
    src = TEMPLATE.replace("arrange(); act(); }", "arrange(); act(); nosuch(); }")
    assert_marker(src, marker_id="PSS002", severity="error",
                  text="unknown identifier 'nosuch'")


def test_two_definitions_in_one_action_are_a_duplicate():
    src = TEMPLATE.replace(
        "function void act();",
        "function void act();\n        function void arrange() { }")
    root, markers = parse_collect(src)
    assert _errors(markers), "a second 'arrange' in base_a must be reported"


def test_each_action_function_is_a_portability_warning():
    # One LINT412 per declaration: three in base_a (the prototype too), one in d_a.
    m = assert_marker(TEMPLATE, marker_id="LINT412", severity="warning",
                      text="function 'arrange' is declared in action 'base_a'")
    assert "pssc extension" in m["message"]
    assert_marker(TEMPLATE, marker_id="LINT412", count=4)


def test_component_function_is_not_warned():
    src = "component pss_top { function void f() { } }"
    assert_no_marker(src, marker_id="LINT412")
