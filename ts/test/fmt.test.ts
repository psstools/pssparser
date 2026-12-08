/**
 * The lossless token stream and CST (src/Fmt.ts) -- what a TypeScript port of
 * pssfmt reads.
 */
import { beforeAll, describe, expect, it } from 'vitest';
import {
  CHANNEL_BOM,
  CHANNEL_ERROR,
  CHANNEL_ML_COMMENT,
  CHANNEL_SL_COMMENT,
  CHANNEL_WS,
  type CstNode,
  initPssParser,
  parseCst,
  ruleNames,
  tokenTypeName,
  tokenize,
} from '../src/index.js';

beforeAll(async () => {
  await initPssParser();
});

const join = (src: string) => tokenize(src).map((t) => t.text).join('');

describe('tokenize', () => {
  it('is lossless and keeps trivia', () => {
    const src = 'component c { int a; } // tail\n';
    const toks = tokenize(src);
    expect(toks.map((t) => t.text).join('')).toBe(src);
    expect(toks.some((t) => t.channel === CHANNEL_SL_COMMENT && t.text.startsWith('//'))).toBe(true);
    expect(toks.some((t) => t.channel === CHANNEL_WS)).toBe(true);
    expect(toks.map((t) => t.index)).toEqual(toks.map((_, i) => i));
    expect(tokenTypeName(toks[0].type)).not.toBe('');
  });

  it('round-trips broken input', () => {
    for (const src of ['component c { int a; ', 'component c { int a; } $ ` §', '/* open', '']) {
      expect(join(src)).toBe(src);
    }
    const toks = tokenize('component c { $ }');
    expect(toks.some((t) => t.channel === CHANNEL_ERROR)).toBe(true);
  });

  it('keeps block comments, CRLF and a BOM', () => {
    const src = '﻿component c {\r\n  /* a\r\n b */ int a;\r\n}\r\n';
    const toks = tokenize(src);
    expect(join(src)).toBe(src);
    expect(toks[0].channel).toBe(CHANNEL_BOM);
    expect(tokenTypeName(toks[0].type)).toBe('BOM');
    expect(toks.some((t) => t.channel === CHANNEL_ML_COMMENT)).toBe(true);
  });

  it('gives code-point positions and UTF-16 offsets', () => {
    // U+1F600 is one code point and two UTF-16 units.
    const src = '// \u{1F600}\ncomponent c { }\n';
    const toks = tokenize(src);
    expect(join(src)).toBe(src);
    const comp = toks.find((t) => t.text === 'component')!;
    expect(comp.line).toBe(2);
    expect(comp.col).toBe(0);
    expect(comp.start).toBe(5); // '// ' + emoji + '\n'
    expect(comp.utf16Start).toBe(6);
    expect(src.slice(comp.utf16Start, comp.utf16End)).toBe('component');
    expect(comp.stop - comp.start + 1).toBe('component'.length);
  });
});

describe('parseCst', () => {
  const leaves = (n: CstNode, out: number[] = []): number[] => {
    if (n.kind === 'rule') n.children.forEach((c) => leaves(c, out));
    else if (n.token >= 0) out.push(n.token);
    return out;
  };

  it('parses valid input to compilation_unit', () => {
    const src = 'component c { int a; } // tail\n';
    const cst = parseCst(src);
    expect(cst.numSyntaxErrors).toBe(0);
    expect(cst.root?.rule).toBe('compilation_unit');
    expect(ruleNames()[cst.root!.ruleIndex]).toBe('compilation_unit');
    expect(cst.tokens.map((t) => t.text).join('')).toBe(src);
    // Terminals refer to code tokens only, in order.
    const code = leaves(cst.root!).map((i) => cst.tokens[i]);
    expect(code.map((t) => t.text)).toEqual(['component', 'c', '{', 'int', 'a', ';', '}']);
    expect(cst.tokens[cst.root!.start].text).toBe('component');
  });

  it('counts syntax errors on broken input', () => {
    const src = 'component c { int a; ';
    const cst = parseCst(src);
    expect(cst.numSyntaxErrors).toBeGreaterThan(0);
    expect(cst.tokens.map((t) => t.text).join('')).toBe(src);
  });

  it('handles a file of tens of thousands of tokens', () => {
    const body = Array.from({ length: 5000 }, (_, i) => `  int a_${i}; // x\n`).join('');
    const big = `component c {\n${body}}\n`;
    const cst = parseCst(big);
    expect(cst.tokens.length).toBeGreaterThan(30000);
    expect(cst.numSyntaxErrors).toBe(0);
    expect(cst.tokens.map((t) => t.text).join('')).toBe(big);
  });
});
