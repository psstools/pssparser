"""Labels inside a ``replicate`` with no label array: PSS153, which the
extension ``replicate-labels`` accepts (docs/extensions.rst).

LRM 11.5.1.1 f allows labels under a replicate only with a label array.
Tools that accept them give each copy its own; a reference within the body
names the copy's. pssparser resolves such a reference either way, so the
error is reported once per label and never again at a use.
"""
from __future__ import annotations

import pssparser.ast as P
from pssparser.parser import ParseException, Parser

EXT = "replicate-labels"

BODY = """\
component pss_top {
    buffer data_b { rand bit[32] v; }
    action producer_a { output data_b out_b; }
    action consumer_a { input  data_b in_b;  }
    action top_a {
        activity {
            %s
        }
    }
}
"""

FEEDBACK_03 = BODY % """replicate (i : 2) {
                p : do producer_a;
                c : do consumer_a;
                bind p.out_b c.in_b;
            }"""

FEEDBACK_03D = BODY % """parallel { replicate (i : 2) {
                p : do producer_a;
                c : do consumer_a;
                bind p.out_b c.in_b;
            } }"""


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


def _bind_targets(p):
    """What each name in a `bind` resolves to, by line and name."""
    out = []

    class V(P.VisitorBase):
        def visitExprMemberPathElem(self, i):
            d = i.getId().getDecl()
            out.append((i.getId().getLocation().lineno, i.getId().getId(),
                        type(d).__name__ if d else None))
            super().visitExprMemberPathElem(i)

    for u in p.user_units():
        u.accept(V())
    return out


def test_without_the_extension_each_label_is_one_error_and_no_cascade():
    for src in (FEEDBACK_03, FEEDBACK_03D):
        p = _link(src)
        assert _markers(p) == [("PSS153", "error", 8), ("PSS153", "error", 9)]
        assert p.markers[0]["message"].endswith(
            "; extension 'replicate-labels' accepts it")


def test_accepted_each_label_is_a_warning_and_the_bind_resolves():
    for src in (FEEDBACK_03, FEEDBACK_03D):
        p = _link(src, allow=[EXT])
        assert _markers(p) == [("PSS153", "warning", 8), ("PSS153", "warning", 9)]
        assert "(accepted: extension 'replicate-labels')" in p.markers[0]["message"]
        t = _bind_targets(p)
        assert (10, "p", "ActivityActionTypeTraversal") in t
        assert (10, "c", "ActivityActionTypeTraversal") in t


def test_the_labels_are_not_visible_outside_the_body():
    src = BODY % """replicate (i : 2) {
                p : do producer_a;
            }
            c : do consumer_a;
            bind p.out_b c.in_b;"""
    p = _link(src, allow=[EXT])
    codes = [m[0] for m in _markers(p)]
    assert codes.count("PSS153") == 1
    assert "PSS002" in codes


def test_demoting_pss153_accepts_it():
    p = _link(FEEDBACK_03, severity=("PSS153", "warning"))
    assert [m[:2] for m in _markers(p)] == [("PSS153", "warning")] * 2


def test_a_labeled_replicate_is_unchanged():
    src = BODY % """replicate (i : 2) arm[] : {
                p : do producer_a;
                c : do consumer_a;
                bind p.out_b c.in_b;
            }"""
    assert _markers(_link(src)) == []
