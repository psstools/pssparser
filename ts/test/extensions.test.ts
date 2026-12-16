/**
 * Every language extension (docs/extensions.rst) through the WebAssembly
 * build: off, its code is an error and the model does not link; enabled with
 * `enableExtension()`, the same markers are a warning or a note (info) and it
 * links. Sources and expected markers are those of the native tests
 * (tests/python/linking/test_*_ext.py, test_action_function_same_name.py,
 * tests/python/parsing/test_compat_forms.py) -- the two builds must agree.
 * semicolon-optional (PSS151) is covered in parser.test.ts.
 */
import { afterEach, describe, expect, it } from 'vitest';
import { createParser, ParseException, type Parser } from '../src/index.js';

const live: Parser[] = [];
afterEach(() => {
  for (const p of live.splice(0)) p.dispose();
});

type M = [string | undefined, string, number];
interface Case {
  src: string;
  without: M[];
  with: M[];
}

const CASES: Record<string, Case> = {
  "replicate-labels": {
    src: "component pss_top {\n    buffer data_b { rand bit[32] v; }\n    action producer_a { output data_b out_b; }\n    action consumer_a { input  data_b in_b;  }\n    action top_a {\n        activity {\n            replicate (i : 2) {\n                p : do producer_a;\n                c : do consumer_a;\n                bind p.out_b c.in_b;\n            }\n        }\n    }\n}\n",
    without: [["PSS153", "error", 8], ["PSS153", "error", 9]],
    with: [["PSS153", "warning", 8], ["PSS153", "warning", 9]],
  },
  "do-while": {
    src: "function bit[32] count_down(bit[32] n) {\n    bit[32] k = n;\n    do {\n        k = k - 1;\n    } while (k > 0);\n    do k = k + 1; while (k < 3);\n    return k;\n}\n",
    without: [["PSS155", "error", 3], ["PSS155", "error", 6]],
    with: [["PSS155", "info", 3], ["PSS155", "info", 6]],
  },
  "semicolon-before-else": {
    src: "import std_pkg::*;\ncomponent pss_top {\n    action top_a {\n        rand bit[8] a;\n        rand bit[8] b;\n        constraint {\n            if (a > 10) {\n                b == 1;\n            };\n            // otherwise\n            else {\n                b == 2;\n            };\n        }\n        exec body {\n            if (a > 1) { print(\"x\"); };\n            else if (a > 0) { print(\"y\"); };\n            else { print(\"z\"); }\n        }\n    }\n}\n",
    without: [["PSS156", "error", 9], ["PSS156", "error", 16], ["PSS156", "error", 17]],
    with: [["PSS156", "warning", 9], ["PSS156", "warning", 16], ["PSS156", "warning", 17]],
  },
  "action-function-same-name": {
    src: "import std_pkg::*;\ncomponent pss_top {\n    action wait_idle   { exec body { print(\"action\\n\"); } }\n    function void wait_idle(int unit = 0) { print(\"function %d\\n\", unit); }\n    action call_a { exec body { wait_idle(1); comp.wait_idle(); } }\n    action top_a {\n        activity {\n            w: do wait_idle;\n            do call_a;\n        }\n    }\n}\nextend action pss_top::wait_idle {\n    rand int v;\n}\n",
    without: [["PSS157", "error", 4], ["PSS006", "error", 5], ["PSS006", "error", 5]],
    with: [["PSS157", "info", 4]],
  },
  "duplicate-import": {
    src: "package host_if_pkg {\n    import solve static function int get_seed(string name);\n}\npackage host_if_pkg {\n    import solve static function int get_seed(string name);\n}\n",
    without: [["PSS158", "error", 5]],
    with: [["PSS158", "warning", 5]],
  },
  "implicit-pss-top": {
    src: "component worker_c { }\nextend component pss_top {\n    worker_c w;\n}\n",
    without: [["PSS159", "error", 2]],
    with: [["PSS159", "info", 2]],
  },
  "const-init-outer": {
    src: "const int NUM_UNITS = 4;\nstruct cfg_s {\n    static const int NUM_UNITS = NUM_UNITS;\n}\n",
    without: [["PSS160", "error", 3]],
    with: [["PSS160", "warning", 3]],
  },
  "constraint-namespace": {
    src: "component pss_top {\n    buffer offsets_b {\n        rand bit[32] offset[2];\n        constraint offset {\n            offset[0] == 0x100;\n            offset[1] == 0x200;\n        }\n    }\n}\n",
    without: [["PSS161", "error", 4]],
    with: [["PSS161", "warning", 4]],
  },
  "override-fewer-params": {
    src: "struct desc_s { bit[8] kind; }\ncomponent base_c {\n    function bit[32] read32(bit[64] addr, desc_s d = {}) { return 1; }\n}\ncomponent core_c : base_c {\n    function bit[32] read32(bit[64] addr) { return 0; }\n}\n",
    without: [["PSS162", "error", 6]],
    with: [["PSS162", "warning", 6]],
  },
};

/** Parse and link `src`; true when both completed. */
async function run(src: string, ext?: string): Promise<[boolean, M[]]> {
  const p = await createParser();
  live.push(p);
  if (ext) p.enableExtension(ext);
  let ok = true;
  try {
    p.parseSources([{ name: 't.pss', content: src }]);
    p.link();
  } catch (e) {
    if (!(e instanceof ParseException)) throw e;
    ok = false;
  }
  return [ok, p.markers.map((m) => [m.code, m.severity, m.line] as M)];
}

describe('language extensions', () => {
  it('lists every extension tested here, with its code', async () => {
    const p = await createParser();
    live.push(p);
    const names = p.extensions().map((e) => e.name);
    for (const name of Object.keys(CASES)) expect(names).toContain(name);
    expect(names).toContain('semicolon-optional');
    const codes = p.extensions().flatMap((e) => e.codes);
    for (const c of ['PSS151', 'PSS153', 'PSS155', 'PSS156', 'PSS157', 'PSS158',
      'PSS159', 'PSS160', 'PSS161', 'PSS162']) {
      expect(codes).toContain(c);
    }
  });

  for (const [name, c] of Object.entries(CASES)) {
    it(`${name}: an error without it`, async () => {
      expect(await run(c.src)).toEqual([false, c.without]);
    });
    it(`${name}: accepted with enableExtension`, async () => {
      expect(await run(c.src, name)).toEqual([true, c.with]);
    });
  }

  it('refuses an unknown extension', async () => {
    const p = await createParser();
    live.push(p);
    expect(() => p.enableExtension('no-such-extension')).toThrow(/not a language extension/);
  });
});
