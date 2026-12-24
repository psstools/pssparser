pssparser
=========

``pssparser`` parses, links and checks source written in the Accellera Portable
Test and Stimulus Standard (PSS). It is for two kinds of user:

* **People who write PSS** run the ``pssparser`` command to find syntax errors,
  unresolved names and likely mistakes, by hand or as a CI check.
* **People who build PSS tools** use its Python, C++ or TypeScript API to get a
  linked syntax tree (AST) of a model.

.. code-block:: console

   $ pip install pssparser
   $ pssparser uart.pss

For example, this model misspells a field name:

.. code-block:: pss

   component uart_c {
       action write_a {
           rand bit[8] data;
           constraint data != 0;
       }
   }

   component pss_top {
       uart_c uart;

       action test_a {
           activity {
               do uart_c::write_a with { dat == 5; };
           }
       }
   }

and ``pssparser uart.pss`` reports it, and exits with status 1:

.. code-block:: text

   uart.pss:13:39: error: unknown identifier 'dat'; did you mean 'data'?
    13 |             do uart_c::write_a with { dat == 5; };
       |                                       ^~~
       |                                       data

   1 error in 1 file

Where to go next
----------------

* :doc:`quickstart`: the first few minutes, from the command line and from Python.
* :doc:`cli`: every command-line option, output format and configuration setting.
* :doc:`lint`: the lint rules, and how to choose which ones report.
* :doc:`ast_usage_guide`: walk the AST from your own program.
* :doc:`typescript_api`: use the parser in Node or a browser, through
  WebAssembly (``npm install @psstools/pssparser``).

Supported standard
------------------
pssparser accepts **PSS 3.1** (the Public Review Draft of 2026-08-28),
including monitors, string methods and reference collections from PSS 3.0.
PSS 3.0 syntax that 3.1 removed is rejected; see :doc:`pss31_migration`.

The pssparser version is pssparser's own and does not encode the LRM revision.
Major releases are for large changes, including support for a new LRM revision;
minor releases for medium changes; patch releases for small changes and fixes.
A program can read the supported revisions from ``pssparser.SUPPORTED_LRM``;
``pssparser --version`` prints them on its second line.

.. toctree::
   :maxdepth: 2
   :caption: Getting started

   quickstart
   cli
   typescript_api

.. toctree::
   :maxdepth: 2
   :caption: Checking models

   lint
   waivers
   extensions
   lint-rule-authoring
   checker_plugin_guide
   example_single_checker
   example_rule_collection

.. toctree::
   :maxdepth: 2
   :caption: Using the Python API

   ast_usage_guide
   refs
   annotations
   doc_comments
   comments
   source_tools

.. toctree::
   :maxdepth: 2
   :caption: PSS 3.1

   pss31_features
   pss31_stdlib
   pss31_migration

.. toctree::
   :maxdepth: 2
   :caption: PSS 3.0

   pss30_features
   pss30_api
   pss30_migration

.. toctree::
   :maxdepth: 2
   :caption: Reference

   markers
   lint-rules
   lint-functions
   lint-nodes
   diagnostics-json
   reference_api_docs
   ast/index

.. toctree::
   :maxdepth: 2
   :caption: Working on pssparser

   ast_structure
   ast_class_hierarchy
   pss30_architecture
   sanitizers

Related tools
-------------

* `VS Code PSS support <https://psstools.github.io/vscode-pss-support/>`__:
  editing, diagnostics and navigation for PSS.
* `pssfmt <https://psstools.github.io/pssfmt/>`__: formats PSS source.
* `pssc <https://psstools.github.io/pssc/>`__: compiles PSS models to
  runnable tests.
* `sphinx-pss <https://psstools.github.io/sphinx-pss/>`__: documents PSS models
  in Sphinx.
* `All psstools projects <https://psstools.github.io/>`__
