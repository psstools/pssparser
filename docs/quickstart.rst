##########
Quickstart
##########

Installing pssparser
========================

Install pssparser from PyPI:

.. code-block:: console

   $ pip install pssparser

Wheels are published for Linux, macOS and Windows, for Python 3.10 and newer.

Trying pssparser
====================

The ``Parser`` class parses and links PSS from a Python script:

.. code-block:: python

   from pssparser import Parser

   parser = Parser()
   parser.parses([(
    "file1.pss",
    """
    component pss_top {
      action A { }
    }
    """)
   ])

   root = parser.link()

- ``parses`` takes a list of tuples, each a file name and the text to parse.
  It raises ``ParseException`` if any of them has a syntax error. To read
  files from disk, use ``parse`` with a list of paths.
- ``link`` resolves references between the files and returns the root of the
  linked symbol tree. :doc:`ast_usage_guide` shows how to walk it.

Configuring the checks
======================

Running the CLI over a file needs no configuration at all::

   pssparser model.pss

When you want the same rules every time — in your editor, in CI, and for
everyone on the project — put them in a ``.pssparser.toml`` at the root of
the repository:

.. code-block:: toml

   # .pssparser.toml
   [warnings]
   error = true              # warnings fail the build

   [severity]
   LINT402 = "off"           # ...except this rule, which does not run

pssparser searches upward from the working directory, so the file applies
from anywhere in the tree.  To see exactly what is in effect and where each
value came from::

   pssparser --show-config

The full schema — checker selection, per-checker options, and the
precedence rules — is in :doc:`cli`.
