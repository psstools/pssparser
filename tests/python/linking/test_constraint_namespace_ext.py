"""A fixed constraint named like a field of its type: PSS161, which the
extension ``constraint-namespace`` accepts (docs/extensions.rst).
"""
from __future__ import annotations

from pssparser.parser import ParseException, Parser

EXT = "constraint-namespace"

FEEDBACK_18 = """\
component pss_top {
    buffer offsets_b {
        rand bit[32] offset[2];
        constraint offset {
            offset[0] == 0x100;
            offset[1] == 0x200;
        }
    }
}
"""


def _link(src, *, allow=(), severity=None):
    p = Parser()
    for name in allow:
        p.enable_extension(name)
    if severity:
        p.set_severity(*severity)
    try:
        p.parses([("t.pss", src)])
        p.link()
    except ParseException:
        pass
    return p


def _markers(p):
    return [(m.get("code"), m["severity"], m["line"]) for m in p.markers]


def test_without_the_extension_it_is_pss161_naming_it():
    p = _link(FEEDBACK_18)
    assert _markers(p) == [("PSS161", "error", 4)]
    assert p.markers[0]["message"].endswith(
        "; extension 'constraint-namespace' accepts it")
    assert p.markers[0]["related"][0]["line"] == 3


def test_accepted_the_body_resolves_against_the_field():
    p = _link(FEEDBACK_18, allow=[EXT])
    assert _markers(p) == [("PSS161", "warning", 4)]


def test_constraint_first_then_field():
    src = """\
struct s {
    constraint a { a < 10; }
    rand bit[8] a;
    constraint a < 20;
}
"""
    p = _link(src, allow=[EXT])
    assert _markers(p) == [("PSS161", "warning", 3)]


def test_a_dynamic_constraint_is_not_the_form():
    src = """\
action a_a {
    rand bit[8] a;
    dynamic constraint a { a < 10; }
}
"""
    p = _link(src, allow=[EXT])
    codes = [m[0] for m in _markers(p)]
    assert codes and "PSS161" not in codes


def test_two_constraints_of_one_name_stay_pss003():
    src = "struct s {\n    rand int x;\n    constraint c { x < 1; }\n    constraint c { x < 2; }\n}\n"
    p = _link(src, allow=[EXT])
    assert [m[0] for m in _markers(p)] == ["PSS003"]
