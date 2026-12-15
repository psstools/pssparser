/****************************************************************************
 * LangExtensions.h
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
 *
 * Language extensions: non-standard PSS accepted where a model enables it
 * (docs/design/extensions.md, docs/extensions.rst).
 *
 * An extension is enabled at a location when the project enables it for the
 * file (enable()), or an enabling form covers the location:
 *
 * - `@pssp_ext_pkg::allow {.id = "name[, name]"}`: as an element annotation, the
 *   element; standalone, to the end of the enclosing scope (at file scope,
 *   the rest of the file);
 * - `// pssparser allow name[, name]`: that line, or, alone on its line, the
 *   next line that holds code.
 *
 * The forms and spans are the source waivers' (lint/pipeline/Waivers.h).
 * Spans are collected per unit after it is parsed (addUnit), so they are
 * known to every link pass. Whoever applies an extension asks use(), which
 * records the use; an enabling form that no use reached is reported after
 * the link (reportUnused).
 ****************************************************************************/
#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "pssp/IMarkerListener.h"
#include "pssp/ast/Location.h"
#include "lint/pipeline/Waivers.h"

namespace pssp {

namespace ast { class IGlobalScope; }

/** How a use of an extension is reported. */
enum class ExtReport {
    Lax,        // a warning: the form is an error the extension excuses
    Ext         // a note: the form adds something the LRM does not have
};

/** One extension of the catalogue. */
struct ExtDef {
    const char                  *name;
    ExtReport                   report;
    /** 'P' parse, 'L' link, 'S' semantics (extensions.md §4). */
    char                        layer;
    /** The error codes it accepts, for a P extension. */
    std::vector<std::string>    codes;
    const char                  *summary;
};

class LangExtensions {
public:

    /** Every extension pssparser implements, in name order. */
    static const std::vector<ExtDef> &catalogue();

    static const ExtDef *find(const std::string &name);

    /** The P extension that accepts error `code`; null when there is none. */
    static const ExtDef *accepting(const std::string &code);

    /**
     * Enable `name` in the file named `file` (as the parse names it), or in
     * every file when `file` is empty. Applies to files parsed from then on.
     * Matching a configuration's globs to files is the host's
     * (pathGlobMatches). False, changing nothing, for an unknown name.
     */
    bool enable(const std::string &name, const std::string &file="");

    /**
     * Whether the configuration glob `pattern` takes `relPath`, '/'
     * separated and relative to the configuration's directory: the rule of
     * `[[lint.overrides]] files`, so `[[language.overrides]]` matches the
     * same files.
     */
    static bool pathGlobMatches(const std::string &pattern, const std::string &relPath);

    /** The project-level enables, as enable() received them. */
    const std::vector<std::pair<std::string, std::string>> &enabled() const {
        return m_enables;
    }

    /**
     * Record unit `fileid`, named `path`: the project-level enables that
     * match it, and its enabling forms. An enabling form naming an unknown
     * extension is reported to `ml` (PSSP207).
     */
    void addUnit(
        int32_t                 fileid,
        const std::string       &path,
        const std::string       &text,
        ast::IGlobalScope       *unit,
        IMarkerListener         *ml);

    /** Forget unit `fileid`'s spans: its parse failed, so its id is reused. */
    void dropUnit(int32_t fileid);

    /** Whether `ext` is enabled at `loc`; records nothing. */
    bool isEnabled(const std::string &ext, const ast::Location &loc) const;

    /**
     * Whether `ext` is enabled at `loc`, its deciding location
     * (extensions.md §3.3); if it is, the use is recorded against the
     * enabling form that covers `loc`.
     */
    bool use(const std::string &ext, const ast::Location &loc);

    /**
     * Apply the P extensions to a held parse marker: if one that accepts its
     * code is enabled at its location, the marker becomes a warning or note
     * naming it (and the use is recorded); if not, the message names the
     * extension that would accept it.
     */
    void relax(IMarker *m);

    /** Report the enabling forms no use reached (PSSP208), then forget all spans. */
    void reportUnused(IMarkerListener *ml);

    /** Forget all spans (a new parse after a link reuses the fileids). */
    void clearUnits();

private:
    struct Span {
        lint::pipeline::Waiver  w;      // the form, its names and span
        int32_t                 fileid;
        std::set<std::string>   names;  // the known names it enables
    };

    struct Unit {
        std::set<std::string>   project;    // enabled for the whole file
        std::vector<Span>       spans;
    };

    const Span *covering(const std::string &ext, const ast::Location &loc) const;

private:
    std::vector<std::pair<std::string, std::string>>    m_enables;
    std::map<int32_t, Unit>                             m_units;
};

}
