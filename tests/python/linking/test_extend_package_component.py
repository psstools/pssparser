"""`extend component` of a component declared in a package.

An action an extension adds has `comp` typed by the extended component. The
type's path was built from a symbol-table stack holding the component alone,
not its package, so it named whatever sat at the component's index in the
root: `this.comp.eng0` was "no member", or -- with the component's package
importing another -- left unbound (PSS042).
"""
import pytest

from ..test_helpers import parse_collect


def errors(code):
    _, ms = parse_collect(code)
    return [m["message"] for m in ms if m["severity"] == "error"]


USE = """\
extend component host_c {
    action select_a {
        activity {
            do engine_c::work_a with { comp == this.comp.eng0; };
        }
    }
    action read_a {
        exec post_solve { comp.n = comp.eng0.k; }
    }
}
component pss_top { host_c host; }
"""

ONE_PKG = """\
package host_pkg {
    component engine_c { int k; action work_a { } }
    component host_c { engine_c eng0; int n; }
}
import host_pkg::*;
"""

TWO_PKG = """\
package engine_pkg { component engine_c { int k; action work_a { } } }
package host_pkg {
    import engine_pkg::*;
    component host_c { engine_c eng0; int n; }
}
import host_pkg::*;
import engine_pkg::*;
"""

ROOT = """\
component engine_c { int k; action work_a { } }
component host_c { engine_c eng0; int n; }
"""

NESTED = """\
package outer_pkg {
    package inner_pkg {
        component engine_c { int k; action work_a { } }
        component host_c { engine_c eng0; int n; }
    }
}
import outer_pkg::inner_pkg::*;
"""


@pytest.mark.parametrize("decls", [ONE_PKG, TWO_PKG, ROOT, NESTED],
                         ids=["one-package", "two-packages", "root", "nested"])
def test_comp_of_an_added_action_is_the_extended_component(decls):
    assert errors(decls + USE) == []


def test_an_unknown_member_of_comp_is_still_reported():
    errs = errors(ONE_PKG + USE.replace("this.comp.eng0", "this.comp.nosuch"))
    assert len(errs) == 1
    assert "nosuch" in errs[0]
