/****************************************************************************
 * LangExtensions.cpp
 *
 * Copyright 2026 Matthew Ballance and Contributors
 *
 * Licensed under the Apache License, Version 2.0 (the "License"); you may
 * not use this file except in compliance with the License.
 * You may obtain a copy of the License at:
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 ****************************************************************************/
#include <algorithm>
#include "pssp/ast/IGlobalScope.h"
#include "LangExtensions.h"
#include "Marker.h"
#include "lint/catalog/Catalog.h"
#include "lint/pipeline/Glob.h"
#include "lint/pipeline/Selection.h"

namespace pssp {

namespace {

const char *const UNKNOWN_EXT = "PSSP207";
const char *const UNUSED_EXT = "PSSP208";

std::string join(const std::vector<std::string> &v) {
    std::string out;
    for (size_t i = 0; i < v.size(); i++) {
        out += (i ? ", " : "") + v[i];
    }
    return out;
}

std::string formName(const lint::pipeline::Waiver &w) {
    return w.form == "annotation" ? "@pssp_ext_pkg::allow" : "'// pssparser allow'";
}

ast::Location formLoc(const lint::pipeline::Waiver &w, int32_t fileid) {
    ast::Location loc;
    loc.fileid = fileid;
    loc.lineno = w.line;
    loc.linepos = w.col;
    loc.extent = 0;
    return loc;
}

}

const std::vector<ExtDef> &LangExtensions::catalogue() {
    // Add an extension here only once it is implemented: naming one that is
    // not is reported as unknown, rather than accepted and doing nothing.
    static const std::vector<ExtDef> defs = {
        {"action-function-same-name", ExtReport::Ext, 'L', {"PSS157"},
            "an action type and a function of one name in one scope; 'X(' calls the function"},
        {"const-init-outer", ExtReport::Lax, 'L', {"PSS160"},
            "'const X = X' initializes from the outer constant X"},
        {"constraint-namespace", ExtReport::Lax, 'L', {"PSS161"},
            "a constraint named like a field of its type"},
        {"do-while", ExtReport::Ext, 'P', {"PSS155"},
            "C's 'do { } while (c);', as 'repeat { } while (c);'"},
        {"duplicate-import", ExtReport::Lax, 'L', {"PSS158"},
            "a function imported twice, the same way both times"},
        {"implicit-pss-top", ExtReport::Ext, 'L', {"PSS159"},
            "'extend component pss_top' with none declared declares an empty one"},
        {"override-fewer-params", ExtReport::Lax, 'L', {"PSS162"},
            "an override leaving out the base's trailing defaulted parameters"},
        {"replicate-labels", ExtReport::Lax, 'L', {"PSS153"},
            "labels inside a replicate with no label array, one set per copy"},
        {"semicolon-before-else", ExtReport::Lax, 'P', {"PSS156"},
            "a ';' between an 'if' body and its 'else'"},
        {"semicolon-optional", ExtReport::Lax, 'P', {"PSS151"},
            "the last item of a block may omit its ';'"},
    };
    return defs;
}

const ExtDef *LangExtensions::find(const std::string &name) {
    for (const ExtDef &d : catalogue()) {
        if (name == d.name) {
            return &d;
        }
    }
    return 0;
}

const ExtDef *LangExtensions::accepting(const std::string &code) {
    for (const ExtDef &d : catalogue()) {
        if (std::find(d.codes.begin(), d.codes.end(), code) != d.codes.end()) {
            return &d;
        }
    }
    return 0;
}

bool LangExtensions::enable(const std::string &name, const std::string &file) {
    if (!find(name)) {
        return false;
    }
    m_enables.emplace_back(name, file);
    return true;
}

void LangExtensions::addUnit(
        int32_t                 fileid,
        const std::string       &path,
        const std::string       &text,
        ast::IGlobalScope       *unit,
        IMarkerListener         *ml) {
    Unit &u = m_units[fileid];
    u.project.clear();
    u.spans.clear();
    for (const auto &e : m_enables) {
        if (e.second.empty() || e.second == path) {
            u.project.insert(e.first);
        }
    }

    std::vector<lint::pipeline::Waiver> forms;
    if (text.find("pssparser") != std::string::npos) {
        lint::pipeline::collectPragmas(path, text, forms, "allow");
    }
    if (unit && text.find("pssp_ext_pkg") != std::string::npos) {
        lint::pipeline::collectAnnotations(unit, path, forms, "pssp_ext_pkg", "allow");
    }
    lint::pipeline::sortWaivers(forms);

    std::vector<std::string> names;
    for (const ExtDef &d : catalogue()) {
        names.push_back(d.name);
    }
    for (lint::pipeline::Waiver &w : forms) {
        Span s;
        s.fileid = fileid;
        for (const std::string &n : w.selectors) {
            if (find(n)) {
                s.names.insert(n);
                continue;
            }
            if (!ml) {
                continue;
            }
            std::string msg = formName(w) + " names an unknown extension '" + n + "'";
            std::string near = lint::pipeline::suggest(n, names);
            if (!near.empty()) {
                msg += "; did you mean '" + near + "'?";
            }
            Marker m(msg, MarkerSeverityE::Warn, formLoc(w, fileid), UNKNOWN_EXT);
            ml->marker(&m);
        }
        if (w.selectors.empty() && ml) {
            Marker m(formName(w) + " names no extension; list them in "
                + (w.form == "annotation" ? "'.id'" : "the comment"),
                MarkerSeverityE::Warn, formLoc(w, fileid), UNKNOWN_EXT);
            ml->marker(&m);
        }
        s.w = std::move(w);
        if (!s.names.empty()) {
            u.spans.push_back(std::move(s));
        }
    }
}

void LangExtensions::dropUnit(int32_t fileid) {
    m_units.erase(fileid);
}

const LangExtensions::Span *LangExtensions::covering(
        const std::string &ext, const ast::Location &loc) const {
    auto it = m_units.find(loc.fileid);
    if (it == m_units.end()) {
        return 0;
    }
    for (const Span &s : it->second.spans) {
        if (s.names.count(ext)
                && lint::pipeline::LineCol(loc.lineno, loc.linepos) >= s.w.start
                && lint::pipeline::LineCol(loc.lineno, loc.linepos) < s.w.end) {
            return &s;
        }
    }
    return 0;
}

bool LangExtensions::isEnabled(const std::string &ext, const ast::Location &loc) const {
    auto it = m_units.find(loc.fileid);
    if (it == m_units.end()) {
        return false;
    }
    return it->second.project.count(ext) || covering(ext, loc);
}

bool LangExtensions::use(const std::string &ext, const ast::Location &loc) {
    auto it = m_units.find(loc.fileid);
    if (it == m_units.end()) {
        return false;
    }
    // A covering form is credited even when the project enables the
    // extension too: it is not unused while the code it covers needs it.
    if (const Span *s = covering(ext, loc)) {
        const_cast<Span *>(s)->w.used++;
        return true;
    }
    return it->second.project.count(ext) != 0;
}

void LangExtensions::relax(IMarker *m) {
    std::string code = m->id().empty() ? lint::catalog::codeFor(m->msg()) : m->id();
    const ExtDef *d = accepting(code);
    if (!d || m->severity() != MarkerSeverityE::Error) {
        return;
    }
    if (use(d->name, m->loc())) {
        m->setSeverity(d->report == ExtReport::Lax
            ? MarkerSeverityE::Warn : MarkerSeverityE::Info);
        m->setMsg(m->msg() + " (accepted: extension '" + d->name + "')");
    } else {
        m->setMsg(m->msg() + "; extension '" + d->name + "' accepts it");
    }
}

void LangExtensions::reportUnused(IMarkerListener *ml) {
    for (const auto &u : m_units) {
        for (const Span &s : u.second.spans) {
            if (s.w.used || !ml) {
                continue;
            }
            Marker m(formName(s.w) + " for '" + join(s.w.selectors)
                + "' accepted nothing; delete it if the code no longer needs it",
                MarkerSeverityE::Warn, formLoc(s.w, s.fileid), UNUSED_EXT);
            ml->marker(&m);
        }
    }
    clearUnits();
}

void LangExtensions::clearUnits() {
    m_units.clear();
}

bool LangExtensions::pathGlobMatches(const std::string &pattern, const std::string &relPath) {
    return lint::pipeline::globMatchesPath(pattern, relPath);
}

}
