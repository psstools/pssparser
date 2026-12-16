"""PSS151: a block's last expression constraint written with no ';'.

B.14 requires the ';', so it is an error. The builder still builds the
constraint as if the ';' were there, which is what makes it the one error a
host may demote (``Parser.set_severity``, ``[severity]`` in the config):
demoted, the model links, and its AST is the one the written ';' gives.
"""
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from pssparser.parser import Parser, demotable_codes  # noqa: E402
from test_helpers import parse_collect, find_markers  # noqa: E402

#: Every block form that takes the relaxed last item: a constraint
#: declaration, an inline `with`, `if`/`else`, `foreach`, `forall`, `->`.
#: (source with the ';' missing, number of PSS151 markers)
SRC = """component pss_top {
    action A { rand int a; rand int b; rand int arr[4];
        constraint { a == 1; b == 2 }
        constraint c { if (a > 0) { b < 3 } else { b > 1 } }
        constraint { foreach (arr[i]) { arr[i] < 4 } }
        constraint { a > 2 -> { b == 1 } }
    }
    action B {
        A x;
        constraint { forall (it: A) { it.a < 9 } }
        activity { do A with { a == 1; b == 2 }; x with { a < 5 }; }
    }
}
"""
#: (line, column) of each '}' a ';' should precede.
SITES = [(3, 37), (4, 43), (4, 58), (5, 52), (6, 40), (10, 48),
         (11, 47), (11, 65)]

#: The same model, correctly written.
FIXED = (SRC.replace("b == 2 }", "b == 2; }").replace("b < 3 }", "b < 3; }")
         .replace("b > 1 }", "b > 1; }").replace("arr[i] < 4 }", "arr[i] < 4; }")
         .replace("b == 1 }", "b == 1; }").replace("it.a < 9 }", "it.a < 9; }")
         .replace("a < 5 }", "a < 5; }"))


MSG = "missing ';' after the last constraint, before '}'"


def _pss151(markers):
    return find_markers(markers, marker_id="PSS151")


def test_each_site_is_an_error_at_its_close_brace():
    root, markers = parse_collect(SRC)
    assert root is None
    found = _pss151(markers)
    assert sorted((m["line"], m["col"]) for m in found) == SITES, found
    assert all(m["severity"] == "error" for m in found)
    # PSS151 replaces the syntax error; nothing else is reported.
    assert len(markers) == len(found), markers


def test_the_fixed_model_is_clean():
    root, markers = parse_collect(FIXED)
    assert root is not None, markers
    assert _pss151(markers) == []


@pytest.mark.parametrize("sev", ["warning", "info", "hint"])
def test_demoted_it_links_with_the_same_ast(sev):
    p = Parser()
    p.set_severity("PSS151", sev)
    root, markers = parse_collect(SRC, parser=p)
    assert root is not None, markers
    found = _pss151(markers)
    assert len(found) == len(SITES)
    assert {m["severity"] for m in found} == {sev}

    # Same AST as the model written with every ';'.
    assert _dump(SRC, p_sev=sev) == _dump(FIXED)


def _dump(src, p_sev=None):
    """The constraints of every constraint block, as text, by walking
    the AST: the statement kinds and their nesting."""
    import pssparser.ast as P
    p = Parser()
    if p_sev:
        p.set_severity("PSS151", p_sev)
    p.parses([("t.pss", src)])
    p.link()
    out = []

    class V(P.VisitorBase):
        def visitConstraintStmtExpr(self, i):
            out.append("expr")
            super().visitConstraintStmtExpr(i)

        def visitConstraintScope(self, i):
            out.append("scope(%d" % len(i.getConstraints()))
            super().visitConstraintScope(i)
            out.append(")")

    for u in p.user_units():
        u.accept(V())
    return out


def test_only_a_demotable_code_may_be_demoted():
    assert demotable_codes() == ["PSS151", "PSS153", "PSS155", "PSS156", "PSS157", "PSS158", "PSS159", "PSS160", "PSS161", "PSS162"]
    p = Parser()
    assert p.demotable_codes() == ["PSS151", "PSS153", "PSS155", "PSS156", "PSS157", "PSS158", "PSS159", "PSS160", "PSS161", "PSS162"]
    with pytest.raises(ValueError, match="not a demotable error"):
        p.set_severity("PSS028", "warning")
    with pytest.raises(ValueError, match="severity 'error'"):
        p.set_severity("PSS151", "error")


@pytest.mark.parametrize("src", [
    # Not the last item, and not a plain expression: still syntax errors.
    "component pss_top { action A { rand int a; rand int b;\n"
    "  constraint { a == 1 b == 2; } } }\n",
    "component pss_top { action A { rand int a;\n"
    "  constraint { soft a == 1 } } }\n",
])
def test_other_missing_semicolons_are_not_demotable(src):
    p = Parser()
    p.set_severity("PSS151", "warning")
    root, markers = parse_collect(src, parser=p)
    assert root is None
    assert _pss151(markers) == []


#: A wrong item in a block. Its error stays inside the block: one error per
#: wrong item, each in the constraint, and the next constraint is clean.
BAD_ITEMS = """struct S {
    rand int a; rand int b; rand int c;
    constraint c1 {
        a = 1;
        b == 2;
        c = 3;
    }
    constraint c2 { a < 4; }
}
"""


def test_a_wrong_item_is_recovered_from_inside_the_block():
    # The block's last item is optional, so its item loop predicts through an
    # expression; without ConstraintRecovery a wrong item failed that
    # prediction and recovery left the block: four errors, three of them in
    # struct S, one on the well-formed c2.
    root, markers = parse_collect(BAD_ITEMS)
    assert root is None
    assert [(m["line"], m["col"], m["code"]) for m in markers] == [
        (4, 11, "PSS028"), (6, 11, "PSS028")], markers


# -- the CLI: `[severity] PSS151 = ...` reaches the core --------------------

def _run(argv):
    from pssparser.cli.app import main
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        rc = main(argv)
    finally:
        sys.stdout, sys.stderr = old
    return rc, out.getvalue(), err.getvalue()


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m.pss").write_text(SRC)
    return tmp_path


def test_cli_reports_an_error_by_default(project):
    rc, _, err = _run(["m.pss"])
    assert rc == 1
    assert err.count("error: " + MSG) == len(SITES), err


def test_cli_severity_warning_demotes(project):
    (project / ".pssparser.toml").write_text('[severity]\nPSS151 = "warning"\n')
    rc, _, err = _run(["m.pss"])
    assert rc == 0, err
    assert err.count("warning: " + MSG) == len(SITES), err


def test_cli_severity_off_drops_it(project):
    (project / ".pssparser.toml").write_text('[severity]\nPSS151 = "off"\n')
    rc, _, err = _run(["m.pss"])
    assert rc == 0, err
    assert MSG not in err
