TypeScript API
==============

``@psstools/pssparser`` is the pssparser C++ core compiled to WebAssembly,
with a TypeScript API. It runs under Node and in a browser, with no native
build step for consumers and no filesystem dependency.

The API is a transliteration of the Python :class:`~pssparser.parser.Parser`
(see :doc:`quickstart`). Method names are camelCase, return types and error
behaviour match, and the marker shape is the same. Where the two differ, the
runtime forced it:

.. list-table::
   :header-rows: 1
   :widths: 20 30 30 40

   * -
     - Python
     - TypeScript
     - Why
   * - Construction
     - ``Parser()``
     - ``await createParser()``
     - WebAssembly instantiation is asynchronous
   * - Cleanup
     - garbage collection
     - ``parser.dispose()`` / ``using``
     - the WASM heap is not reachable by the JavaScript collector
   * - AST access
     - live Cython proxies
     - JavaScript objects materialised by ``link()``
     - boundary cost; see `The AST boundary`_

Everything on this page is implemented in the released package. Both the
per-unit AST and the linked tree are checked against the native parser node for
node and field for field (`Verification`_).


Getting started
---------------

Install
^^^^^^^

.. code-block:: bash

   npm install @psstools/pssparser

The package carries the ``.wasm`` binary and has no runtime dependencies. Node
18 or later. To build it from a checkout instead, see `Building`_.

A first parse
^^^^^^^^^^^^^

.. code-block:: typescript

   import { createParser, ParseException } from '@psstools/pssparser';

   const parser = await createParser();
   try {
     parser.parseSources([
       { name: 'top.pss', content: 'component pss_top { action A { } }' },
     ]);
     console.log('parsed cleanly');
   } catch (e) {
     if (!(e instanceof ParseException)) throw e;
     for (const m of e.markers) {
       console.error(`${m.file}:${m.line}:${m.col}: ${m.severity}: ${m.message}`);
     }
   } finally {
     parser.dispose();
   }

The ``finally`` is the one piece of ceremony the Python API does not have. With
TC39 explicit resource management it collapses to:

.. code-block:: typescript

   using parser = await createParser();
   parser.parseSources([{ name: 'top.pss', content: src }]);

``using`` needs TypeScript 5.2 or later (or a runtime that supports it
natively) and a runtime with ``Symbol.dispose``.


Parser
------

``createParser(opts?)``
^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   function createParser(opts?: ParserOptions): Promise<Parser>;

   interface ParserOptions {
     /** Collect doc comments: the `docstring` field of any ScopeChild. */
     collectDocstrings?: boolean;
     /** Collect every comment, on statements as well as declarations.
      *  Implies collectDocstrings. */
     collectComments?: boolean;
     /** Where to fetch pssparser.wasm from; see Loading below. */
     wasmUrl?: string | URL;
   }

Both collection flags default off: collection costs time and memory that a
consumer which never reads a comment should not pay.

The first call instantiates the WebAssembly module and caches it. Later calls
reuse it, so a ``Parser`` is cheap after the first.

``parseSources(files)``
^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   parseSources(files: SourceFile[]): boolean;

   interface SourceFile {
     name: string;      // reported in markers; need not be a real path
     content: string;
   }

Parses in-memory sources. Throws :ref:`ts-parse-exception` if any source
produces an error-severity marker, having collected the markers first — so the
exception carries them and ``parser.markers`` is populated either way.

Parsing **stops at the first source that fails**, as the Python API does. One
marker collector serves the whole call, so after a failure later sources could
not be reported on independently anyway.

Sources that parse cleanly join the parser's environment and are visible to
later ``parseSources()`` calls. A source that fails does not.

.. admonition:: There is no ``parse(paths)``

   The Python ``Parser.parse`` opens paths itself. The TypeScript API
   deliberately omits it:

   * it is the only method that would need a filesystem, and omitting it lets
     the WebAssembly build use ``-sFILESYSTEM=0``;
   * that is what makes the package work unchanged in a browser;
   * a language server already has content in hand — editor buffers are
     unsaved text with no path — so it would use ``parseSources`` regardless.

   Under Node, path semantics are four lines:

   .. code-block:: typescript

      import { readFile } from 'node:fs/promises';

      const files = await Promise.all(
        paths.map(async (p) => ({ name: p, content: await readFile(p, 'utf8') }))
      );
      parser.parseSources(files);

.. _ts-link:

``link()``
^^^^^^^^^^

.. code-block:: typescript

   link(): RootSymbolScope;

Links every unit parsed so far and returns the linked root. Throws
:ref:`ts-parse-exception` if the link produces any error-severity marker —
**after** recording the root, which is the part worth knowing about.

Parsing checks one file at a time. Linking is what resolves references *across*
files, merges ``extend`` declarations into the types they extend, and builds the
symbol tree. A reference to a type in another file is not a parse error and is
not reported until here.

.. code-block:: typescript

   const parser = await createParser();
   try {
     parser.parseSources([
       { name: 'pkg.pss', content: 'package p { struct S { int a; } }' },
       { name: 'top.pss', content: 'import p::*; component pss_top { action A { p::S s; } }' },
     ]);
     const root = parser.link();
     for (const unit of parser.userUnits()) {
       console.log(parser.fileMap().get(unit.fileid), unit.children.length);
     }
   } finally {
     parser.dispose();
   }

