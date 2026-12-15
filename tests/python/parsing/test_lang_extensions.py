"""Language extensions: non-standard PSS accepted where a model enables it
(docs/extensions.rst; docs/design/extensions.md).

An extension is enabled at a location by the project (``enable_extension``,
``[language]``, ``--allow``) or by an enabling form that covers it:
``@pssp_ext_pkg::allow`` (element or standalone) or ``// pssparser allow``.
The forms and spans are the source waivers'. Each use is reported, an
unknown name (PSSP207) and an unused form (PSSP208) too.

``semicolon-optional`` is the first: PSS151, a block's last constraint
with no ``;``.
"""
from __future__ import annotations

import io
import json
import sys

import pytest

from pssparser.parser import ParseException, Parser, extensions

# Line 2's constraint block ends without ';' (PSS151 at its '}').
BARE = (
    "component pss_top {\n"
    "  action A { rand int a; constraint { a == 1 } }\n"
    "}\n")


def _markers(src, *, name="t.pss", setup=None, link=True):
    p = Parser()
    if setup:
        setup(p)
    try:
        p.parses([(name, src)])
        if link:
            p.link()
    except ParseException:
        pass
    return [(m.get("code"), m["severity"], m["line"]) for m in p.markers], p


def test_the_catalogue_lists_semicolon_optional():
    ext = {e["name"]: e for e in extensions()}
    assert ext["semicolon-optional"]["codes"] == ["PSS151"]
    assert ext["semicolon-optional"]["report"] == "warning"
    assert ext["semicolon-optional"]["layer"] == "parse"


def test_without_the_extension_the_error_names_it():
    got, p = _markers(BARE)
    assert got == [("PSS151", "error", 2)]
    assert p.markers[0]["message"].endswith("; extension 'semicolon-optional' accepts it")


def test_an_element_annotation_covers_the_element_only():
    src = (
        "component pss_top {\n"
        "  @pssp_ext_pkg::allow {.id = \"semicolon-optional\"}\n"
        "  action A { rand int a; constraint { a == 1 } }\n"
        "  action B { rand int b; constraint { b == 1 } }\n"
        "}\n")
    got, p = _markers(src)
    assert got == [("PSS151", "warning", 3), ("PSS151", "error", 4)]
    assert "(accepted: extension 'semicolon-optional')" in p.markers[0]["message"]


def test_a_standalone_annotation_covers_the_rest_of_its_scope():
    src = (
        "component c1 {\n"
        "  action B { rand int b; constraint { b == 1 } }\n"
        "  @pssp_ext_pkg::allow {.id = \"semicolon-optional\"};\n"
        "  action A { rand int a; constraint { a == 1 } }\n"
        "}\n"
        "component pss_top {\n"
        "  action C { rand int c; constraint { c == 1 } }\n"
        "}\n")
    got, _ = _markers(src)
    assert got == [("PSS151", "error", 2), ("PSS151", "warning", 4),
                   ("PSS151", "error", 7)]


def test_a_file_scope_annotation_covers_the_rest_of_the_file():
    got, _ = _markers('@pssp_ext_pkg::allow {.id = "semicolon-optional"};\n' + BARE)
    assert got == [("PSS151", "warning", 3)]


def test_a_comment_covers_its_line_or_the_next_line_of_code():
    trailing = BARE.replace("} }\n", "} }  // pssparser allow semicolon-optional\n", 1)
    assert _markers(trailing)[0] == [("PSS151", "warning", 2)]
    above = BARE.replace("  action A", "  // pssparser allow semicolon-optional\n\n  action A")
    assert _markers(above)[0] == [("PSS151", "warning", 4)]


def test_the_project_enables_it_everywhere_or_per_path(tmp_path):
    got, _ = _markers(BARE, setup=lambda p: p.enable_extension("semicolon-optional"))
    assert got == [("PSS151", "warning", 2)]

    vendor = tmp_path / "vendor" / "x"
    vendor.mkdir(parents=True)
    inside, outside = str(vendor / "a.pss"), str(tmp_path / "b.pss")

    def setup(p):
        p.enable_extension("semicolon-optional", ["vendor/**"], base_dir=str(tmp_path))
    assert _markers(BARE, name=inside, setup=setup)[0] == [("PSS151", "warning", 2)]
    assert _markers(BARE, name=outside, setup=setup)[0] == [("PSS151", "error", 2)]


