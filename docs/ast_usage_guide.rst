##################
AST Usage Guide
##################

This guide explains how to work with the PSS Abstract Syntax Tree (AST) generated
by the pssparser.

.. contents:: Table of Contents
   :local:
   :depth: 2

***************
Getting Started
***************

Basic Parsing
=============

To parse PSS code and generate an AST:

.. code-block:: python

    from pssparser import Parser, ParseException

    pss_parser = Parser()

    # parse()/parses() return a bool -- they do NOT return the AST.
    # parse()  takes a list of file paths.
    # parses() takes a list of (filename, source-text) pairs.
    pss_parser.parses([("inline.pss", """
        component my_comp {
            action my_action {
                rand bit[8] value;

                constraint {
                    value >= 10;
                    value <= 100;
                }
            }
        }
    """)])

    # The AST comes from link(), which returns the linked RootSymbolScope.
    root = pss_parser.link()

    # Each parsed file is a GlobalScope unit under the root. Units with a
    # fileid of 0 or -1 are the standard library and the built-ins.
    for i in range(root.numUnits()):
        unit = root.getUnit(i)
        if unit.getFileid() in pss_parser.file_map:
            print(f"{pss_parser.file_map[unit.getFileid()]}: "
                  f"{unit.numChildren()} top-level declarations")

.. note::

   Both phases raise ``ParseException`` when they produce error markers, so
   wrap them in ``try``/``except`` if you want to inspect a model that does
   not parse cleanly.  The exception carries the markers on its ``.markers``
   attribute.

Working with a model that failed to link
----------------------------------------

A caught ``ParseException`` from ``link()`` still leaves a usable model. The
Parser records its result before reporting the failure, so ``user_units()``,
``file_map`` and ``root`` are all populated:

.. code-block:: python

   broken = Parser()
   broken.parses([("bad.pss", "component pss_top { action a { missing_t f; } }")])
   try:
       broken.link()
   except ParseException as e:
       # Degraded, but not empty.
       for unit in broken.user_units():
           path = broken.file_map[unit.getFileid()]
           print(f"{path}: {unit.numChildren()} top-level declarations")

What this gives you is the **per-file view**: every declaration in every file,
with its location and its doc comment. That is enough to document or index a
model with one bad type reference in it.

What it does not give you is a trustworthy **cross-file view**. A link error
means exactly that some cross-file question could not be answered: a type
reference may be unresolved, and ``extend`` bodies may not have been merged
into their targets. Treat inherited members, resolved type targets and
extension contributions as unavailable on this path.

.. warning::

   ``Parser.link()`` transfers ownership of each ``GlobalScope`` to the
   returned root, and drops its own references.  Do not hold a ``GlobalScope``
   obtained before ``link()`` and use it afterwards -- the wrapper becomes a
   second owner of the same memory and will crash the interpreter.  Reach the
   units through ``root.getUnit(i)``, as above, or through
   ``Parser.user_units()``, which does this for you and filters out the
   library units.

Understanding the AST Structure
================================

The PSS AST follows a hierarchical structure:

* **GlobalScope** - Root of each parsed file
* **PackageScope** - Package declarations
* **TypeScope** - Types (Action, Component, Struct)
* **Scope** - Any node that can contain children
* **ScopeChild** - Base class for most AST nodes

Example hierarchy::

    GlobalScope (file root)
    └── PackageScope (package my_pkg)
        ├── Component (component my_comp)
        │   ├── Action (action my_action)
        │   │   ├── Field (rand int value)
        │   │   ├── ConstraintBlock (constraint)
        │   │   │   └── ConstraintStmtExpr (value >= 10)
        │   │   └── ActivityDecl (activity)
        │   │       └── ActivityActionHandleTraversal (...)
        │   └── Field (other fields)
        └── Struct (struct my_struct)

********************
Traversing the AST
********************