Four behaviours are contractual, because each is one the Python implementation
got wrong first and now records in a comment:

Markers are collected whether or not the link succeeded
   Collecting only in the error branch dropped every warning from a successful
   link, and the CLI reported "0 errors in 0 files".

The whole marker list is re-sorted
   Parse-time and link-time markers are each internally sorted, and two sorted
   lists concatenated are not sorted.

**A failed link still records its root**
   Ownership of the units moves into the root inside ``link()``, so ``root``,
   ``userUnits()`` and ``fileMap()`` are usable after a ``ParseException``.
   What a failed link leaves you is the per-file view — each file's
   declarations and their doc comments. What it does not leave is a trustworthy
   cross-file view: that is what the error was about.

The builder is dropped
   It holds the units as borrowed pointers, and they now belong to the root. A
   ``parseSources()`` after a ``link()`` starts a fresh environment: the
   standard library is reloaded and user file ids restart at 1. Files parsed
   before the ``link()`` are not part of it: pass them again.

Linking twice on one parser is supported. The second call frees the first
root's C++ objects, but a ``RootSymbolScope`` you are holding is materialised
JavaScript and is unaffected.

``root``
^^^^^^^^

.. code-block:: typescript

   readonly root: RootSymbolScope | null;

The tree the last ``link()`` produced, or ``null`` before the first one. The
same object ``link()`` returned, not a second materialisation.

``userUnits()``
^^^^^^^^^^^^^^^

.. code-block:: typescript

   userUnits(): GlobalScope[];

The ``GlobalScope`` of each user-supplied file, in parse order. Empty before
``link()``. Built-in and standard-library units are filtered out by file id
(`File ids`_), so this is the list a tool iterating "the user's files" wants;
``root.units`` is the same list with those two prepended.

``fileMap()``
^^^^^^^^^^^^^

.. code-block:: typescript

   fileMap(): ReadonlyMap<number, string>;

File id to source name for the user files, populated by ``link()`` and valid
afterwards — including after a *failed* link. Returns a copy.

This is the mapping a consumer that runs after linking needs in order to turn a
node's ``location.fileid`` back into a name. ``link()`` snapshots it precisely
because the next parse reuses the same ids for different files.

``markers``
^^^^^^^^^^^

.. code-block:: typescript

   readonly markers: readonly Marker[];

Markers from every parse and link performed on this parser, sorted by
``(file, line, col)``. Returns a copy, so an array a consumer holds does not
change under the next parse.

Markers **accumulate** across calls, which is the Python behaviour. For a
one-shot tool that is what you want. For a language server re-parsing a buffer
on every keystroke it is not — the list grows without bound and every entry
duplicates the last pass. Call ``clearMarkers()`` between parses:

.. code-block:: typescript

   parser.clearMarkers();
   parser.parseSources([{ name: uri, content: document.getText() }]);

``setMaxErrors(n)``
^^^^^^^^^^^^^^^^^^^

Stop reporting further errors for a file after *n*. ``0`` (the default) is
unlimited: a library caller wants every diagnostic, and the cap is a
terminal-output affordance a CLI opts into. Only error-severity markers count
against it, and a file that reaches it gets one extra ``PSSP007`` marker
announcing the cutoff.

``enableProfiling(enable?)`` and ``getProfileInfo()``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   enableProfiling(enable?: boolean): void;
   getProfileInfo(): ProfileInfo | null;   // Readonly<Record<string, unknown>>

Turns on ANTLR's parse profiler for subsequent parses, and reads back what the
last one recorded. ``getProfileInfo()`` is ``null`` when profiling was off, when
nothing has been parsed, and after ``link()`` — which drops the builder holding
the data, so there is nothing to report rather than something stale.

``ProfileInfo`` is deliberately **opaque**. What the profiler reports is a
diagnostic aid whose shape is not obviously stable, and publishing a precise
type would turn "we now also count X" into a breaking API change. Today it
carries aggregate counters (``totalTimeInPrediction``, ``totalSLLLookaheadOps``,
``dfaSize``, ``tokenCount``, …), an ``llDecisions`` array, and a ``decisions``
array of per-decision records — each with ``ruleName``, ``invocations``,
lookahead counters, ambiguity and context-sensitivity counts, and resolved
``events``. Only decisions the parse actually reached are listed; ANTLR carries
an entry for every decision in the grammar and the rest are all zeroes.

``ruleName`` is what makes a profile actionable: a decision number names
nothing a grammar author can edit.

.. code-block:: typescript

   parser.enableProfiling();
   parser.parseSources([{ name: 'top.pss', content }]);
   const info = parser.getProfileInfo() as any;
   const hot = info.decisions
     .sort((a, b) => b.sllLookaheadOps - a.sllLookaheadOps)
     .slice(0, 5);

``loadRules(files)``, ``ruleDiagnostics`` and ``probeRules(text)``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   loadRules(files: RuleFile[]): RuleDiagnostic[];
   get ruleDiagnostics(): readonly RuleDiagnostic[];
   probeRules(text: string): RuleProbe;

   interface RuleFile { name: string; text: string; }
   interface RuleDiagnostic {
     code: string;                 // 'PSSP210' .. 'PSSP219'
     severity: 'error' | 'warning' | 'info';
     message: string;
     file: string; line: number; col: number;
     rule: string;                 // the rule's ID, or ''
     related?: { file: string; line: number; col: number };
   }
   type RuleProbe = 'rule-file' | 'empty' | 'not-yaml' | 'not-mapping' | 'no-key';

