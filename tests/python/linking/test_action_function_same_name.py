"""An action type and a function of one name in one scope: PSS157, which the
extension ``action-function-same-name`` accepts (docs/extensions.rst).

LRM 18.3 gives a name one declaration in a scope. Models written for tools
that keep actions and functions apart declare both; with the extension the
action keeps the name and a call ``X(...)`` names the function.
"""
from __future__ import annotations

import pssparser.ast as P
from pssparser.parser import ParseException, Parser

EXT = "action-function-same-name"

FEEDBACK_12 = """\
import std_pkg::*;
component pss_top {
    action wait_idle   { exec body { print("action\\n"); } }
    function void wait_idle(int unit = 0) { print("function %d\\n", unit); }
    action call_a { exec body { wait_idle(1); comp.wait_idle(); } }
    action top_a {
        activity {
            w: do wait_idle;
            do call_a;
        }
    }
}
extend action pss_top::wait_idle {
    rand int v;
}
"""


def _link(src, *, allow=(), severity=None, files=None):
    p = Parser()
    for name in allow:
        p.enable_extension(name)
    if severity:
        p.set_severity(*severity)
    try:
        p.parses(files or [("t.pss", src)])
        p.link()
    except ParseException:
        pass
    return p


def _markers(p):
    return [(m.get("code"), m["severity"], m["line"]) for m in p.markers]


def _bindings(p):
    """(line, name, is-a-call, kind of declaration) for every path element
    of the user's units."""
    out = []

    class V(P.VisitorBase):
        def visitExprMemberPathElem(self, i):
            d = i.getId().getDecl()
            out.append((i.getId().getLocation().lineno, i.getId().getId(),
                        i.getParams() is not None, type(d).__name__ if d else None))
            super().visitExprMemberPathElem(i)

        def visitTypeIdentifierElem(self, i):
            d = i.getId().getDecl()
            out.append((i.getId().getLocation().lineno, i.getId().getId(),
                        False, type(d).__name__ if d else None))
            super().visitTypeIdentifierElem(i)

    for u in p.user_units():
        u.accept(V())
    return out


def test_without_the_extension_the_clash_is_pss157_naming_it():
    p = _link(FEEDBACK_12)
    errs = [m for m in p.markers if m["severity"] == "error"]
    first = errs[0]
    assert first["code"] == "PSS157"
    assert first["line"] == 4
    assert first["message"] == (
        "function 'wait_idle' shares its name with an action in 'pss_top'; "
        "extension 'action-function-same-name' accepts it")
    assert first["related"][0]["line"] == 3
    # The function was dropped, so its calls are not to a function.
    assert {m["code"] for m in errs[1:]} <= {"PSS006"}


def test_accepted_both_declarations_are_kept_and_bound_by_position():
    p = _link(FEEDBACK_12, allow=[EXT])
    assert _markers(p) == [("PSS157", "info", 4)]
    assert "(accepted: extension 'action-function-same-name')" in p.markers[0]["message"]
    b = _bindings(p)
    # Calls name the function, plain and as a member of `comp`.
    assert (5, "wait_idle", True, "SymbolFunctionScope") in b
    assert [x for x in b if x[0] == 5 and x[1] == "wait_idle"] == [
        (5, "wait_idle", True, "SymbolFunctionScope")] * 2
    # A traversal and an `extend action` name the action.
    assert (8, "wait_idle", False, "SymbolTypeScope") in b
    assert (13, "wait_idle", False, "SymbolTypeScope") in b


def test_either_order_and_a_prototype_then_a_definition():
    src = """\
component pss_top {
    function int poll(int n);
    action poll { rand int x; }
    function int poll(int n) { return n + 1; }
    action a { exec body { int r; r = poll(1); } }
}
"""
    p = _link(src, allow=[EXT])
    # One report, at the action: the definition joins the prototype.
    assert _markers(p) == [("PSS157", "info", 3)]
    assert p.markers[0]["message"].startswith(
        "action 'poll' shares its name with a function in 'pss_top'")
    assert (5, "poll", True, "SymbolFunctionScope") in _bindings(p)


def test_a_member_call_through_a_component_instance():
    src = """\
component sub_c {
    action poll { }
    function int poll(int n) { return n; }
}
component pss_top {
    sub_c sub;
    action a { exec body { int r; r = comp.sub.poll(2); } }
    action b { activity { do sub_c::poll; } }
}
"""
    p = _link(src, allow=[EXT])
    assert _markers(p) == [("PSS157", "info", 3)]
    b = _bindings(p)
    assert (7, "poll", True, "SymbolFunctionScope") in b
    assert (8, "poll", False, "SymbolTypeScope") in b


def test_across_an_extend_component():
    src = """\
component pss_top {
    action wait_idle { }
}
extend component pss_top {
    function void wait_idle(int unit = 0) { }
    action call_a { exec body { wait_idle(1); } }
}
"""
    assert _markers(_link(src))[0] == ("PSS157", "error", 5)
    p = _link(src, allow=[EXT])
    assert _markers(p) == [("PSS157", "info", 5)]
    assert (6, "wait_idle", True, "SymbolFunctionScope") in _bindings(p)


def test_the_source_form_covers_the_second_declaration():
    src = """\
component pss_top {
    action wait_idle { }
    // pssparser allow action-function-same-name
    function void wait_idle() { }
    action call_a { exec body { wait_idle(); } }
}
"""
    p = _link(src)
    assert _markers(p) == [("PSS157", "info", 4)]


def test_demoting_pss157_accepts_the_form():
    p = _link(FEEDBACK_12, severity=("PSS157", "warning"))
    assert _markers(p) == [("PSS157", "warning", 4)]
    assert (5, "wait_idle", True, "SymbolFunctionScope") in _bindings(p)


def test_other_clashes_stay_pss003():
    src = """\
component pss_top {
    action a { }
    action a { }
    int f;
    function void f() { }
}
"""
    p = _link(src, allow=[EXT])
    assert [m[0] for m in _markers(p)] == ["PSS003", "PSS003"]


def test_two_actions_or_two_functions_are_not_the_form():
    src = """\
component pss_top {
    function void f() { }
    function void f() { }
}
"""
    p = _link(src, allow=[EXT])
    assert "PSS157" not in {m[0] for m in _markers(p)}
