"""A covergroup instance in a component.

Annex B (B.7) lets actions and structs hold a covergroup instance, and
components not: ``component_body_item`` has no ``covergroup_instantiation``.
The refusal is right, but it read "expected ';' before '('", which says
nothing about covergroups.  ``T name(`` is only ever a covergroup instance in
PSS, so the message can say what was written and where it belongs.
"""
from ..isolation import assert_clean, assert_rejects


CG_IN_COMPONENT = """
    component pss_top {
        covergroup cg_t(bit[4] v) { cp_v : coverpoint v; }
        bit[4] last;
        cg_t comp_cg(last);
    }
"""


def test_a_covergroup_instance_in_a_component_says_where_it_belongs():
    res = assert_rejects([("t.pss", CG_IN_COMPONENT)],
        "covergroup instance 'comp_cg' cannot be declared in component 'pss_top'")
    assert "covergroup instances belong in actions and structs (LRM B.7)" in res.output


def test_a_covergroup_instance_in_an_action_is_accepted():
    assert_clean([("t.pss", """
        component pss_top {
            covergroup cg_t(bit[4] v) { cp_v : coverpoint v; }
            action a {
                rand bit[4] v;
                cg_t a_cg(v);
            }
        }
    """)])