Loads ``pss-rules`` files (:doc:`lint-rule-authoring`) into the parser's lint
engine, in order, with the same loader as the CLI. The built-in rules are
loaded first, once. ``loadRules`` returns the diagnostics its files produced;
``ruleDiagnostics`` has every one so far. A bad rule is left out and the rest
of its file loads; an ID or name an earlier file already has is refused
(``PSSP217``).

``probeRules`` says whether a text is a rule file without loading it, for a
host that lists a rules directory: files that are not rule files are skipped
there. Text that is not valid YAML counts as a rule file when a line starts
``pss-rules:``, so that loading it reports the YAML error.

``runLint(request?)``
^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   runLint(request?: LintRequest): LintResult;

   interface LintRequest {
     enabled?: string[];       // rule IDs to run; omitted: every loaded rule
     selection?: LintSelection; // or the configuration, applied per file
     options?: Record<string, Record<string, string | number | boolean | string[]>>;
     maxSteps?: number;        // evaluation steps per rule per file; default 10^6
     gateErrors?: number;      // default: the error markers this Parser holds
     baseDir?: string;         // what the selection's file globs are relative to
   }
   interface LintResult {
     markers: Marker[];        // findings, PSSP220/221 failures, or PSSP230
     stats: LintRuleStats[];   // { id, matches, findings, steps, ns, errors }
     indexNs: number;          // building indexes: the run's, in no rule's ns
     problems: string[];       // request entries that were ignored
   }

Runs the loaded rules over the linked user files, in the core, with the same
engine as the CLI, so an editor and CI report the same findings. Call it after
``link()``. ``enabled`` lists the rules to run, and a rule not listed is never
evaluated; or ``selection`` gives the configuration, and each file runs the
rules its path enables. Most editors want ``lint()`` instead, which also
applies severities, waivers and the ``-W`` policy.

The gate: with any error marker from parse or link (or ``gateErrors`` above
0), no rule runs, and the one marker is ``PSSP230``, "lint skipped: N errors",
with ``file`` ``'<pssparser>'`` (exported as ``NO_FILE``) and line 0. The
markers are returned, not added to ``markers``. Their messages carry no
``[ID]`` prefix; ``code`` is the rule's ID.

``lint(options?)``
^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   lint(options?: LintOptions): LintReport;

   interface LintOptions {
     selection?: LintSelection;  // .pssparser.toml as parsed: [lint], [severity], [warnings]
     sources?: { name: string; content: string }[];  // for source waivers
     waivers?: boolean;          // false: no source waivers
     maxSteps?: number;
     baseDir?: string;
   }
   interface LintReport {
     diagnostics: LintDiagnostic[];  // what the CLI would print, sorted
     waived: LintDiagnostic[];       // each with its `waiver`
     waivers: (Waiver & { ids: string[]; used: number })[];
     stats: LintRuleStats[];
     indexNs: number;
     problems: string[];
   }
   interface LintDiagnostic extends Marker {
     originalSeverity?: string;  // before -Werror promoted it
     werror?: string;            // the flag that did: '-Werror', '-Werror=style'
     waiver?: Waiver;
   }

The editor's one call: the parse and link markers and the rules' findings,
finished in the core as the CLI finishes them. In order: lint findings the
selection does not enable for their file are dropped; ``[severity]`` applies
(``off`` drops); source waivers from ``sources`` apply, and their hygiene
markers (``PSSP202``-``PSSP205``, ``PSSP004``) join the diagnostics; then
``[warnings]``: ``none = true`` drops warnings, and ``error`` promotes. The same
model, configuration and rules give the same diagnostics as ``pssparser
--format json`` (the ``finish`` cases of ``ts/test/lint-parity.test.ts`` check
it). After a failed parse or link the rules do not run and ``PSSP230`` says
so, as on the command line.

``selection`` is the TOML as parsed, keys as written; the host reads the file
(``[lint] rules = [...]`` names rule files, which the host loads with
``loadRules``). As on the command line, the built-in rules are in the
``nursery`` tier and no profile runs them, not even ``all``: select them by ID,
name or tier.

.. code-block:: typescript

   const sources = [{
     name: 'top.pss',
     content: 'component pss_top { action a { rand int x; constraint { x == x; } } }',
   }];
   parser.parseSources(sources);
   parser.link();
   const report = parser.lint({
     sources,
     selection: { lint: { select: ['nursery'] } },
   });
   for (const d of report.diagnostics) {
     console.log(`${d.file}:${d.line}: ${d.code} ${d.message}`);
   }
   // top.pss:1: LINT102 both sides of '==' are the same expression, so it is always true

Not here: Python checker extensions, which only the CLI runs,
and the baseline.

Language extensions
^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   extensions(): LanguageExtension[];   // { name, report, layer, codes, summary }
   enableExtension(name: string, files?: string[]): void;
   demotableCodes(): string[];
   setSeverity(code: string, severity: 'warning' | 'info' | 'hint'): void;
   pathGlobMatches(pattern: string, relPath: string): boolean;

