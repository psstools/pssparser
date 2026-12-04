"""
LRM 15.3.1 a: a coverpoint on an expression must be labeled; only a
coverpoint on a single variable may omit its label (COV-CP.5).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_helpers import assert_marker, parse_collect  # noqa: E402


def _cg(items: str) -> str:
    return (
        "component pss_top {\n"
        "  action A {\n"
        "    rand bit[4] a;\n"
        "    rand bit[4] b[2];\n"
        "    covergroup {\n"
        + items +
        "    } cg;\n"
        "  }\n"
        "}\n")


def test_unlabeled_expression_coverpoint_is_located_error():
    code = _cg("      coverpoint a + 1;\n")
    m = assert_marker(code, marker_id="PSS050", severity="error",
                      text="requires a label")
    assert "'a+1'" in m["message"]
    assert m["line"] == 6
    assert m["col"] == 18


def test_labeled_expression_coverpoint_is_accepted():
    root, markers = parse_collect(_cg("      cp: coverpoint a + 1;\n"))
    assert root is not None, markers


def test_unlabeled_variable_coverpoints_are_accepted():
    root, markers = parse_collect(_cg(
        "      coverpoint a;\n"
        "      coverpoint b[0];\n"))
    assert root is not None, markers
