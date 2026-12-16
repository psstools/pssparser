"""Statements under a `replicate` (LRM 11.5.1.1 f, g).

f: a label under a replicate needs the replicate's label array (`RL[]:`),
   or each copy would declare it.
g: an action handle declared outside the replicate would be traversed once
   per copy; a subscripted handle (`c[i]`) may differ per copy and is left
   to the copies' expansion.
"""
import pytest

from ..test_helpers import parse_collect


def messages(body):
    code = """\
component pss_top {
  action P { }
  action T {
    %s
  }
}
""" % body
    _, ms = parse_collect(code)
    return [m["message"] for m in ms]


def label_msg(l):
    return ("label '%s' inside a replicate needs an iteration label on the "
            "replicate (replicate (N) R[]: ...): each copy would declare '%s' "
            "(LRM 11.5.1.1 f, 11.8.2); extension 'replicate-labels' accepts it"
            % (l, l))


def handle_msg(h):
    return ("handle '%s' is declared outside this replicate and would be "
            "traversed once per copy (LRM 11.5.1.1 g); declare it inside the "
            "replicate, or index a handle array by the replicate index" % h)


@pytest.mark.parametrize("body, label", [
    ("activity { replicate (2) { p: do P; } }", "p"),
    ("activity { parallel { replicate (2) { p: do P; } } }", "p"),
    ("activity { replicate (2) { sequence { s: sequence { do P; } } } }", "s"),
    ("activity { replicate (2) { replicate (3) R2[]: { do P; } } }", "R2"),
    ("activity { replicate (2) R1[]: { replicate (3) { p: do P; } } }", "p"),
])
def test_f_a_label_without_a_label_array_is_refused(body, label):
    assert messages(body) == [label_msg(label)]


@pytest.mark.parametrize("body", [
    "activity { replicate (2) R[]: { p: do P; } }",
    "activity { replicate (2) R[]: { replicate (3) R2[]: { p: do P; } } }",
    "activity { p: do P; replicate (2) { do P; } }",
])
def test_f_labels_with_a_label_array_are_accepted(body):
    assert messages(body) == []


@pytest.mark.parametrize("body", [
    "P p; activity { replicate (2) { p; } }",
    "P p; activity { parallel { replicate (2) { p; } } }",
    "P p; activity { schedule { replicate (2) { sequence { p; } } } }",
    "P p; activity { replicate (2) R[]: { p; } }",
])
def test_g_an_outer_handle_is_refused(body):
    assert messages(body) == [handle_msg("p")]


@pytest.mark.parametrize("body", [
    "P c[2]; activity { replicate (i : 2) { c[i]; } }",
    "P p; activity { p; replicate (2) { do P; } }",
])
def test_g_indexed_or_outside_handles_are_accepted(body):
    assert messages(body) == []


@pytest.mark.parametrize("body", [
    "activity { replicate (2) { P h; h; } }",
    "activity { replicate (2) RL[]: { P h; h; } }",
    "activity { replicate (2) { sequence { P h; h; } } }",
])
def test_g_a_handle_declared_inside_is_accepted(body):
    assert messages(body) == []


def test_g_a_handle_between_two_replicates_is_refused():
    assert messages(
        "activity { replicate (2) { P h; replicate (3) { h; } } }") == [
        handle_msg("h")]


# e: `RL.size()` is the number of copies of the label array RL.

@pytest.mark.parametrize("body", [
    "activity { replicate (2) R[]: { p: do P; } if (R.size() == 2) { do P; } }",
    "activity { replicate (2) R[]: do P; if (R.size() == 2) { do P; } }",
    "activity { L: { replicate (2) R[]: { p: do P; } } if (L.R.size() == 2) { do P; } }",
    "constraint R.size() == 2; activity { replicate (2) R[]: { p: do P; } }",
])
def test_e_size_of_a_label_array_is_accepted(body):
    assert messages(body) == []


@pytest.mark.parametrize("body, prev", [
    ("activity { L: { p: do P; } if (L.size() == 1) { do P; } }", "L"),
    ("activity { replicate (2) R[]: { p: do P; } if (R[0].size() == 1) { do P; } }", "R"),
])
def test_e_size_of_anything_else_is_refused(body, prev):
    assert any("'%s' has no member named 'size'" % prev in m for m in messages(body)), \
        messages(body)


# A constraint `foreach` after an activity with labels: the labels are added
# to the action's scope first, so the constraint block must be indexed by its
# position there, not in the source, or the index variable is left unbound.

@pytest.mark.parametrize("body", [
    "activity { p: do P; } rand bit[4] a[3]; constraint foreach (a[i]) { a[i] == i; }",
    "activity { L: { p: do P; } } rand bit[4] a[3]; constraint foreach (a[i]) { a[i] == i; }",
    "rand bit[4] a[3]; activity { replicate (3) R[]: { p: do P; } } constraint foreach (a[i]) { a[i] == i; }",
    "activity { replicate (3) R[]: { p: do P; } } constraint c { foreach (R[i]) { i < 5; } }",
    "activity { replicate (3) R[]: { p: do P; } } constraint foreach (R[i]) { i < 5; }",
])
def test_foreach_after_activity_labels_is_accepted(body):
    assert messages(body) == []


# A constraint written before the activity, reaching a field through a label:
# the anonymous traversal's type (`do Q`) is bound only when the activity is
# resolved, so the path is deferred rather than left unbound.

def messages_q(body):
    code = """\
component pss_top {
  action Q { rand bit[4] v; }
  action T {
    %s
  }
}
""" % body
    _, ms = parse_collect(code)
    return [m["message"] for m in ms]


@pytest.mark.parametrize("body", [
    "constraint p.v == 6; activity { p: do Q; }",
    "constraint L.p.v == 6; activity { L: { p: do Q; } }",
    "constraint R[1].p.v == 6; activity { replicate (2) R[]: { p: do Q; } }",
    "activity { replicate (2) R[]: { p: do Q; } } constraint R[1].p.v == 6;",
])
def test_constraint_before_activity_reaches_a_label(body):
    assert messages_q(body) == []


def test_constraint_before_activity_unknown_member_is_reported():
    ms = messages_q("constraint p.w == 6; activity { p: do Q; }")
    assert any("'w'" in m for m in ms), ms
