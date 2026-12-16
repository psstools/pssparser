"""``static const int N = N;`` where an outer ``N`` exists: PSS160, which the
extension ``const-init-outer`` accepts by reading the outer constant
(docs/extensions.rst).
"""
from __future__ import annotations

import pssparser.ast as P
from pssparser.parser import ParseException, Parser

EXT = "const-init-outer"

FEEDBACK_16 = """\
const int NUM_UNITS = 4;
struct cfg_s {
    static const int NUM_UNITS = NUM_UNITS;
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


def _init_decl_line(p):
    """The line of the declaration the initializer's name is bound to."""
    found = []

    class V(P.VisitorBase):
        def visitExprMemberPathElem(self, i):
            d = i.getId().getDecl()
            if i.getId().getLocation().lineno == 3 and d is not None:
                found.append(d.getName().getLocation().lineno)
            super().visitExprMemberPathElem(i)

    for u in p.user_units():
        u.accept(V())
    return found


def test_without_the_extension_it_is_pss160_naming_it():
    p = _link(FEEDBACK_16)
    assert _markers(p) == [("PSS160", "error", 3)]
    m = p.markers[0]
    assert m["message"].endswith("; extension 'const-init-outer' accepts it")
    assert m["related"][0]["line"] == 1


def test_accepted_the_name_reads_the_outer_constant():
    p = _link(FEEDBACK_16, allow=[EXT])
    assert _markers(p) == [("PSS160", "warning", 3)]
    assert _init_decl_line(p) == [1]


def test_no_outer_constant_is_still_pss118():
    src = "struct cfg_s {\n    static const int N = N;\n}\n"
    p = _link(src, allow=[EXT])
    assert [m[0] for m in _markers(p)] == ["PSS118"]


def test_a_use_of_the_inner_constant_sees_its_value():
    src = FEEDBACK_16 + """\
struct use_s {
    rand bit[8] a[cfg_s::NUM_UNITS];
}
"""
    p = _link(src, allow=[EXT])
    assert _markers(p) == [("PSS160", "warning", 3)]
