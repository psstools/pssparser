# Language extensions: enabling non-standard PSS by scope

Status: accepted (2026-12-15); see §5. Source: the pssc compatibility
feedback of 2026-12-14 (a ~340-file production model written for another
PSS tool). Item numbers below are that feedback's (§1 table); testcase
numbers are its `tests/NN_*.pss`.

## 1. Problem

A model written for another tool uses constructs the LRM forbids, or that
it does not define. pssparser should be able to accept them on request,
without accepting them everywhere and without a project-wide switch that
also excuses new code. The request has to be able to come from the source
itself, next to the code that needs it.

## 2. What exists already

Three mechanisms are close to this, and the design reuses them rather than
adding a fourth way to say "this region is different":

* **Source waivers** (`docs/waivers.rst`, `src/lint/pipeline/Waivers.*`).
  An annotation `@lint_pkg::waive {...}` (element form: the element that
  follows; standalone form, ending in `;`: to the end of the enclosing
  scope, or of the file at file scope) and a comment
  `// pssparser waive ID: reason` (that line or the next). Recognised by
  qualified name in the AST, so spans are known after **parse**, before
  link. `lint_pkg` is built in and needs no import. An unrecognised
  annotation is disregarded by other tools (LRM 7.13), so the source stays
  portable. Unused waivers are reported (PSSP202).
* **Demotable errors** (`MarkerCollector::demotable()`, today only PSS151).
  pssparser builds exactly the AST the correct form would give, so a host
  may lower the error's severity and the model still links.
* **`[severity]`** in `.pssparser.toml`, and `Parser.set_severity`.

Waivers deliberately never cover an error: "waiving it would report
success for a run that compiled nothing". That rule stays. An extension
is a different statement: not "this finding is intended" but "this region
is written in a dialect; build it accordingly". So it gets its own
annotation, with the waiver's spans and plumbing.

## 3. Proposal

### 3.1 Source forms

```pss
// one element
@pssp_ext_pkg::allow {.id = "action-function-same-name"}
component dev_c { ... }

// standalone: to the end of the enclosing scope (file scope: rest of file)
@pssp_ext_pkg::allow {.id = "semicolon-optional, string-cast"};

// one line, or the next line holding code
do_it();   // pssparser allow string-cast
```

* `pssp_ext_pkg` is built in, like `lint_pkg`: no import, written fully
  qualified, declared in `src/stdlib/pssp_ext_pkg.pss` for other tools to copy.
  Not `ext_pkg`: PSS merges packages of one name, so a model's own
  `ext_pkg` (one is in pssparser's lint fixtures) would have been merged
  with it.
* `.id` names extensions (§4), comma-separated; an unknown name is
  reported with the nearest match, as PSSP203 does for waivers.
* No `.reason` field: an extension is a dialect, not an excuse.

### 3.2 Project form

```toml
[language]
extensions = ["semicolon-optional"]        # everywhere
[[language.overrides]]
files = ["vendor/legacy/**"]
extensions = ["action-function-same-name", "string-cast"]
```

`[extensions]` is taken (checker plug-ins), so the table is `[language]`,
and its per-path tables are shaped and matched as `[[lint.overrides]]`
are. The command line has `--allow NAME`. The session takes an exact file
name, or none for every file; matching globs to files is the host's, with
the session's `pathGlobMatches` (the lint overrides' matcher). pssc passes
the same set through (`pssc parse --allow NAME`, and its own
configuration), so pssc and pssparser agree on what was enabled.

Precedence: an extension is enabled at a location if the configuration
enables it for the file, or a source form covers the location. There is no
"disable" form; nothing turns an extension off inside a region that
enabled it.

### 3.3 What "enabled at a location" means

Each extension names its **deciding location**: the one source position
whose coverage decides. For a relaxed diagnostic it is the diagnostic's
primary location. For a resolution change it is the declaration that is
non-standard (the second of two clashing declarations; the label inside the
replicate; the constraint named like a field), never the reference that
reaches it, so a model cannot get two answers for one declaration.

### 3.4 Reporting

* Every use of an extension is reported, as a warning for a **LAX** item
  and as a note for an **EXT** item, with the extension's name, so a run
  shows how much of the dialect a model uses. A use keeps the code of the
  error it relaxes, so `[severity]` turns it off by that code.
* An enabling form that covers no use is reported, PSSP208, after the link
  (so that link-level uses count); an unknown name is PSSP207.
* Without the extension, the error is unchanged, and its message names the
  extension that would accept it.

## 4. The extensions, by layer

The layer decides how an extension is implemented, and whether pssparser
alone can deliver it. Three kinds:

