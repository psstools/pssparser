"""An override that leaves out the base's trailing defaulted parameters:
PSS162, which the extension ``override-fewer-params`` accepts
(docs/extensions.rst). Feedback item 18: PSS 2.x-style ``read32(hndl)``
overriding the 3.x ``read32(hndl, mem_access_desc_s d = {})``.
"""
from __future__ import annotations

from pssparser.parser import ParseException, Parser

EXT = "override-fewer-params"

BASE = """\
struct desc_s { bit[8] kind; }
component base_c {
    function bit[32] read32(bit[64] addr, desc_s d = {}) { return 1; }
}
"""

FEEDBACK_18 = BASE + """\
component core_c : base_c {
    function bit[32] read32(bit[64] addr) { return 0; }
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


def test_without_the_extension_it_is_pss162_naming_it():
    p = _link(FEEDBACK_18)
    assert _markers(p) == [("PSS162", "error", 6)]
    m = p.markers[0]
    assert m["message"].startswith(
        "'core_c::read32' leaves out 1 defaulted parameter of the "
        "'base_c::read32' it overrides (20.2)")
    assert m["message"].endswith(
        "; extension 'override-fewer-params' accepts it")
    assert m["related"][0]["line"] == 3


def test_accepted_as_a_warning():
    p = _link(FEEDBACK_18, allow=[EXT])
    assert _markers(p) == [("PSS162", "warning", 6)]


def test_demoting_the_code_accepts_it():
    p = _link(FEEDBACK_18, severity=("PSS162", "hint"))
    assert [(c, s) for c, s, _ in _markers(p)] == [("PSS162", "hint")]


def test_a_left_out_parameter_without_a_default_is_still_an_error():
    src = """\
component base_c {
    function bit[32] read32(bit[64] addr, bit[8] k) { return 1; }
}
component core_c : base_c {
    function bit[32] read32(bit[64] addr) { return 0; }
}
"""
    p = _link(src, allow=[EXT])
    assert [m["severity"] for m in p.markers] == ["error"]
    assert "disagree about the number of parameters" in p.markers[0]["message"]


def test_the_kept_parameters_are_still_compared():
    src = BASE + """\
component core_c : base_c {
    function bit[32] read32(bit[32] addr) { return 0; }
}
"""
    p = _link(src, allow=[EXT])
    msgs = [m["message"] for m in p.markers if m["severity"] == "error"]
    assert len(msgs) == 1 and "parameter 1" in msgs[0]


def test_a_full_override_reports_nothing():
    src = BASE + """\
component core_c : base_c {
    function bit[32] read32(bit[64] addr, desc_s d = {}) { return 0; }
}
"""
    assert _markers(_link(src)) == []
