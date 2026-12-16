###################
Language extensions
###################

A model written for another PSS tool sometimes uses a construct the LRM does
not allow.  A language extension tells pssparser to accept one such
construct, where the model says so, and builds it as the tool that
originated it meant.  It is not a waiver: a waiver says "this finding is
intended" and never covers an error (:doc:`waivers`); an extension says
"this code is written in a dialect" and changes what is accepted.

Every use of an extension is reported, so a run shows how much of the dialect
a model uses, and an enabling form that no longer accepts anything is
reported too.  The design is in ``docs/design/extensions.md``.

The extensions
==============

``pssparser --list-language-extensions`` lists them.

``action-function-same-name``
   An action type and a function of one name in one scope (a component,
   a package, or the two halves of a component and its ``extend``).  The
   action keeps the name: ``do X``, ``action X``, ``extend action X`` and a
   label's ``: X`` name the action, and a call, ``X(...)`` or
   ``comp.X(...)``, names the function.  Without the extension this is
   PSS157, an error, at the second declaration, and the second declaration
   is dropped; with it, a note.  Demoting PSS157 (``[severity]``) enables
   the extension in every file.

``const-init-outer``
   A constant initialized from a name that is its own, where an outer
   constant of that name exists (``static const int N = N;`` in a type,
   with a global ``N``): the name is read as the outer constant.  Without
   the extension this is PSS160, an error; with it, a warning.

``constraint-namespace``
   A fixed constraint named like a field of its type
   (``rand bit[32] offset; constraint offset { ... }``): the field keeps the
   name, and the constraint applies, unnamed.  Without the extension this
   is PSS161, an error; with it, a warning.  A ``dynamic`` constraint is
   not accepted, since it is referenced by name.

``do-while``
   C's bottom-tested loop, ``do { ... } while (c);``, built as PSS's
   ``repeat { ... } while (c);``.  Without the extension this is PSS155, an
   error; with it, a note.

``duplicate-import``
   A function imported a second time, the same way (as when a package is
   reopened in two files and each imports it).  Without the extension this
   is PSS158, an error, at the repeat; with it, a warning.  Two imports
   that disagree are still PSS003, "already imported", and PSS009.

``implicit-pss-top``
   ``extend component pss_top`` where no ``component pss_top`` is declared:
   pssparser declares an empty one, at the end of the first extension's
   file, and the extensions add to it.  Without the extension this is
   PSS159, an error, at that extension; with it, a note.

``override-fewer-params``
   A component function overriding one whose trailing parameters all have
   defaults, and leaving them out: PSS 2.x-style
   ``function bit[32] read32(addr_handle_t hndl)`` overriding the 3.x
   ``read32(addr_handle_t hndl, mem_access_desc_s mem_access_desc = {})``.
   The parameters the override declares are compared with the base's as
   usual; a call through the base passes it only those.  Without the
   extension this is PSS162, an error, at the override; with it, a warning.
   Leaving out a parameter with no default is still an error.

``replicate-labels``
   Labels inside a ``replicate`` with no label array
   (``replicate (N) { p: do P; c: do C; bind p.out c.in; }``): each copy
   has its own, and a reference inside the body names the copy's, as it
   would under ``replicate (N) R[]: { ... }``.  Outside the body they are
   not visible.  Without the extension this is PSS153, an error, at each
   label; with it, a warning.

``semicolon-before-else``
   A ``;`` between an ``if`` body and its ``else`` (``} ; else``), in
   procedural code and in constraints.  The ``else`` is attached to the
   ``if``.  Without the extension this is PSS156, an error; with it, a
   warning.

``semicolon-optional``
   The last item of a ``{ }`` block may omit its ``;``: an expression
   constraint (``with { a == 1; b == 2 }``), or an assignment, call,
   ``return``, data declaration, ``break``, ``continue`` or ``yield``
   (``if (c) { x = 1 }``).  Without the extension this is PSS151, an
   error; with it, a warning.  Either way the item is built as if the
   ``;`` were written.

Enabling one in the source
==========================

.. code-block:: pss

   // the element that follows
   @pssp_ext_pkg::allow {.id = "semicolon-optional"}
   action legacy_a { ... }

   // standalone, ending in ';': to the end of the enclosing scope
   // (at file scope, the rest of the file)
   @pssp_ext_pkg::allow {.id = "semicolon-optional"};

   // a comment: its own line, or, alone on a line, the next line of code
   constraint { a == 1 }   // pssparser allow semicolon-optional

``@pssp_ext_pkg::allow`` is declared by pssparser in the built-in
``pssp_ext_pkg`` package, which needs no import; write it fully qualified.
Another tool disregards the annotation (LRM 7.13).  ``.id`` (or the comment)
names one or more extensions, comma-separated.  The forms cover exactly what
a waiver's forms cover (:doc:`waivers`); coverage is textual, so an
annotation on a declaration does not cover an ``extend`` of it written
elsewhere.

Enabling one for a project
==========================

.. code-block:: toml

   [language]
   extensions = ["semicolon-optional"]      # every file

   [[language.overrides]]                   # only these files
   files = ["vendor/legacy/**"]
   extensions = ["semicolon-optional"]

``files`` are globs relative to the configuration file's directory, matched
as ``[[lint.overrides]]`` matches them (:doc:`lint`).  On the command line,
``--allow NAME`` enables one in every file.  From Python,
``Parser.enable_extension(name, files=None, base_dir=None)``; from
TypeScript, ``Parser.enableExtension(name, files?)``; from C,
``pssp_session_enable_extension``.

An extension is enabled at a location if the project enables it for the file
or a source form covers the location.  Nothing disables one inside a region
that enabled it.

What is reported
================

* Each accepted use keeps its own code and is reported as a warning (the
  construct is an error the extension excuses) or a note (it adds something
  the LRM does not have), its message naming the extension.  ``[severity]``
  can turn it off by that code.
* Without the extension the error is unchanged, and its message names the
  extension that would accept it.
* ``PSSP207``: an enabling form names an extension pssparser does not
  implement; the message suggests the nearest one.
* ``PSSP208``: an enabling form accepted nothing.  It is reported after the
  link, when every use is known; delete the form once the code no longer
  needs it.