def test_an_unknown_extension_is_refused():
    with pytest.raises(ValueError, match="did you mean 'semicolon-optional'"):
        Parser().enable_extension("semicolon-optionl")


def test_an_unknown_name_in_a_form_is_reported_and_the_rest_apply():
    src = '@pssp_ext_pkg::allow {.id = "semicolon-optionl, semicolon-optional"};\n' + BARE
    got, p = _markers(src)
    assert got == [("PSSP207", "warning", 1), ("PSS151", "warning", 3)]
    assert p.markers[0]["message"].endswith("did you mean 'semicolon-optional'?")
    assert p.markers[0]["col"] == 1


def test_a_form_that_accepts_nothing_is_reported_after_the_link():
    src = ("// pssparser allow semicolon-optional\n"
           "component pss_top { action A { rand int a; constraint { a == 1; } } }\n")
    got, p = _markers(src, link=False)
    assert got == []
    got, p = _markers(src)
    assert got == [("PSSP208", "warning", 1)]
    assert "accepted nothing" in p.markers[0]["message"]


def test_a_project_enable_does_not_make_a_used_form_unused():
    src = '@pssp_ext_pkg::allow {.id = "semicolon-optional"};\n' + BARE
    got, _ = _markers(src, setup=lambda p: p.enable_extension("semicolon-optional"))
    assert got == [("PSS151", "warning", 3)]


def test_an_accepted_form_builds_the_standard_ast():
    # The constraint is there, and the model links: as if the ';' were written.
    src = '@pssp_ext_pkg::allow {.id = "semicolon-optional"};\n' + BARE
    p = Parser()
    p.parses([("t.pss", src)])
    p.link()
    assert not [m for m in p.markers if m["severity"] == "error"]


# -- The command line and .pssparser.toml --------------------------------

def _run(*argv):
    from pssparser.cli.app import main
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        rc = main(list(argv))
    finally:
        sys.stdout, sys.stderr = old
    return rc, out.getvalue(), err.getvalue()


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "v.pss").write_text(BARE.replace("pss_top", "v_c"))
    (tmp_path / "t.pss").write_text(BARE)
    return tmp_path


def _codes(*argv):
    rc, out, err = _run("--no-lint", "--format", "json", *argv)
    return rc, sorted((d["file"], d["code"], d["severity"])
                      for d in json.loads(out)["diagnostics"])


def test_cli_allow_enables_an_extension(ws):
    rc, got = _codes("t.pss")
    assert rc == 1 and got == [("t.pss", "PSS151", "error")]
    rc, got = _codes("--allow", "semicolon-optional", "t.pss")
    assert rc == 0 and got == [("t.pss", "PSS151", "warning")]


def test_cli_allow_refuses_an_unknown_extension(ws):
    rc, _, err = _run("--allow", "semicolon", "t.pss")
    assert rc == 2
    assert "unknown language extension 'semicolon'" in err


def test_config_language_table(ws):
    (ws / ".pssparser.toml").write_text(
        '[[language.overrides]]\nfiles = ["vendor/**"]\n'
        'extensions = ["semicolon-optional"]\n')
    # The vendor file first: a run stops at the first file that fails.
    rc, got = _codes("vendor/v.pss", "t.pss")
    assert got == [("t.pss", "PSS151", "error"), ("vendor/v.pss", "PSS151", "warning")]
    (ws / ".pssparser.toml").write_text('[language]\nextensions = ["semicolon-optional"]\n')
    rc, got = _codes("t.pss", "vendor/v.pss")
    assert rc == 0 and {s for _, _, s in got} == {"warning"}


def test_config_refuses_an_unknown_extension(ws):
    (ws / ".pssparser.toml").write_text('[language]\nextensions = ["semicolon-optionl"]\n')
    rc, _, err = _run("t.pss")
    assert rc == 2
    assert "did you mean 'semicolon-optional'?" in err


def test_list_language_extensions(ws):
    rc, out, _ = _run("--list-language-extensions")
    assert rc == 0
    assert "semicolon-optional" in out and "PSS151" in out