* **Parse (P)**: the grammar must accept the form. The parser always
  accepts it and emits a demotable diagnostic; enabling demotes it at the
  covered location. This only works where accepting the form cannot change
  how correct code parses, and where the AST built is the standard one
  (PSS151's rule).
* **Link (L)**: the form parses today; name resolution or a semantic check
  decides differently. The linker asks "is extension X enabled at this
  declaration?" at the point it decides. The spans are built after parse,
  so they are available to every link pass.
* **Semantics (S)**: accepting the form gives the model a meaning the LRM
  does not define. pssparser can accept it, but the meaning belongs to the
  consumer: pssc's IR and every target must implement it or refuse it with
  a location. These need a definition from the tool that originated them
  before they are implemented.

| Item | Testcase | Construct | Today | Kind | Proposed name |
|---|---|---|---|---|---|
| 6 | 09 | last constraint of `{ }` without `;` | PSS151 (demotable) | P | `semicolon-optional` |
| 14 | 10 | last procedural statement without `;` | PSS151 (was PSS020) | P | `semicolon-optional` |
| 17 | 08 | `};` before `else` (constraint and procedural) | PSS156 (was PSS026) | P | `semicolon-before-else` |
| 11 | 06 | `do { } while (c);` | PSS155 (was PSS026) | P, maps to `repeat while` | `do-while` |
| 13 | 07 | `super;` nested in a statement | PSS028 | P + S | `nested-super` |
| 12 | 05 | `(string)` cast | PSS028 | P + S | `string-cast` |
| 3 | 12 | action and function with one name | PSS157 (was PSS003, PSS006) | L | `action-function-same-name` |
| 22 | 18 | constraint named like a field | PSS161 (was PSS003) | L | `constraint-namespace` |
| 4 | 03, 03d | label in an unlabeled `replicate` | PSS153 (demotable; no PSS002 cascade) | L | `replicate-labels` |
| 20 | 16 | `static const X = X` meaning the outer X | PSS160 (was PSS118) | L | `const-init-outer` |
| 15 | 15 | identical `import function` twice | PSS158 (was PSS003) | L | `duplicate-import` |
| 18 | 21 | override omits trailing defaulted parameters | PSS162 (was PSS009) | L (S in pssc) | `override-fewer-params` |
| 19 | 19 | implicit `component pss_top` | PSS159 (was PSS002) | L | `implicit-pss-top` |
| 7 | 14 | `import ... function` of an instance function | PSS019/PSS002 | L + S | `import-instance-function` |
| 21 | 17 | assignment to a `foreach` iterator | PSS123 | L + S | `foreach-iterator-write` |
| 2 | 11 | `packed_copy(dst, src)` | PSS002 | S (library) | `packed-copy` |
| 5 | 13 | claim attributes `exclude_mode`, `skip_allocation` | PSS002 | S (library) | `addr-claim-attrs` |

Notes on the harder rows:

* **P and the grammar.** `do {` and `(string)` are unambiguous today: no
  standard parse starts that way. `};` before `else` is: the `;` is an
  empty statement only where `else` cannot follow. Item 14 could not ride on
  the PSS020 recovery, as this note first assumed: prediction looked through
  the missing `;` and chose the wrong statement, so the `else` after it
  cascaded. A simple statement now ends in `procedural_stmt_end`, a `;` or
  nothing before `}` (a predicate), reported as PSS151 like the constraint
  form; PSS020 stays for a `;` missing anywhere else, and is not demotable.
* **Item 3** resolves by position: `do X`, `action X`, `extend action X`
  and a label's `: X` name the action type; `X(` names the function. An
  activity has no function call (only `symbol_call`), so the position is
  never ambiguous. Without the extension, LRM 18.3 requires unique names.
  Done as: the action keeps the symbol-table entry, so every lookup finds
  it; the function is a child of the scope with no entry, and a call
  (`X(` or a member `c.X(`) whose lookup lands on an action asks for the
  function beside it (`NameLookup::functionBeside`). The deciding location
  is the second declaration, in either order, in one body or across an
  `extend`. The clash is its own code, PSS157, so that demoting it is not
  demoting every PSS003; demoting it enables the extension, since the
  linker must build the model the extension's way for it to link.
* **Item 4** is not only a diagnostic: the linker must bind the labels in
  the replicate's scope, or the "unknown identifier" cascade remains. Its
  meaning downstream (one label per copy; `bind` within the copy) matches
  the labeled form, so pssc's replicate lowering may need no change. To be
  confirmed against `ScNodeArray`.
  Done as: the unlabeled replicate's body is always a sub-activity level
  of its own, unnamed and reachable only from inside it, so a reference in
  the copy resolves (by the label's position, as under `repeat`) whether
  or not the extension is enabled; only PSS153, at each label, depends on
  it. The level is built for models already in error, so standard models
  are unaffected. pssc runs feedback case 03 on bc unchanged: each copy
  binds its own producer and consumer.
* **Item 18** is L in pssparser but S in pssc. pssparser accepts it (PSS162); pssc's part is below.
  Accepting `read32(addr_handle_t)` as an override of the 3.x
  `read32(addr_handle_t, mem_access_desc_s = {})` is a check pssparser can
  relax, but every call pssc delegates to an executor passes the base's
  full argument list (`targets/executors.py`, bc's `INSTR_F_AT` calls), so
  the override would be called with an argument it does not take. pssc
  must drop the trailing defaulted arguments for such an override, on
  every target, or refuse it with a location; until it does, accepting the
  override in pssparser would give the model a meaning nothing implements.
* **Library extensions (2, 5)** are declarations, not grammar: an
  `pssp_ext_pkg`-provided `function packed_copy(...)` and an `extend struct` of
  the claim base type, made visible only where enabled. Their semantics
  (width mismatch and field order for `packed_copy`; what `exclude_mode`
  and `skip_allocation` do to placement) must come from the originating
  tool, and pssc's address-claim placement would have to honour them.

## 5. Decisions (owner, 2026-12-15)

1. One annotation for every extension. `allow` also enables the parse-level
   relaxations (§4 P rows); `[severity]` keeps working for them as well.
2. Coverage is textual, like waivers: an `allow` on a declaration does not
   cover an `extend` of it written elsewhere.
3. S extensions ship in pssparser; pssc refuses each in its gate with a
   location until a target implements it, so a model that parses is never
   silently given a meaning.
4. Items 11 and 17 follow the feedback's tags: `do-while` is EXT (note),
   `semicolon-before-else` is LAX (warning).

## 6. Plan

Status (2026-12-15):

* Steps 1 and 2 done: `src/LangExtensions.*`; tests in
  `tests/python/parsing/test_lang_extensions.py`.
* Step 3 done: `semicolon-optional` (PSS151, constraints and procedural
  statements), `do-while` (PSS155), `semicolon-before-else` (PSS156);
  tests in `tests/python/parsing/test_compat_forms.py`.
* Step 4 under way: `action-function-same-name` (PSS157),
  `replicate-labels` (PSS153), `duplicate-import` (PSS158) and
  `implicit-pss-top` (PSS159), `const-init-outer` (PSS160) and
  `constraint-namespace` (PSS161) done; tests in `tests/python/linking/`:
  `test_action_function_same_name.py`, `test_replicate_labels_ext.py`,
  `test_duplicate_import_ext.py`, `test_implicit_pss_top_ext.py`,
  `test_const_init_outer_ext.py`, `test_constraint_namespace_ext.py`.
  Item 18: `override-fewer-params` (PSS162) done in pssparser
  (`test_override_fewer_params_ext.py`); `checkParamListConsistency` compares
  only the override's parameters. pssc's part: see the note on it.
  `const-init-outer` looks the name up again passing over the declaration
  (`NameLookup::skipping`) and rebinds the reference to what it finds.
  `implicit-pss-top` adds `component pss_top { }` to the AST of the first
  extension's file, before the symbol tree is built, so every consumer
  (pssc's IR included) reads an ordinary component.
  Item 15 is decided after resolution: the symbol tree records a repeated
  import and adds no second import spec; `checkDeclarationConsistency`
  compares the declarations (quietly, when there is a repeat): when they
  agree the repeat is PSS158, else "already imported" (PSS003) and the
  disagreement (PSS009), as before.
* Step 5 in part: pssc passes `--allow` through (`compile`, `parse`,
  `cuts`, `test`, `build`) and shows each use; it does not read a
  `[language]` table yet, and there is no S extension to gate.

1. Span table: generalise `Waivers` span collection so it yields `allow`
   spans too; build it after parse; expose `isEnabled(ext, file, line, col)`
   to link passes and to marker filtering.
2. `pssp_ext_pkg.pss`, the extension catalogue (name, kind, codes it relaxes),
   the config table, PSSP-style reports for unknown and unused enabling
   forms; Python, TS and C API to set the project-level set.
3. P rows: `semicolon-optional` (PSS151 + PSS020), then `do-while`,
   `semicolon-before-else`.
4. L rows, ordered by the feedback's impact: 3, 4, then 15, 18, 19, 20, 22.
5. pssc: pass the set through; gate S extensions with a located refusal.
6. S rows, once their semantics are specified: 2, 5, 7, 12, 13, 21.
