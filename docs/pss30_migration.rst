############################
PSS 3.0 Migration Guide
############################

This guide is for models written for PSS 2.x. Most need no change to be read as
PSS 3.0. For PSS 3.1, which does break some models, see :doc:`pss31_migration`.

Reserved words
==============

PSS 3.0 introduced monitors and ``yield``, and with them these reserved words:

* ``monitor``, ``cover``
* ``concat``, ``eventually``, ``overlap``
* ``yield``

``randomize`` and ``atomic`` are reserved too, and can also affect a model
written for an early PSS 2.x version. A model that uses one of these as a name
gets a syntax error at that name:

.. code-block:: text

    t.pss:1:22: error: expected identifier before 'monitor' in an action of component 'c'

Rename the identifier. To look for conflicts before you start:

.. code-block:: bash

    grep -nwE 'monitor|cover|concat|eventually|overlap|yield|randomize|atomic' *.pss

Check your files
================

.. code-block:: bash

    pssparser --syntax-only *.pss    # syntax only, file by file
    pssparser *.pss                  # also resolve names and check types

See :doc:`cli` for the options, and :doc:`markers` for what each diagnostic
means.

What you can use now
====================

None of this is required. Each is described in :doc:`pss30_features`.

Monitors instead of hand-written sequence tracking
--------------------------------------------------

A monitor describes a pattern of action executions, and ``cover`` asks for it
to be observed:

.. code-block:: pss

    component pss_top {
        action ReadReg {
            rand bit[31:0] addr;
            constraint { addr % 4 == 0; }
        }

        action WriteReg {
            rand bit[31:0] addr;
            rand bit[31:0] data;
            constraint { addr % 4 == 0; }
        }

        monitor ReadThenWrite {
            activity {
                concat {
                    do ReadReg;
                    do WriteReg;
                }
            }
        }

        cover ReadThenWrite;
    }

Inside a monitor activity, name an action type with ``do``. Writing ``ReadReg;``
is an error (``PSS018``), because it would name a handle.

String methods
--------------

.. code-block:: pss

    component pss_top {
        exec init_up {
            string filename = "image.hex";
            int dot = filename.find_last(".");
            if (dot != -1) {
                string extension = filename[dot..];    // ".hex"
            }
        }
    }

Collections of references
-------------------------

.. code-block:: pss

    component pss_top {
        action A { }

        list<ref A>        active;
        map<string, ref A> by_name;
    }

Platform qualifiers
-------------------

Say where a function may be called from, and pssparser reports a direct call
from the wrong side (``PSS144``):

.. code-block:: pss

    import target function int read_hw(int addr);
    import solve function int compute_value(int x);
    import target solve function int utility_func(int x);

Yield
-----

``yield;`` in target code lets other activities run, for example in a polling
loop:

.. code-block:: pss

    import target function bit is_done();

    component pss_top {
        action WaitDone {
            exec body {
                while (is_done() == 0) {
                    yield;
                }
            }
        }
    }

See Also
========

* :doc:`pss30_features` - The PSS 3.0 features, with examples
* :doc:`pss31_migration` - Moving on to PSS 3.1
* :doc:`quickstart` - Getting started with pssparser