The examples below use ``ast_root`` for the tree to look at: the ``GlobalScope``
of one file, taken after ``link()``:

.. code-block:: python

    ast_root = pss_parser.user_units()[0]

``action`` is one action in it, as `Finding Specific Nodes`_ returns.

Simple Visitor Pattern
======================

Walk the entire AST tree:

.. code-block:: python

    def visit_node(node, depth=0):
        indent = "  " * depth
        print(f"{indent}{type(node).__name__}")
        
        # Visit children if this is a Scope
        if hasattr(node, 'getChildren'):
            for child in node.getChildren():
                visit_node(child, depth + 1)
    
    # Start from root
    visit_node(ast_root)

``getChildren()`` covers declarations. Some nodes hold their contents
elsewhere: a constraint block in ``getConstraints()``, an ``if`` in its two
branches, a loop in ``getBody()``. To reach everything, use the visitor in
`Custom Visitors`_.

Finding Specific Nodes
======================

Find all actions in the AST:

.. code-block:: python

    import pssparser.ast as ast
    
    def find_actions(node, actions=None):
        if actions is None:
            actions = []
        
        # Check if this node is an Action
        if isinstance(node, ast.Action):
            actions.append(node)
        
        # Recursively search children
        if hasattr(node, 'getChildren'):
            for child in node.getChildren():
                find_actions(child, actions)
        
        return actions
    
    # Find all actions
    all_actions = find_actions(ast_root)
    print(f"Found {len(all_actions)} actions")
    
    for action in all_actions:
        print(f"  Action: {action.getName().getId()}")

Collecting Specific Information
================================

Extract all random fields from actions:

.. code-block:: python

    import pssparser.ast as ast
    
    def collect_rand_fields(action):
        rand_fields = []
        for child in action.getChildren():
            if isinstance(child, ast.Field):
                # Check if field has Rand attribute
                if child.getAttr() & ast.FieldAttr.Rand:
                    rand_fields.append(child)
        return rand_fields
    
    # For each action, show random fields
    for action in all_actions:
        rand_fields = collect_rand_fields(action)
        print(f"Action {action.getName().getId()} has {len(rand_fields)} random fields:")
        for field in rand_fields:
            print(f"  - {field.getName().getId()}")

************************
Working with Expressions
************************

Expression Types
================

PSS expressions follow a class hierarchy:

* **Expr** - Base class for all expressions
* **ExprBin** - Binary operations (a + b, x > y)
* **ExprUnary** - Unary operations (!flag, -value)
* **ExprId** - Simple identifiers
* **ExprRefPathContext** - A reference such as ``value`` or ``a.b`` (a list
  of path elements)
* **ExprNumber** - Numeric literals: **ExprUnsignedNumber** and
  **ExprSignedNumber**
* **ExprBool**, **ExprString**, **ExprNull** - Other literals

Every class and its fields are in the :doc:`ast/expr` reference.

Evaluating Simple Expressions
==============================

.. code-block:: python

    import pssparser.ast as ast
    
    def describe_expr(expr):
        if isinstance(expr, (ast.ExprUnsignedNumber, ast.ExprSignedNumber)):
            return f"Number({expr.getValue()})"
        elif isinstance(expr, ast.ExprBool):
            return f"Bool({expr.getValue()})"
        elif isinstance(expr, ast.ExprId):
            return f"Identifier({expr.getId()})"
        elif isinstance(expr, ast.ExprRefPathContext):
            names = [e.getId().getId() for e in expr.getHier_id().getElems()]
            return f"Ref({'.'.join(names)})"
        elif isinstance(expr, ast.ExprBin):
            lhs = describe_expr(expr.getLhs())
            rhs = describe_expr(expr.getRhs())
            op = ast.ExprBinOp(expr.getOp()).name  # an int; wrap to name it
            return f"({lhs} {op} {rhs})"
        else:
            return f"{type(expr).__name__}"
    
    # Example: Describe constraint expressions
    for child in action.getChildren():
        if isinstance(child, ast.ConstraintBlock):
            for stmt in child.getConstraints():
                if isinstance(stmt, ast.ConstraintStmtExpr):
                    print(describe_expr(stmt.getExpr()))