``extensions()`` lists the forms pssparser accepts beyond the standard
(:doc:`extensions`). ``enableExtension()`` allows one in the named sources, or
in every source, for the parses that follow. ``setSeverity()`` reports the error
of such a form at a lower severity, so that the model still links; it takes only
the codes ``demotableCodes()`` lists, and throws for any other.
``pathGlobMatches()`` applies the glob rule of the configuration file, for a
host that turns ``files = [...]`` into the list ``enableExtension()`` wants.

``targetOf(path)``
^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   targetOf(path: SymbolRefPath | null | undefined): ScopeChild | null;
   get refTargetStats(): RefTargetStats | null;

The declaration a resolved reference names: the basis of go-to-definition. A
reference's ``target`` is a ``SymbolRefPath``, a list of index steps from the
root, not a node. ``null`` for a path that did not resolve, or that comes from
another tree than the last ``link()``'s. ``refTargetStats`` counts how many
references of the last link resolved.

``inactiveRegions()``
^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   inactiveRegions(): InactiveRegion[];  // { fileid, startLine, startCol, endLine, endCol }

The parts of the user files that a ``compile if`` left out, for an editor to
grey. Positions are 1-based and inclusive. Empty before ``link()``.

``catalog()`` and the lint steps
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   catalog(): Catalog;
   setHostMarkers(markers: readonly HostMarker[], refused?: readonly string[]): string[];
   resolveSelection(selection: LintSelection, paths?: readonly string[]): SelectionResult;
   collectWaivers(sources: readonly SourceFile[]): Waiver[];
   applyWaivers(waivers, diagnostics, ran?): WaiverResult;

``catalog()`` has every marker the engine knows, with its summary, details and
documentation link, for hovers and ``codeDescription``. The rest are the steps
of ``lint()`` on their own, for a host with diagnostics of its own:
``setHostMarkers()`` declares its markers, ``resolveSelection()`` says which
rules each path gets, and the last two find and apply source waivers
(:doc:`waivers`).

``dispose()``
^^^^^^^^^^^^^

Releases the WebAssembly-side parser. **Required, not an optimisation**: the
WASM heap is not reachable by the JavaScript garbage collector, so nothing else
will free it.

Idempotent — calling it twice is not an error, so a ``finally`` that runs after
an explicit dispose is fine. Afterwards a method that needs the core
(``parseSources()``, ``link()``, ``lint()``, ...) throws.

Markers and AST objects already materialised are plain JavaScript and survive
disposal — ``root``, ``userUnits()`` and ``fileMap()`` all keep working after
``dispose()``, and so does ``markers``. That is deliberate: a language server can hold the last good tree
while disposing the parser that produced it.

A ``FinalizationRegistry`` warns on the console when a parser is collected
without being disposed. That is a development aid and never a substitute:
finalizers are not guaranteed to run at all, so nothing may depend on it.

.. _ts-parse-exception:

``ParseException``
^^^^^^^^^^^^^^^^^^

.. code-block:: typescript

   class ParseException extends Error {
     readonly markers: readonly Marker[];
   }

Thrown when a parse or link produces any error-severity marker. ``message`` is
the multi-line summary, one line per marker, in the same format the Python API
produces.

Everything else that can go wrong is a plain ``Error``: a schema-hash mismatch,
use after ``dispose()``, or a trap escaping WebAssembly.


Markers
-------

.. code-block:: typescript

   type MarkerSeverity = 'error' | 'warning' | 'info' | 'hint';

   interface Marker {
     severity: MarkerSeverity;
     message: string;
     file: string;
     line: number;      // 1-based
     col: number;       // 1-based
     extent: number;    // characters in the primary span; -1 if unknown
     related: MarkerRelation[];
     code?: string;     // "PSS020"
     fix?: MarkerFix;   // a repair the parser can offer, when it has one
   }

   interface MarkerRelation {
     file: string;
     line: number;
     col: number;
     label: string;
   }

   // Replace `extent` characters at line:col with `replacement`. The span is
   // the fix's own: an insertion has extent 0.
   interface MarkerFix {
     file: string;
     line: number;
     col: number;
     extent: number;
     replacement: string;
   }

Field for field this is what the Python API returns; see :doc:`markers` for the
catalogue of codes.

Two differences worth knowing:

``severity`` has no ``'unknown'``
   Python maps an unrecognised severity to the string ``"unknown"``. This union
   does not, because a consumer forced to write a branch for ``'unknown'`` is
   writing a branch for a core bug, not for anything a PSS source can cause.
   The binding throws at the boundary instead.

``code`` is optional in the type
   The core gives each of its markers a code. The type still allows for one
   without, so check it before you use it as a key.

Mapping to LSP diagnostics is direct, remembering that LSP is 0-based on both
axes and markers are 1-based:

.. code-block:: typescript

   import { DiagnosticSeverity } from 'vscode-languageserver';

   const SEVERITY = {
     error: DiagnosticSeverity.Error,
     warning: DiagnosticSeverity.Warning,
     info: DiagnosticSeverity.Information,
     hint: DiagnosticSeverity.Hint,
   } as const;

   const diagnostic = {
     severity: SEVERITY[m.severity],
     message: m.message,
     code: m.code,
     range: {
       start: { line: m.line - 1, character: m.col - 1 },
       end:   { line: m.line - 1, character: m.col - 1 + Math.max(m.extent, 0) },
     },
     relatedInformation: m.related.map((r) => ({
       message: r.label,
       location: {
         uri: r.file,
         range: {
           start: { line: r.line - 1, character: r.col - 1 },
           end:   { line: r.line - 1, character: r.col - 1 },
         },
       },
     })),
   };

