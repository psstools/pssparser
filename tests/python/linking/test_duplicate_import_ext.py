"""A function imported again, the same way: PSS158, which the extension
``duplicate-import`` accepts (docs/extensions.rst).

The repeat is reported only once the two declarations are compared: when
they agree it is PSS158; when they disagree, PSS009 as for any two
declarations.
"""
from __future__ import annotations

from pssparser.parser import ParseException, Parser

EXT = "duplicate-import"

FEEDBACK_15 = """\
package host_if_pkg {
    import solve static function int get_seed(string name);
}
package host_if_pkg {
    import solve static function int get_seed(string name);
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


def test_without_the_extension_the_repeat_is_pss158_naming_it():
    p = _link([("t.pss", FEEDBACK_15)])
    assert _markers(p) == [("PSS158", "error", 5)]
    m = p.markers[0]
    assert m["message"] == (
        "function 'get_seed' is imported again, the same as before; delete "
        "the repeat; extension 'duplicate-import' accepts it")
    assert m["related"][0]["line"] == 2


def test_accepted_it_is_a_warning():
    p = _link([("t.pss", FEEDBACK_15)], allow=[EXT])
    assert _markers(p) == [("PSS158", "warning", 5)]


def test_across_two_files():
    a = "package p {\n    import function void f(int a, bit[8] b = 1);\n}\n"
    b = "package p {\n    import function void f(int x, bit[8] y = 1);\n}\n"
    p = _link([("a.pss", a), ("b.pss", b)], allow=[EXT])
    assert [(m["code"], m["severity"], m["file"]) for m in p.markers] == [
        ("PSS158", "warning", "b.pss")]


def test_a_call_still_links():
    src = FEEDBACK_15 + """\
component pss_top {
    action a { rand int s; constraint s == host_if_pkg::get_seed("x"); }
}
"""
    p = _link([("t.pss", src)], allow=[EXT])
    assert _markers(p) == [("PSS158", "warning", 5)]


def test_imports_that_disagree_are_already_imported_not_the_form():
    src = """\
package p {
    import function int f(int a);
}
package p {
    import function int f(bit[8] a);
}
"""
    codes = [m[0] for m in _markers(_link([("t.pss", src)], allow=[EXT]))]
    assert codes == ["PSS003", "PSS009"]


def test_an_import_after_a_definition_is_unchanged():
    src = """\
package p {
    function int f(int a) { return a; }
    import function int f(int a);
}
"""
    p = _link([("t.pss", src)], allow=[EXT])
    assert [m[0] for m in _markers(p)] == ["PSS003"]


def test_demoting_pss158():
    p = _link([("t.pss", FEEDBACK_15)], severity=("PSS158", "info"))
    assert _markers(p) == [("PSS158", "info", 5)]
