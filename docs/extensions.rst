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

``do-while``
   C's bottom-tested loop, ``do { ... } while (c);``, built as PSS's
   ``repeat { ... } while (c);``.  Without the extension this is PSS155, an
   error; with it, a note.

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