File ids
^^^^^^^^

Units are numbered as they are created:

.. list-table::
   :header-rows: 1
   :widths: 10 20 60

   * - fileid
     - Unit
     - Notes
   * - ``-1``
     - builtins
     - synthesised types with no source text
   * - ``0``
     - standard library
     - loaded lazily on the first parse; see below
   * - ``1..``
     - user files
     - in the order passed to ``parseSources()``

The constants ``FILEID_BUILTIN`` and ``FILEID_STDLIB`` are exported.

The standard library loads itself
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A caller never asks for the PSS standard library and never has to. The first
parse on a ``Parser`` loads it into unit 0 before touching user input, which is
why user file ids start at 1. It is compiled into the ``.wasm`` as bytes, not
read from disk — which is what lets the build run with no filesystem at all.

The load costs about 10 ms and is paid **once per Parser**, and again by the
first parse after a ``link()``. Creating a parser per document pays it per
document; that is the trade-off against reusing one parser, discussed under
`Reusing a parser`_.


AST helpers
-----------

The AST classes are generated from the same ``ast/*.yaml`` as the C++ and
Python bindings, and are re-exported as a namespace:

.. code-block:: typescript

   import { ast, walkScope, childrenOf, getNodeName, findNodeAtPosition,
            prettyPrint } from '@psstools/pssparser';

   if (node instanceof ast.Action) { /* ... */ }

``import * as ast from '@psstools/pssparser/ast'`` gives the same classes
without the parser. Fields are plain properties: ``getDocstring()`` in Python is
``docstring`` here.

``walkScope(scope)``
   Depth-first generator over every node beneath *scope*, yielding each node
   before descending into it.

``getNodeName(node)``
   The declared name, or ``null``. Handles both named forms in the schema —
   ``NamedScope`` for containers, ``NamedScopeChild`` for leaves — which are
   unrelated classes.

``findNodeAtPosition(root, pos)``
   The deepest node at or before a **0-based** ``{line, character}``. "At or
   before" rather than "containing", because nodes carry a start location but
   not reliably an end.

``prettyPrint(node)``
   Indented debug dump of a subtree.

``childrenOf(node)``
   The immediate children of *node*, whichever container form it takes. Use
   this rather than reaching for ``.children`` when writing your own traversal
   — see the warning below for why. ``walkScope`` cannot express a walk that
   needs depth or that prunes; this can.

.. warning::

   **Two container classes, not one.** ``Scope`` and ``SymbolChildrenScope``
   both hold children and neither is an ancestor of the other. ``ActivityDecl``
   is on the second branch. A traversal written against ``instanceof Scope``
   alone typechecks, runs, passes tests, and silently returns nothing for every
   activity body.

   These helpers handle both. If you write your own traversal, drive it from
   ``childrenOf`` rather than reproducing the test.

Position types are declared locally rather than imported from an LSP package,
so this package has no dependency on an editor protocol. They are structurally
identical to ``vscode-languageserver``'s ``Position``, so either can be passed
without conversion.


Tokens and the syntax tree
--------------------------

For a tool that works on the text, such as a formatter or a highlighter, two
functions stand beside the ``Parser``. They match :doc:`source_tools`, which
explains the guarantees:

.. code-block:: typescript

   import { initPssParser, tokenize, tokenTypeName, parseCst } from '@psstools/pssparser';

   await initPssParser();               // both are synchronous: load the module first
   const src = 'component a { } // top';
   for (const t of tokenize(src)) {     // every character, comments and spaces included
     console.log(tokenTypeName(t.type), JSON.stringify(t.text));
   }
   const cst = parseCst(src);           // { tokens, root, numSyntaxErrors }
   console.log(cst.root?.rule, cst.numSyntaxErrors);   // compilation_unit 0

``start`` and ``stop`` count code points; ``utf16Start`` and ``utf16End`` are the
offsets JavaScript strings and LSP positions use.


The AST boundary
----------------

**The AST is materialised into JavaScript objects by** ``link()``. It is not
proxied over WebAssembly memory.

The alternative — a proxy per node — would put a WASM call under every
``.location.lineno``, and consumers walk the AST by field access.

The transfer itself is a small part of the cost; walking the tree and rebuilding
it on the JavaScript side are the rest. ``node wasm/spike.mjs`` measures the
steps in a checkout with a built ``.wasm``.

The wire format is generated from the AST schema by ``astbuilder gen-wasm``,
which emits both halves — the C++ writer and the TypeScript reader — in one run
from one schema. That is the whole reason it is generated: a writer and a reader
from different schema revisions put values in the wrong fields, silently. The
schema hash (`Loading`_) catches the case where the two were nonetheless
built apart.

Three consequences are observable and worth stating:

Returned AST objects are plain class instances
   They are not backed by WASM memory and survive ``dispose()``. This is a
   feature: a language server can hold the last good AST while re-parsing.

