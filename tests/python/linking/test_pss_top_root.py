"""
`pss_top` as the root component instance (a meta-name).

Where nothing named `pss_top` is declared, a reference path starting with it
is the root component instance, whichever type the tool makes the root
(9.1): a package-scope function reaches the component tree through it
(`pss_top.sub.get(ch)`). Which type that is is decided at elaboration, so
the linker leaves the path unlinked -- no target, no error -- and the names
after `pss_top` are found by name there. The arguments and subscripts on
the path are the model's own expressions and are resolved as usual
(TaskResolveRefs::isRootMetaName; pssc's pssvm-plan step 8e).

A declaration named `pss_top` -- a component type, a field, a local -- is
found by the lookup first and is linked as before.
"""
import pytest

import pssparser
from pssparser import refs
from pssparser.refs import Resolution


def _link(src):
    p = pssparser.Parser()
    p.parses([("t.pss", src)])
    p.link()
    return p, refs.occurrences(p)


def _at(occs, line, text):
    hits = [o for o in occs if o.line == line and o.text == text]
    assert hits, (line, text, [(o.line, o.text) for o in occs])
    return hits[0]


def test_undeclared_pss_top_links_without_error():
    p, occs = _link("""\
package p {
  function bit[8] irq(bit[8] ch) { return pss_top.sub.get(ch + 1); }
  function void set(int i, bit[8] v) { pss_top.regs[i].v = v; }
}
component sub_c { function bit[8] get(bit[8] x) { return x; } }
component dma_c { sub_c sub; }
""")
    assert not [m for m in p.markers if m["severity"] == "error"], p.markers
    # the path is left for elaboration; what is written in it is resolved
    assert _at(occs, 2, "pss_top").resolution is not Resolution.USER
    for line, name, decl in ((2, "ch", 2), (3, "i", 3), (3, "v", 3)):
        o = [o for o in occs if o.line == line and o.text == name]
        assert o and o[-1].resolution is Resolution.USER, (line, name, o)
        assert o[-1].decl_location.line == decl


def test_a_declared_component_pss_top_is_linked_as_before():
    p, occs = _link("""\
package p {
  function bit[8] irq() { return pss_top.v; }
}
component pss_top { bit[8] v; }
""")
    assert not [m for m in p.markers if m["severity"] == "error"], p.markers
    assert _at(occs, 2, "pss_top").resolution is Resolution.USER


def test_a_local_named_pss_top_is_the_local():
    p, occs = _link("""\
package p {
  function bit[8] f() { bit[8] pss_top = 3; return pss_top; }
}
""")
    o = [o for o in occs if o.line == 2 and o.text == "pss_top"]
    assert o[-1].resolution is Resolution.USER
    assert o[-1].decl_location.line == 2


def test_another_unknown_name_is_still_an_error():
    p = pssparser.Parser()
    p.parses([("t.pss", "package p { function int f() { return pss_tp.x; } }\n")])
    with pytest.raises(pssparser.ParseException):
        p.link()
    errs = [m["message"] for m in p.markers if m["severity"] == "error"]
    assert any("unknown identifier 'pss_tp'" in e for e in errs), errs


def test_an_unknown_name_in_its_arguments_is_still_an_error():
    p = pssparser.Parser()
    p.parses([("t.pss",
               "package p { function int f() { return pss_top.g(nope); } }\n")])
    with pytest.raises(pssparser.ParseException):
        p.link()
    errs = [m["message"] for m in p.markers if m["severity"] == "error"]
    assert any("'nope'" in e for e in errs), errs
