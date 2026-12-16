"""Compatibility forms in procedural code and constraints, each a demotable
error that a language extension accepts (docs/extensions.rst):

* PSS151 in procedural code: the last simple statement of a block with no
  ``;`` before the ``}`` (``semicolon-optional``);
* PSS155: C's ``do { } while (c);`` (``do-while``, a note when accepted);
* PSS156: a ``;`` between an ``if`` body and its ``else``
  (``semicolon-before-else``).

Each is built as the standard form: accepted, the model links and its AST
is the one the standard spelling gives. Without the form being accepted the
error is the only one reported (no cascade).
"""
from __future__ import annotations

import pytest

import pssparser.ast as P
from pssparser.parser import ParseException, Parser, demotable_codes


def _parse(src, *, allow=(), severity=None):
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


def _shape(p):
    """Every AST node of the user's units, by class, in visit order, with
    its nesting: what the model is, without where it was written."""
    out = []

    def wrap(name):
        def visit(self, i):
            out.append("(" + type(i).__name__)
            getattr(P.VisitorBase, name)(self, i)
            out.append(")")
        return visit

    V = type("V", (P.VisitorBase,), {
        n: wrap(n) for n in dir(P.VisitorBase) if n.startswith("visit")
        and n != "visit"})
    for u in p.user_units():
        u.accept(V())
    return out


def _same_as(relaxed, standard, **kw):
    a = _parse(relaxed, **kw)
    b = _parse(standard)
    assert not [m for m in a.markers if m["severity"] == "error"], a.markers
    assert b.markers == [], b.markers
    assert _shape(a) == _shape(b)
    assert len(_shape(a)) > 10


# -- semicolon-optional in procedural code (PSS151) ------------------------

STMTS = """\
import std_pkg::*;
function bit[32] read_word(bit[64] addr) { return 0 }
function void g() { }
function bit[32] pick(bool which, bit[64] addr) {
    bit[32] d;
    if (which) {
        d = read_word(addr)
    }
    else {
        print("other\\n")
    }
    repeat (2) { g() }
    while (d > 0) { d -= 1; if (d == 4) { break } if (d == 3) { continue } }
    { bit[8] x = 1 }
    return d
}
"""
#: (line) of each '}' a ';' should precede.
STMT_SITES = [2, 8, 11, 12, 13, 13, 14, 16]
STMTS_FIXED = (STMTS.replace("return 0 }", "return 0; }")
               .replace("read_word(addr)\n", "read_word(addr);\n")
               .replace('print("other\\n")\n', 'print("other\\n");\n')
               .replace("g() }", "g(); }").replace("break }", "break; }")
               .replace("continue }", "continue; }")
               .replace("x = 1 }", "x = 1; }").replace("return d\n", "return d;\n"))


def test_a_missing_last_semicolon_is_pss151_alone():
    p = _parse(STMTS)
    got = _markers(p)
    assert sorted(got) == sorted(("PSS151", "error", ln) for ln in STMT_SITES), got
    m = p.markers[0]
    assert m["message"] == ("missing ';' after the last statement, before '}'"
                            "; extension 'semicolon-optional' accepts it")


def test_semicolon_optional_accepts_statements_with_the_standard_ast():
    _same_as(STMTS, STMTS_FIXED, allow=["semicolon-optional"])
    got = _markers(_parse(STMTS, allow=["semicolon-optional"]))
    assert {(c, s) for c, s, _ in got} == {("PSS151", "warning")}


def test_demoting_pss151_accepts_statements_too():
    p = _parse(STMTS, severity=("PSS151", "warning"))
    assert {(c, s) for c, s, _ in _markers(p)} == {("PSS151", "warning")}


@pytest.mark.parametrize("src,line", [
    # Not before a '}': a missing ';' that no extension accepts.
    ("function void f() { int a; int b; a = 1\n  b = 2; }\n", 2),
    ("function void g() {}\nfunction void f() { int a; g()\n  a = 2; }\n", 3),
    ("function void f() { int a = 1\n  int b; }\n", 2),
])
def test_a_missing_semicolon_elsewhere_is_still_pss020(src, line):
    p = _parse(src, allow=["semicolon-optional"])
    assert _markers(p) == [("PSS020", "error", line)], p.markers
    assert p.markers[0]["message"].startswith("expected ';' ")


# -- do-while (PSS155) -----------------------------------------------------

DO_WHILE = """\
function bit[32] count_down(bit[32] n) {
    bit[32] k = n;
    do {
        k = k - 1;
    } while (k > 0);
    do k = k + 1; while (k < 3);
    return k;
}
"""


def test_do_while_is_pss155():
    p = _parse(DO_WHILE)
    assert _markers(p) == [("PSS155", "error", 3), ("PSS155", "error", 6)]
    assert p.markers[0]["message"] == (
        "'do { } while (c);' is C; PSS writes 'repeat { } while (c);'"
        "; extension 'do-while' accepts it")
    assert p.markers[0]["col"] == 5


def test_do_while_is_accepted_as_a_note_and_built_as_repeat_while():
    _same_as(DO_WHILE, DO_WHILE.replace("do ", "repeat "), allow=["do-while"])
    p = _parse(DO_WHILE, allow=["do-while"])
    assert {(c, s) for c, s, _ in _markers(p)} == {("PSS155", "info")}
    assert "(accepted: extension 'do-while')" in p.markers[0]["message"]


# -- semicolon-before-else (PSS156) ----------------------------------------

ELSE = """\
import std_pkg::*;
component pss_top {
    action top_a {
        rand bit[8] a;
        rand bit[8] b;
        constraint {
            if (a > 10) {
                b == 1;
            };
            // otherwise
            else {
                b == 2;
            };
        }
        exec body {
            if (a > 1) { print("x"); };
            else if (a > 0) { print("y"); };
            else { print("z"); }
        }
    }
}
"""


def test_a_semicolon_before_else_is_pss156_alone():
    p = _parse(ELSE)
    assert _markers(p) == [("PSS156", "error", 9), ("PSS156", "error", 16),
                           ("PSS156", "error", 17)]
    m = p.markers[0]
    assert (m["line"], m["col"]) == (9, 14)
    assert m["message"] == ("';' before 'else' ends the 'if'; delete it"
                            "; extension 'semicolon-before-else' accepts it")


def test_semicolon_before_else_is_accepted_with_the_standard_ast():
    fixed = ELSE.replace("};\n            // otherwise", "}\n            // otherwise") \
                .replace('print("x"); };', 'print("x"); }') \
                .replace('print("y"); };', 'print("y"); }')
    _same_as(ELSE, fixed, allow=["semicolon-before-else"])
    p = _parse(ELSE, allow=["semicolon-before-else"])
    assert {(c, s) for c, s, _ in _markers(p)} == {("PSS156", "warning")}


def test_an_empty_statement_then_if_is_unchanged():
    # A ';' not followed by 'else' is still an empty statement.
    src = ("function void f(bool c) { int x;\n"
           "  if (c) { x = 1; };\n  x = 2;\n  if (c) ; else x = 3;\n}\n")
    assert _parse(src).markers == []


def test_the_new_codes_are_demotable():
    assert {"PSS151", "PSS155", "PSS156"} <= set(demotable_codes())
    p = _parse(DO_WHILE, severity=("PSS155", "warning"))
    assert {(c, s) for c, s, _ in _markers(p)} == {("PSS155", "warning")}