They are snapshots
   Linking again produces new objects; nothing mutates in place. A node held
   across a link is stale.

Identity is not preserved across links
   ``===`` between nodes from two links is always false. Key on
   ``(fileid, location)``, never on object identity.

What ``link()`` costs
^^^^^^^^^^^^^^^^^^^^^

The linked root owns *every* unit plus the merged symbol tree, so one call
carries the standard library and the builtins whatever the user file's size.
That is a floor of about 5 ms per ``link()``, measured on an empty source with
the 3.9.0 package (see `Build characteristics`_), and for a small file it is
nearly the whole cost.

A language server linking on each keystroke pays that per keystroke. If it ever
matters, link less often: on save, or on idle.

Cross-unit references resolve after linking, and not before
   A reference whose target is in another unit cannot be written when units are
   serialised one at a time: there is no id for a node outside the buffer, and
   the generated element types are non-nullable, so the entry is dropped. Under
   ``link()`` every unit is in the same buffer and the loss goes away. This is
   checked rather than asserted — see `Verification`_.


Loading
-------

.. code-block:: typescript

   function initPssParser(opts?: { wasmUrl?: string | URL }): Promise<PssParserModule>;

``createParser()`` instantiates the module on first call and caches it;
concurrent calls share one in-flight instantiation rather than racing to start
several.

Call ``initPssParser()`` directly to control *when* that cost is paid — an
extension activating eagerly, a page preloading — or to supply a ``wasmUrl``
when a bundler has relocated the binary:

.. code-block:: typescript

   // during activation, before the first document arrives
   await initPssParser({ wasmUrl: new URL('./pssparser.wasm', import.meta.url) });

Options are honoured only by the call that actually instantiates. There is one
module per process, and silently replacing it would invalidate every live
parser.

The schema hash
^^^^^^^^^^^^^^^

