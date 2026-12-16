"""A name in a type position names a type (18.3).

A field, action handle or activity label may share its name with a type --
`producer_a : do producer_a;` is a common style. The lookup of the type
found the innermost declaration of the name, the label or the field itself,
so the handle's type was itself, and `producer_a.out_b` was "not a composite
scope". A type position now passes over values and searches on outward; a
value position is unchanged, so the label is what `producer_a.out_b` names.
"""
import pytest

from ..test_helpers import parse_collect


def errors(body):
    code = """\
component pss_top {
    buffer data_b { rand bit[32] v; }
    action producer_a { output data_b out_b; rand bit[8] x; }
    action consumer_a { input data_b in_b; }
    action top_a {
        %s
    }
}
""" % body
    _, ms = parse_collect(code)
    return [m["message"] for m in ms if m["severity"] == "error"]


@pytest.mark.parametrize("body", [
    "activity { producer_a : do producer_a; c : do consumer_a; "
    "bind producer_a.out_b c.in_b; }",
    "activity { producer_a : do producer_a; } constraint producer_a.x == 1;",
    "producer_a producer_a; activity { producer_a; } constraint producer_a.x == 1;",
    "activity { producer_a : do producer_a with { x == 1; }; c : do consumer_a; "
    "bind c.in_b producer_a.out_b; }",
    "activity { consumer_a : do producer_a; } constraint consumer_a.x == 1;",
])
def test_a_value_named_like_a_type_does_not_hide_the_type(body):
    assert errors(body) == []


def test_a_value_is_still_found_in_a_value_position():
    # `x` is the label, not a type of that name: a member it lacks is reported.
    errs = errors("activity { producer_a : do producer_a; } "
                  "constraint producer_a.nosuch == 1;")
    assert len(errs) == 1
    assert "nosuch" in errs[0]


@pytest.mark.xfail(strict=True, reason=(
    "pre-existing: a field used as a type (`bit[8] t_f; t_f h;`) binds the "
    "type to the field and nothing reports it; the 'is a component instance, "
    "not a type' check covers only a qualifier"))
def test_a_type_name_that_is_only_a_value_is_reported():
    errs = errors("bit[8] t_f; t_f h;")
    assert len(errs) == 1
    assert "t_f" in errs[0]