Building Expressions Programmatically
======================================

``pssparser.ast.Factory.inst()`` has a ``mk<Class>()`` method for every
class (``mkExprBin(lhs, op, rhs)``, ``mkExprId(id, is_escaped)``, ...), but
building a tree with them from Python is **not safe**: a node passed into a
factory method stays owned by its Python object as well as by its new parent,
so it is freed twice, and passing ``None`` for an optional node argument
crashes. Both end the interpreter with a segmentation fault. Build trees in C++ (``IFactory``), or
generate PSS text and parse it.

*************************
Working with Activities
*************************

Activity Structure
==================

Activities define the control flow of actions:

* **ActivityActionHandleTraversal** - Runs a declared handle (``a1;``)
* **ActivityActionTypeTraversal** - Runs an action by type (``do my_action;``)
* **ActivitySequence** - Sequential execution (default)
* **ActivityParallel** - Parallel execution with join
* **ActivitySchedule** - Flexible ordering
* **ActivitySelect** - Random branch selection
* **ActivityRepeatCount**, **ActivityRepeatWhile** - Loops
* **ActivityIfElse** - Conditionals

Analyzing Activity Flow
=======================

.. code-block:: python

    def analyze_activity(activity, depth=0):
        indent = "  " * depth
        
        if isinstance(activity, ast.ActivitySequence):
            print(f"{indent}Sequential execution:")
            for child in activity.getChildren():
                analyze_activity(child, depth + 1)
        
        elif isinstance(activity, ast.ActivityParallel):
            join = activity.getJoin_spec()  # None: wait for every branch
            print(f"{indent}Parallel ({type(join).__name__ if join else 'join all'}):")
            for child in activity.getChildren():
                analyze_activity(child, depth + 1)
        
        elif isinstance(activity, ast.ActivityActionHandleTraversal):
            # Action invocation
            target = activity.getTarget()  # ExprRefPathContext
            print(f"{indent}Invoke action: {describe_expr(target)}")
        
        elif isinstance(activity, ast.ActivityActionTypeTraversal):
            elems = activity.getTarget().getType_id().getElems()
            name = "::".join(e.getId().getId() for e in elems)
            print(f"{indent}Invoke action type: {name}")
        
        elif isinstance(activity, ast.ActivityRepeatCount):
            count = describe_expr(activity.getCount())
            print(f"{indent}Repeat {count} times:")
            analyze_activity(activity.getBody(), depth + 1)
    
    # Analyze the activity block of an action: an ActivityDecl is a scope
    # whose children are the activity's statements
    for child in action.getChildren():
        if isinstance(child, ast.ActivityDecl):
            print(f"Activity for {action.getName().getId()}:")
            for stmt in child.getChildren():
                analyze_activity(stmt, 1)

*************************
Working with Constraints
*************************

Constraint Types
================

Constraints randomize fields within specified limits:

* **ConstraintStmtExpr** - Expression constraints (most common)
* **ConstraintStmtForeach** - Array element constraints
* **ConstraintStmtIf** - Conditional constraints
* **ConstraintStmtImplication** - Implication constraints (->)
* **ConstraintStmtUnique** - Uniqueness constraints
* **ConstraintStmtSoft** - Soft constraints
* **ConstraintStmtDist** - Distributions

Analyzing Constraints
=====================