The ``.wasm`` and the generated TypeScript classes are built from the same
``ast/*.yaml`` and each carries a hash of it. **The hashes are compared at load
and a mismatch is fatal.**

This is the single highest-value defensive check in the package. Without it,
the symptom of a skewed build is a field read from the wrong slot: a string
that arrives as an integer, a child list off by one, a node deserialised into
the wrong class. Nothing about any of those points at the build. With it, the
failure is one sentence naming both hashes:

.. code-block:: text

   pssparser: AST schema mismatch between the WASM core and the generated
   TypeScript classes.
     wasm/pssparser.wasm : 15d0a733...
     src/ast/generated   : 8b1c40f2...
   The two were built from different ast/*.yaml. Re-run `npm run generate`.

The fix is always ``npm run generate``.


Reusing a parser
----------------

One builder serves a ``Parser`` for its lifetime, and that is deliberate rather
than an optimisation. Compile-time expressions are evaluated during AST
construction and may reference types and constants declared by a
previously-parsed unit (PSS 3.1 §19.1.2). A builder per call would restart that
environment, so a second call could not see the first call's constants:

.. code-block:: typescript

   const parser = await createParser();
   parser.parseSources([{ name: 'consts.pss', content: 'package p { const int W = 8; }' }]);
   // `p::W` resolves here only because the same builder saw consts.pss
   parser.parseSources([{ name: 'uses.pss',   content: 'import p::*; ... bit[p::W] f; ...' }]);

For a language server this cuts both ways, and the trade-off is not yet settled
by measurement:

* A **long-lived parser** amortises the standard-library load and keeps the
  cross-unit environment, which is what a workspace needs.
* A **parser per document version** is unambiguously correct and pays the
  standard-library load on every parse.

Whether a long-lived parser handles workspace edits cleanly is untested in
every existing consumer, including the Python one. Until it is measured, prefer
a fresh parser per document version if correctness matters more than latency,
and remember ``clearMarkers()`` if you do reuse one.


Building
--------

The TypeScript AST classes, the tree walkers the tests use, and the WebAssembly
binary are generated and not committed. All are reproducible from a clean checkout.

.. code-block:: bash

   ivpm update -d ts-build

   cd ts
   npm install
   npm run gen:ast               # astbuilder gen-ts  -> src/ast/generated/
   npm run gen:census            # astbuilder gen-census -> the test walkers
   npm run gen:wasm              # emcc               -> src/wasm/pssparser.{js,wasm}
   npm run generate              # all three of the above

   npm run typecheck
   npm test
   npm run build                 # tsc -> dist/, plus the .wasm

The Emscripten toolchain is a dedicated ``wasm-build`` ivpm dep-set rather than
part of ``default-dev``: 298 MB is not a cost a developer building only the
Python extension should pay.

Ask for ``ts-build``, which is ``default-dev``, ``wasm-build`` and the npm dependencies composed with
ivpm's ``uses:``. ``wasm-build`` alone is not enough — ``wasm/CMakeLists.txt``
runs ``astbuilder`` out of ``packages/python`` and compiles the ANTLR runtime
from ``packages/antlr4-cpp-runtime``, both of which are ``default-dev``. And
ivpm records the requested dep-sets in ``packages/ivpm.json`` and refuses a
later run that asks for a different set, so fetching ``wasm-build`` first leaves
the tree in a state where the ordinary ``ivpm update`` fails until
``packages/ivpm.json`` is deleted.

``scripts/wasm-env.sh`` puts the toolchain on ``PATH`` and points ``EM_CONFIG``
and ``EM_CACHE`` at ``.emsdk/`` in the project root. That last part is not
cosmetic — ``emcc`` compiles sysroot libraries on first use, and a
``$HOME``-relative cache is how a build ends up warm on a workstation and cold
in every CI runner. Project-local rather than beside the toolchain because the
``wasm-build`` dep sets ``cache: true``, which makes ``packages/emsdk`` a
symlink into ivpm's shared cache; writing through it would mutate storage
shared with every other project on the machine.

.. _ts-consuming:

Consuming pssparser from another project
-----------------------------------------

Two ways, and they are the same package.

**As a released package**, for a consumer that only wants to use the parser.
``npm install @psstools/pssparser`` carries the prebuilt ``.wasm`` inside
``dist/``: no Emscripten toolchain, no build step, no IVPM.

**As an IVPM source dependency**, for a consumer co-developing pssparser. The
WebAssembly is rebuilt from source automatically on every ``ivpm update``:

.. code-block:: yaml

    - name: pssparser
      url: https://github.com/psstools/pssparser.git
      dep-set: ts-build
      deps-mode: nested
      type:
      - raw
      - node:
          subdir: ts

Every line earns its place, and each was established by running it rather than
by reading the manual:

``dep-set: ts-build``
   The consumer resolves pssparser's *build* dependencies, not just its
   sources.

``deps-mode: nested``
   Those dependencies land in ``<pssparser>/packages/``, which is where
   ``wasm/CMakeLists.txt`` looks for the ANTLR runtime and the toolchain.
   Flattened into the consumer's own deps-dir — IVPM's default — they are
   invisible to it. The Python virtual environment is the exception: it stays
   root-scoped whatever the mode, because one venv cannot hold two versions of
   a distribution, so both ``wasm/CMakeLists.txt`` and
   ``ts/scripts/astbuilder.mjs`` search *upward* for it.

``type: [raw, node]``
   ``raw`` stops IVPM auto-detecting the ``pyproject.toml`` and building the
   native Python extension — a different toolchain, and not what a TypeScript
   consumer asked for. IVPM deliberately does not let one language's
   declaration suppress another's probe, so ``raw`` is the way to say it.

``subdir: ts``
   This package is one directory inside a larger repository. Without it npm is
   pointed at the repository root, finds no manifest, and *succeeds* having
   installed nothing.

The rebuild itself is npm's ``prepare`` hook (``ts/scripts/prepare.mjs``), which
npm re-runs on every install of a ``file:`` dependency — there is no build
declaration in ``ivpm.yaml`` because npm already had the hook. ``prepare``
provisions its own devDependencies first: npm installs a linked package's
``dependencies`` but not its ``devDependencies``, so ``tsc`` would otherwise be
missing at the last step.

A changed C++ or TypeScript source upstream reaches the consumer with the next
``ivpm update``; nothing else has to be run.

.. note::

   Consuming from source needs the 298 MB Emscripten toolchain in every
   checkout and CI job that does it. That is the cost of the automatic rebuild;
   the released package is the answer for anyone who does not want to pay it.

To build without the npm wrapper:

.. code-block:: bash

   source scripts/wasm-env.sh
   emcmake cmake -S wasm -B build-wasm -DCMAKE_BUILD_TYPE=Release
   cmake --build build-wasm -j

The WebAssembly build is a separate CMake configuration (``wasm/CMakeLists.txt``),
not a variant of the native one: the native build's ``ExternalProject`` chain,
install rules, RPATH handling and MSVC workarounds do not apply, and one link
step produces the whole deliverable.

Build characteristics
^^^^^^^^^^^^^^^^^^^^^

Measured with the released 3.9.0 package on the curated files of pss-corpus
(104 files, 190 KB), Linux x86-64, Node 22, AMD Ryzen 9 9950X:

.. list-table::
   :header-rows: 1
   :widths: 40 25 35

   * - Metric
     - Value
     - Notes
   * - ``pssparser.wasm``
     - 6.3 MiB raw
     - 1.3 MiB gzip, 0.9 MiB brotli
   * - Cold start
     - ~33 ms
     - import plus instantiation, fresh process
   * - Parse throughput
     - ~1.8 MB/s warm
     - the native Python package does about 5 MB/s on the same files
   * - Standard-library load
     - ~11 ms
     - once per ``Parser``
   * - ``link()``, empty source
     - ~5 ms
     - includes building the JavaScript objects

The core is built single-threaded. ANTLR's synchronisation primitives are
``std::mutex`` wrappers and Emscripten's libc++ provides single-threaded
implementations, so no threading build is needed — which avoids a
``SharedArrayBuffer`` requirement and the cross-origin isolation headers that
come with it, for a parser that is single-threaded anyway.


Verification
------------

The suite includes a **parity test against the native parser**. For every file
in the curated corpus and a set of targeted cases, the markers the WebAssembly
core reports must equal the markers the native Python bindings report — field
for field, including ``code``, ``extent`` and ``related``.

The expectations are generated, not written:

.. code-block:: bash

   PYTHONPATH=python packages/python/bin/python \
       ts/scripts/gen-parity-fixture.py -o ts/test/fixtures/parity.json

The output is committed, so the TypeScript suite needs no Python, no native
build and no corpus checkout — the three things a Node developer cloning the
package will not have. Regenerate it when the corpus or the parser's
diagnostics change; the diff is then a reviewable record of what changed.

A hand-written expectation would only show that the WebAssembly core agrees
with whatever the author believed while reading the same source twice.

The same applies to the **AST**. For every corpus file, the tree materialised in
TypeScript is compared node for node against the tree the native bindings build
— class, declared name, depth and location — over the pre-order walk
``ASTUtils.walkScope`` performs:

.. code-block:: bash

   PYTHONPATH=python packages/python/bin/python \
       ts/scripts/gen-ast-parity-fixture.py -o ts/test/fixtures/ast-parity.json

This is the test that matters for the wire format, and the reason is worth
stating. Both halves of the format come from one generator, so a round-trip test
shows only that they agree with each other — two same-width fields emitted in
the wrong order are written and read consistently and round-trip perfectly. Only
a comparison against an independently-built AST can see that, and this is it.
It covers the declaration spine rather than every node; the **census** below is
what covers the rest.

The **linked tree** has its own fixture, because it is a different tree — the
per-unit one walks each ``GlobalScope`` as parsed, and nothing about that
constrains the merged symbol tree:

.. code-block:: bash

   PYTHONPATH=python packages/python/bin/python \
       ts/scripts/gen-link-parity-fixture.py -o ts/test/fixtures/link-parity.json

It records the units the root ended up owning, the ``fileMap``, the declaration
spine of the symbol tree and of each user unit, and — the part that motivated
it — how many non-owning references resolved. The schema has exactly two
non-owning list fields, ``SymbolImportSpec.imports`` and
``SymbolFunctionScope.prototypes``, and those are where the cross-unit loss
described in `The AST boundary`_ would show. Comparing the counts against the
native parser is how the claim that ``link()`` dissolves that loss is checked.

Past the spine: the census
^^^^^^^^^^^^^^^^^^^^^^^^^^

All three fixtures above walk the declaration spine — ``Scope`` and
``SymbolChildrenScope`` children, and on each node its class, name and location.
That is the containment structure and three fields per node. It never enters an
expression, a constraint body or an exec block, so a defect confined to
``ExprBin.op`` passes every one of them.

The **census** closes that. It is a pre-order walk of the ownership graph that
records every field of every node, over the parsed units and the linked roots:

.. code-block:: bash

   packages/python/bin/astbuilder gen-census -astdir ast \
       -py ts/scripts/generated -ts ts/test/generated
   PYTHONPATH=python packages/python/bin/python \
       ts/scripts/gen-census-parity-fixture.py -o ts/test/fixtures/census-parity.json

Both walkers are **generated from the schema in one run** — a Python one that
reads the native AST through the Cython accessors, and a TypeScript one that
reads the materialised tree — for the same reason the serialiser and
deserialiser are generated together: two walks meant to produce the same
sequence, written separately, drift. Only the fixture is committed; the walkers
are regenerated by ``npm run generate`` alongside the classes they walk.

The corpus cases carry a node count, a count by class and a SHA-256 of the
record stream rather than the records themselves; the count and the histogram
are compared before the digest, so a mismatch usually names the class that
gained or lost nodes instead of only saying that two streams differ. The inline
cases — expressions, literals, exec bodies, activities, covergroups — carry full
records for their user units, and are what makes a corpus failure reproducible.

Two things are outside it, both deliberate. Map fields are not read at all —
the Python bindings expose a map only as ``<field>Has(k)`` and ``<field>At(k)``,
with no way to enumerate keys — so both walkers skip maps in the body *and* in
the ownership walk, which keeps the two sides aligned at the cost of leaving the
``SymbolRefPath`` nodes owned by ``SymbolImportSpec.symtab`` uncovered. And integer
values above 2\ :sup:`53` are compared as IEEE-754 doubles, because that is what
the TypeScript reader narrows them to regardless.

The lint engine has two such fixtures (``gen-lint-parity-fixture.py`` and
``gen-lintcore-parity-fixture.py``), compared against the command line's results.

A diagnostic build with AddressSanitizer is available for memory questions the
suite cannot answer:

.. code-block:: bash

   source scripts/wasm-env.sh
   emcmake cmake -S wasm -B build-wasm-asan -DENABLE_ASAN=ON
   cmake --build build-wasm-asan -j
   node wasm/asan-probe.mjs build-wasm-asan

It writes to its own build directory, never to ``ts/src/wasm``: the ASan
artifact is ~25× larger and uses a different allocator, and shipping it by
accident would be hard to notice.

The probe covers three lifetimes the suite cannot see: a unit whose parse
failed being freed, ``link()`` moving ownership of every unit into the root
(and a second ``link()`` freeing the first root), and a session destroyed while
holding a root *and* units the linker never took. Each probe documents the
one-line mutation that makes it fire, and a clean run means nothing until one
of those has been tried — a probe that reports nothing because it never reached
the interesting code looks exactly like a probe that reports nothing because
the code is correct.


See also
--------

* :doc:`quickstart` — the Python API this one mirrors
* :doc:`markers` — the marker catalogue and codes
* :doc:`ast_structure` and :doc:`ast_usage_guide` — the AST these classes model
* :doc:`doc_comments` — what ``collectDocstrings`` collects
