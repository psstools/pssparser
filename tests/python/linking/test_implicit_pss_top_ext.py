"""``extend component pss_top`` with no ``component pss_top`` declared:
PSS159, which the extension ``implicit-pss-top`` accepts by declaring the
empty component (docs/extensions.rst).
"""
from __future__ import annotations

import pssparser.ast as P
from pssparser.parser import ParseException, Parser

EXT = "implicit-pss-top"

FEEDBACK_19 = """\
component worker_c { }
extend component pss_top {
    worker_c w;
}
"""


def _link(files, *, allow=(), severity=None):
    p = Parser()
    for name in allow:
        p.enable_extension(name)
    if severity:
        p.set_severity(*severity)
    try:
        p.parses(files)
        p.link()
    except ParseException:
        pass
    return p


def _markers(p):
    return [(m.get("code"), m["severity"], m["line"]) for m in p.markers]


def _components(p):
    return [c.getName().getId() for u in p.user_units()
            for c in u.getChildren() if isinstance(c, P.Component)]


def test_without_the_extension_it_is_one_error_naming_it():
    p = _link([("t.pss", FEEDBACK_19)])
    assert _markers(p) == [("PSS159", "error", 2)]
    assert p.markers[0]["message"].endswith(
        "; extension 'implicit-pss-top' accepts it")
    assert "pss_top" not in _components(p)


def test_accepted_the_component_is_declared_and_extended():
    p = _link([("t.pss", FEEDBACK_19)], allow=[EXT])
    assert _markers(p) == [("PSS159", "info", 2)]
    assert _components(p) == ["worker_c", "pss_top"]


def test_a_reference_into_the_extension_resolves():
    src = FEEDBACK_19.replace("worker_c { }", "worker_c { function void go() { } }") + """\
extend component pss_top {
    action a { exec body { comp.w.go(); } }
}
"""
    p = _link([("t.pss", src)], allow=[EXT])
    assert _markers(p) == [("PSS159", "info", 2)]


def test_across_files_one_declaration_in_the_first_extensions_file():
    a = "component worker_c { }\n"
    b = "extend component pss_top { worker_c w; }\n"
    c = "extend component pss_top { worker_c v; }\n"
    p = _link([("a.pss", a), ("b.pss", b), ("c.pss", c)], allow=[EXT])
    assert [(m["code"], m["file"]) for m in p.markers] == [("PSS159", "b.pss")]
    assert _components(p).count("pss_top") == 1


def test_a_declared_pss_top_is_unchanged():
    src = "component pss_top { }\n" + FEEDBACK_19
    p = _link([("t.pss", src)], allow=[EXT])
    assert _markers(p) == []


def test_another_undeclared_component_is_still_unknown():
    p = _link([("t.pss", "extend component top_c { }\n")], allow=[EXT])
    assert [m[0] for m in _markers(p)] == ["PSS002"]