.. code-block:: python

    def analyze_constraints(action):
        print(f"Constraints in {action.getName().getId()}:")
        
        for child in action.getChildren():
            if isinstance(child, ast.ConstraintBlock):
                name = child.getName()
                print(f"  Block: {name.getId() if name is not None else 'anonymous'}")
                
                # A constraint block holds its statements in `constraints`,
                # not `children`
                for stmt in child.getConstraints():
                    if isinstance(stmt, ast.ConstraintStmtExpr):
                        print(f"    Expression: {describe_expr(stmt.getExpr())}")
                    
                    elif isinstance(stmt, ast.ConstraintStmtForeach):
                        print(f"    Foreach constraint over array")
                        for inner in stmt.getConstraints():
                            if isinstance(inner, ast.ConstraintStmtExpr):
                                print(f"      {describe_expr(inner.getExpr())}")
                    
                    elif isinstance(stmt, ast.ConstraintStmtIf):
                        cond = describe_expr(stmt.getCond())
                        print(f"    If ({cond}):")
                        # Analyze true/false branches...

***************************
PSS to AST Mapping Examples
***************************

This section shows how PSS constructs map to AST classes.

Action Declaration
==================

PSS Code:

.. code-block:: pss

    action my_action {
        rand bit[8] value;
        other_action other;
        
        constraint {
            value >= 10;
        }
        
        activity {
            other;
        }
    }

AST Structure:

.. code-block:: text

    Action (name="my_action")
    ├── FieldCompRef (name="comp", added by the parser)
    ├── Field (name="value", type=DataTypeInt, attr=Rand)
    ├── Field (name="other", type=DataTypeUserDefined)
    ├── ConstraintBlock
    │   └── constraints:
    │       └── ConstraintStmtExpr
    │           └── ExprBin (op=BinOp_Ge)
    │               ├── ExprRefPathContext ("value")
    │               └── ExprUnsignedNumber (10)
    └── ActivityDecl
        └── ActivityActionHandleTraversal
            └── target: ExprRefPathContext ("other")

Parallel Activity
=================

PSS Code:

.. code-block:: pss

    parallel {
        action1;
        action2;
    }

AST Structure:

.. code-block:: text

    ActivityParallel
    ├── join_spec: None (no join_* written)
    ├── ActivityActionHandleTraversal ("action1")
    └── ActivityActionHandleTraversal ("action2")

Constraint with Foreach
========================

PSS Code:

.. code-block:: pss

    rand int arr[10];
    
    constraint {
        foreach (arr[i]) {
            arr[i] > 0;
        }
    }

AST Structure:

.. code-block:: text

    ConstraintStmtForeach
    ├── it: None (the element variable of "foreach (e : arr)")
    ├── idx: ConstraintStmtField ("i")
    ├── expr: ExprRefPathContext ("arr")
    └── constraints:
        └── ConstraintStmtExpr
            └── ExprBin (op=BinOp_Gt)
                ├── ExprRefPathContext ("arr", with subscript i)
                └── ExprUnsignedNumber (0)

***************
Advanced Topics
***************

Symbol Resolution
=================

After parsing, the AST can be "linked" to resolve symbol references:

.. code-block:: python

    from pssparser import Parser
    
    p = Parser()
    p.parses([("m.pss", "component pss_top { action a { } }")])
    
    # Link every parsed file (resolves all references)
    symbol_root = p.link()
    
    # symbol_root is a RootSymbolScope with resolved references;
    # p.user_units() are the per-file GlobalScopes

The linked tree uses **SymbolScope** classes instead of regular scopes,
with efficient symbol lookup tables.

Modifying the AST
=================

Do not add nodes to a parsed tree from Python: a node made with the factory
and passed to ``scope.addChild(node)`` has two owners and is freed twice (see
`Building Expressions Programmatically`_). Modify the tree in C++, or edit the source and parse again.

Custom Visitors
===============

Derive from ``ast.VisitorBase`` and override ``visit<Class>()`` for the classes
you want. The base class walks everything each node owns, including constraint
bodies and both branches of an ``if``. Call ``super()`` to go on below the node:

