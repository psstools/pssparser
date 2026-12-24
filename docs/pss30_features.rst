##################
PSS 3.0 Features
##################

This document describes the PSS 3.0 features supported by pssparser,
including behavioral coverage with monitors, string enhancements, reference
collections, and platform qualifiers.

Overview
========

PSS 3.0 (August 2024) added these to PSS 2.1:

* **Monitors** - behavioral coverage of how actions execute
* **String methods** and the sub-string operator
* **Collections of references**
* **Yield statements** - cooperative multitasking in target code
* **Platform qualifiers** - ``target`` and ``solve`` on functions

This page also covers procedural randomization and atomic activity blocks,
which are part of PSS 3.0 but were not new in it.

Monitors and Behavioral Coverage
=================================

Monitors define behavioral coverage constructs that observe and cover the
execution of actions in the test stimulus model.

Basic Monitor Declaration
--------------------------

A monitor is declared using the ``monitor`` keyword:

.. code-block:: pss

    monitor BasicMonitor {
        // Monitor body
    }

Monitors can be used in cover statements to specify behavioral coverage goals:

.. code-block:: pss

    component pss_top {
        monitor BasicMonitor { }

        cover BasicMonitor;
    }

Abstract Monitors
-----------------

Monitors can be declared as abstract, preventing direct instantiation:

.. code-block:: pss

    abstract monitor AbstractMonitor {
        // Abstract monitor body
    }
    
    monitor ConcreteMonitor : AbstractMonitor {
        // Concrete implementation
    }

Monitor Activities
------------------

Monitor activities describe temporal patterns of action execution using
temporal operators. In the examples, ``A``, ``B`` and similar names are actions
declared elsewhere: ``do A;`` names an action type, and ``a;`` a handle.

**Sequence Blocks**

Sequential execution of activities:

.. code-block:: pss

    monitor SequenceMonitor {
        activity {
            sequence {
                // Activity statements
            }
        }
    }

**Concat (Temporal Concatenation)**

Activities that must execute in immediate succession:

.. code-block:: pss

    monitor ConcatMonitor {
        activity {
            concat {
                // First activity
                do A;
                // Second activity  
                do B;
            }
        }
    }

**Eventually**

An activity that must eventually occur:

.. code-block:: pss

    monitor EventuallyMonitor {
        activity {
            eventually sequence {
                // Activity that must occur
            }
        }
    }

**Overlap**

Activities that overlap in time:

.. code-block:: pss

    monitor OverlapMonitor {
        activity {
            overlap {
                do A;
                do B;
            }
        }
    }

**Schedule**

Unordered concurrent activities:

.. code-block:: pss

    monitor ScheduleMonitor {
        activity {
            schedule {
                do A;
                do B;
            }
        }
    }

**Select**

Exactly one of the alternatives must be observed. At least two are required:

.. code-block:: pss

    monitor SelectMonitor {
        activity {
            select {
                do FastPath;
                do SlowPath;
            }
        }
    }

All five braced forms may carry a label (``setup: sequence { ... }``), and all
five nest. In the AST they are five distinct classes deriving from
``MonitorActivityLabeledScope``, holding their statements in ``getChildren()``.
Monitor ``select`` has no guarded branches -- that form exists for action
``select`` only.

**Traversals**

An action or monitor handle is traversed by naming it, and a type by ``do``:

.. code-block:: pss

    monitor TraversalMonitor {
        my_action a;
        my_monitor m;

        activity {
            a;
            m;
            do my_action;
        }
    }

The syntax for traversing an action and for traversing a monitor is the same,
so both build the same AST node (``ActivityActionHandleTraversal`` or
``ActivityActionTypeTraversal``). Which kind of thing is being traversed
follows from resolving the type.

Cover Statements
----------------

A cover statement names the monitor to instantiate for behavioral coverage.
There are two forms, each optionally labeled:

.. code-block:: pss

    component pss_top {
        cover MyMonitor;

        // Labeled
        my_coverage: cover MyMonitor;

        // Inline: a monitor body written in place, with no named type
        cover {
            my_action a;
            activity { a; }
        }
    }

A label is a bare identifier followed by ``:``, not a string literal.

The reference form builds a ``CoverStmtReference`` naming a monitor *type*;
the inline form builds a ``CoverStmtInline``, whose members are reached through
``getChildren()``. An inline body is its own scope, so two ``cover { ... }``
statements in one component may each declare a handle of the same name.

A cover statement is a component body item. It is not an activity statement --
there is no ``cover`` inside ``activity { ... }``.

Monitor Constraints
-------------------

A monitor may constrain the behavior it covers. A constraint in the monitor
body may be named or anonymous, and builds an ordinary ``ConstraintBlock``:

.. code-block:: pss

    monitor ConstrainedMonitor {
        my_action a;

        constraint c1 { a.len > 0; }
        constraint { a.len < 64; }

        activity {
            // A constraint among the activity statements is positional, and
            // builds a MonitorConstraint rather than a ConstraintBlock.
            constraint { a.addr % 4 == 0; }
            a;
        }
    }

Monitor Body Members
--------------------

A monitor body admits action and monitor handle declarations, ``static const``
fields, constraints, covergroups, ``compile if``, annotations, access-modifier
labels, and one ``activity`` block. It does not admit ``rand`` data fields,
flow-object references, or ``exec`` blocks -- a monitor observes behavior and
generates none.

Handle declarations for actions and for monitors are spelled identically
(``T h;``), so both build an ``ActionHandleField``; the declared kind follows
from resolving ``T``.

String Enhancements
===================

PSS 3.0 adds string methods and a sub-string operator. A call to any other
method, or one with the wrong number of arguments, is an error.

