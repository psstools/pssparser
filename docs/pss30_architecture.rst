##############################
Parser Architecture
##############################

This page is for people who work on pssparser itself. It says which part of the
source does what, using monitors (PSS 3.0) as the example. To use the parser,
start with :doc:`quickstart`.

From source text to linked tree
===============================

.. code-block:: text

    PSS source
        |   src/PSSLexer.g4, src/PSSParser.g4     (ANTLR 4 grammar)
        v
    parse tree
        |   src/AstBuilderInt.cpp                 (one visit method per rule)
        v
    GlobalScope, one per file                     (as written)
        |   src/AstLinker.cpp and src/Task*.cpp   (linking and checks)
        v
    RootSymbolScope                               (merged and resolved)

The two trees are described in :doc:`ast_structure`.

Grammar
-------

One lexer and one parser grammar cover the whole language. Where PSS has to be
parsed out of its normal context, such as an expression inside a template
string, the same parser is entered at the rule it needs.

AST
---

The node classes are declared in ``ast/*.yaml``; monitors are in
``ast/monitor.yaml``. The C++ classes, the Python binding and the
:doc:`reference <ast/index>` are generated from those files, so the
``I...`` classes are never edited by hand.

A ``Monitor`` is a ``TypeScope``, like an action or a component, and keeps its
body in ``getChildren()``. The braced monitor activity statements are separate
classes. An action or monitor traversal uses the same node as in an action
activity, because the two are spelled alike. :doc:`pss30_api` shows how to walk
them.

Linking
-------

``AstLinker`` runs these steps in order, each in a class of its own:

1. Build the symbol tree (``TaskBuildSymbolTree``) and resolve imports.
2. Apply type extensions, so that ``extend monitor`` and other extensions add
   to the type they name.
3. Resolve super types, then report cyclic types.
4. Resolve every other reference (``TaskResolveRefs``).
5. Run the checks that need a resolved tree: packed structs, procedural code
   (including ``yield`` and platform rules), operands, and names left
   unresolved.

Diagnostics are reported through ``IMarkerListener``. Every one has an ID in
:doc:`markers`. What the 3.0 checks leave out is listed in
:doc:`pss30_features`.

Adding a language feature
=========================

1. Add the tokens and rules to ``src/PSSLexer.g4`` and ``src/PSSParser.g4``.
2. Declare the nodes in ``ast/*.yaml``.
3. Build them in ``src/AstBuilderInt.cpp``.
4. Resolve and check them in the matching ``src/Task*.cpp``.
5. Add tests under ``tests/python``: ``parsing`` for syntax and AST, ``linking``
   for resolution, ``errors`` for diagnostics. Walk the nodes in the test; a
   file that parses without an error does not show that its AST is complete.

See Also
========

* :doc:`pss30_features` - The PSS 3.0 language features
* :doc:`pss30_api` - Walking the PSS 3.0 nodes
* :doc:`ast_structure` - The physical and the logical tree
* :doc:`sanitizers` - Building with AddressSanitizer