.. code-block:: python

    class ConstraintCollector(ast.VisitorBase):
        def __init__(self):
            super().__init__()
            self.constraints = []
        
        def visitConstraintStmtExpr(self, i):
            self.constraints.append(i.getExpr())
            super().visitConstraintStmtExpr(i)
    
    # Use the visitor
    collector = ConstraintCollector()
    ast_root.accept(collector)
    print(f"Found {len(collector.constraints)} constraint expressions")

**************
Best Practices
**************

1. **Always check node types** - Use `isinstance()` before accessing type-specific attributes
2. **Handle optional fields** - Many AST nodes have optional children (e.g., `init` expression on Field)
3. **Read, do not build** - Creating or adding nodes from Python crashes; see `Modifying the AST`_
4. **Understand scoping** - ``getParent()`` leads to the enclosing node, ``getChildren()`` to the enclosed ones
5. **Report where the code is** - ``getLocation()`` gives the file ID, line and column; ``Parser.file_map`` names the file
6. **Link before analysis** - Symbol-dependent analysis should work on the linked SymbolScope tree

********************
Common Patterns
********************

Find All Declarations of a Type
================================

.. code-block:: python

    def find_all(root, node_type):
        results = []
        
        def visit(node):
            if isinstance(node, node_type):
                results.append(node)
            if hasattr(node, 'getChildren'):
                for child in node.getChildren():
                    visit(child)
        
        visit(root)
        return results
    
    # Find all actions
    actions = find_all(ast_root, ast.Action)
    
    # Find all constraints
    constraints = find_all(ast_root, ast.ConstraintBlock)

Get Qualified Name of a Node
=============================

.. code-block:: python

    def get_qualified_name(node):
        parts = []
        current = node
        
        while current is not None:
            if isinstance(current, (ast.NamedScope, ast.NamedScopeChild)):
                if current.getName() is not None:
                    parts.append(current.getName().getId())
            elif isinstance(current, ast.PackageScope):
                # `package a::b` is one scope with two names
                parts += [i.getId() for i in reversed(list(current.getIdList()))]
            current = current.getParent()
        
        return "::".join(reversed(parts))
    
    # Usage
    for action in actions:
        print(f"Action: {get_qualified_name(action)}")

**************
Error Handling
**************

The parser reports errors as markers: ``p.markers`` is a list of dicts
(``severity``, ``message``, ``file``, ``line``, ``col``, and ``code`` when
the message has an ID). A parse or link with errors raises
``ParseException``, which carries the same list:

.. code-block:: python

    from pssparser import Parser, ParseException
    
    p = Parser()
    try:
        p.parses([("bad.pss", "component pss_top { action a { rand bit[8] x } }")])
    except ParseException as e:
        print(f"Found {len(e.markers)} errors:")
        for m in e.markers:
            print(f"  Line {m['line']}: {m['message']}")

*****************************
Coverage Gaps and ``PSSP101``
*****************************

A clean parse does not, on its own, mean the AST holds everything the source
said. Some constructs are accepted by the grammar but are not built into the
AST -- or are built with part of what was written dropped. Walking the AST for
one of those constructs finds nothing, and no error explains why.

Where the parser knows of such a construct it says so, with a ``PSSP101``
warning:

.. code-block:: text

   `<construct>` is accepted but not represented in the AST
   `<construct>` is accepted but not represented in the AST: <what is dropped>

The first form means nothing is built for the construct. The second means a
node *is* built, and the text after the colon names the part that is lost.

In the current version no construct is reported this way: every partial
construct the parser knew of has since been implemented. The marker stays for
new ones. It is not a problem with the input, which is legal PSS; treat it as a
warning about your own analysis, and suppress it like any other marker if the
construct does not matter to you.

***********
Next Steps
***********

- Look up a class, its fields and its accessors in the :doc:`ast/index`
- Read the :doc:`reference_api_docs` for the Python classes by category
- Explore the :doc:`ast_structure` for physical vs logical AST organization
- See :doc:`pss30_api` for PSS 3.0 specific features