String Methods
--------------

The following built-in methods are available on string types:

**size()**

Returns the length of the string as an integer:

.. code-block:: pss

    string s = "hello";
    int len = s.size();  // Returns 5

**find(sub_str [, first_pos])**

Returns the index of the first occurrence of substring, or -1 if not found:

.. code-block:: pss

    string s = "hello world";
    int idx = s.find("world");      // Returns 6
    int idx2 = s.find("world", 7);  // Returns -1 (not found after index 7)

**find_last(sub_str [, first_pos])**

Returns the index of the last occurrence, searching backwards from
``first_pos`` (by default, the end of the string):

.. code-block:: pss

    string s = "hello hello";
    int idx = s.find_last("hello");  // Returns 6

**find_all(sub_str)**

Returns a list of all indices where ``sub_str`` occurs:

.. code-block:: pss

    string s = "hello hello";
    list<int> indices = s.find_all("ll");  // Returns {2, 8}

**lower()**

Returns a lowercase version of the string:

.. code-block:: pss

    string s = "HELLO";
    string lower_s = s.lower();  // Returns "hello"

**upper()**

Returns an uppercase version of the string:

.. code-block:: pss

    string s = "hello";
    string upper_s = s.upper();  // Returns "HELLO"

**split(delimiter)**

Splits the string on the delimiter and returns a list of substrings:

.. code-block:: pss

    string s = "a,b,c";
    list<string> parts = s.split(",");  // Returns {"a", "b", "c"}

**chars()**

Returns the character codes, as a list of ``bit[8]``:

.. code-block:: pss

    string s = "abc";
    list<bit[8]> codes = s.chars();  // Returns {97, 98, 99}

Substring Operator
------------------

The substring operator ``[start..end]`` extracts a substring:

**Range Syntax**

.. code-block:: pss

    string s = "hello world";
    string sub1 = s[0..4];    // Returns "hello"
    string sub2 = s[6..10];   // Returns "world"

**Open-Ended Range**

.. code-block:: pss

    string s = "hello world";
    string sub1 = s[6..];   // Returns "world" (from index 6 to end)
    string sub2 = s[..4];   // Returns "hello" (from start to index 4)

**Single Character**

.. code-block:: pss

    string s = "hello";
    string ch = s[0];  // Returns "h"

A sub-string cannot be assigned to: ``s[0..1] = "ab";`` is an error
(``PSS122``).

Reference Collections
=====================

PSS 3.0 allows reference types to be used in collections (arrays, lists, maps, sets).

Reference Array
---------------

.. code-block:: pss

    component pss_top {
        action A { }
        
        array<ref A, 10> action_refs;
    }

Reference List
--------------

.. code-block:: pss

    component pss_top {
        action A { }
        
        list<ref A> action_list;
    }

Reference Map
-------------

.. code-block:: pss

    component pss_top {
        action A { }
        
        map<string, ref A> action_map;
    }

Reference Set
-------------

.. code-block:: pss

    component pss_top {
        action A { }
        
        set<ref A> action_set;
    }

Null References
---------------

Reference types can be null:

.. code-block:: pss

    component pss_top {
        action A { }
        
        ref A nullable_ref = null;
    }

Procedural Randomization
========================

The ``randomize`` statement picks new random values in procedural code.

Basic Randomization
-------------------

.. code-block:: pss

    component pss_top {
        action my_action {
            exec body {
                int x;
                randomize x;
            }
        }
    }

Randomization with Constraints
-------------------------------

Several variables can be randomized together, with constraints that relate
them:

.. code-block:: pss

    component pss_top {
        action my_action {
            exec body {
                int x;
                int y;
                randomize x, y with {
                    x > 0;
                    y > x;
                };
            }
        }
    }

There are no parentheses around the variables.

Activity Atomic Blocks
======================

Atomic blocks specify that a group of activities must execute atomically
without interleaving.

.. code-block:: pss

    action my_action {
        activity {
            atomic {
                // Activities that must execute atomically
                do A;
                do B;
            }
        }
    }

Yield Statements
================

The ``yield`` statement suspends execution in target exec blocks, allowing
the scheduler to run other activities.

.. code-block:: pss

    component pss_top {
        action my_action {
            exec body {
                // Do some work
                yield;  // Let other activities run
                // Continue work
            }
        }
    }

``yield`` in solve code, such as ``exec post_solve`` or a ``solve`` function, is
an error (``PSS143``).

Platform Qualifiers
===================

Functions can be qualified with ``target`` and/or ``solve`` to specify
execution context.

Target Qualifier
----------------

Marks a function as only callable from target execution context:

.. code-block:: pss

    import target function int read_register(int addr);

Solve Qualifier
---------------

Marks a function as only callable during solve (constraint solving):

.. code-block:: pss

    import solve function int compute_checksum(int data);

Combined Qualifiers
-------------------

A function can be marked with both qualifiers:

.. code-block:: pss

    import target solve function int utility_func(int x);

A call that crosses the boundary, such as a ``target`` function called from
``exec post_solve``, is an error (``PSS144``). Only direct calls are judged: a
call made through an unqualified function is not reported.

What is not checked
===================

* That a ``cover`` statement names a monitor. ``cover A;`` is accepted when
  ``A`` is an action.
* That a covered or instantiated monitor is not abstract.

Migration from PSS 2.x
======================

Most PSS 2.x sources need no change. The exception is an identifier that is now
a reserved word. See :doc:`pss30_migration`.

See Also
========

* :doc:`quickstart` - Getting started with pssparser
* :doc:`ast_structure` - Understanding the AST structure
* :doc:`pss30_migration` - Detailed migration guide
