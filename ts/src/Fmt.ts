/**
 * Lossless token stream and concrete syntax tree, for formatters.
 *
 * The TypeScript face of `IFmtTokenStream` / `IFmtCst` -- the same two APIs
 * pssfmt reads through `pssparser.tokens.tokenize()` and
 * `pssparser.cst.parse()`. Unlike `Parser`, nothing here builds an AST or
 * drops trivia: every character of the input is in exactly one token, so
 * `tokens.map(t => t.text).join('') === src` for any input, broken or not.
 *
 * Both entry points are synchronous; `await initPssParser()` once first.
 *
 * Positions: `start`, `stop` and `col` are code points, as in the C++ and
 * Python APIs, so they compare directly with pssfmt's. JavaScript strings are
 * UTF-16, so each token also carries `utf16Start` / `utf16End`, the offsets to
 * pass to `src.slice()`. The two agree whenever the source has no characters
 * outside the Basic Multilingual Plane.
 */
import { requireLoadedModule } from './wasm/loader.js';

/** Code: keywords, identifiers, literals, punctuation. */
export const CHANNEL_DEFAULT = 0;
/** Whitespace, newlines included. */
export const CHANNEL_WS = 10;
/** A `//` comment, without its line terminator. */
export const CHANNEL_SL_COMMENT = 11;
/** A `/* ... *\/` comment. */
export const CHANNEL_ML_COMMENT = 12;
/** A character the lexer could not match (type `TYPE_ERROR_CHAR`). */
export const CHANNEL_ERROR = 13;
/** A leading byte-order mark (type `TYPE_BOM`). */
export const CHANNEL_BOM = 14;

export const TYPE_ERROR_CHAR = -2;
export const TYPE_BOM = -3;

export interface FmtToken {
  /** Position in the stream, 0-based and contiguous, trivia included. */
  index: number;
  /** Lexer token type; `tokenTypeName()` gives its symbolic name. */
  type: number;
  /** One of the `CHANNEL_*` constants. */
  channel: number;
  /** First code point of the token, 0-based, inclusive. */
  start: number;
  /** Last code point of the token, 0-based, inclusive. */
  stop: number;
  /** Line of `start`, 1-based. */
  line: number;
  /** Column of `start`, 0-based, in code points. */
  col: number;
  /** UTF-16 offset of the token in the source string, inclusive. */
  utf16Start: number;
  /** UTF-16 offset just past the token: `src.slice(utf16Start, utf16End) === text`. */
  utf16End: number;
  /** The token's source text, exactly as written. */
  text: string;
}

/** A grammar rule; `start`/`stop` are token indices (into `tokens`), inclusive. */
export interface CstRuleNode {
  kind: 'rule';
  rule: string;
  ruleIndex: number;
  start: number;
  stop: number;
  children: CstNode[];
}

/**
 * A matched token. `token` indexes `tokens`; it is -1 for the end-of-file
 * terminal, which has no text and so no token.
 */
export interface CstTokenNode {
  kind: 'token';
  token: number;
}

/**
 * A token the parser skipped or invented while recovering from a syntax
 * error. `token` may be -1 for a token the parser invented ("missing X"),
 * which has no source text.
 */
export interface CstErrorNode {
  kind: 'error';
  token: number;
}

export type CstNode = CstRuleNode | CstTokenNode | CstErrorNode;

export interface Cst {
  /** The same tokens `tokenize()` returns for this source. */
  tokens: FmtToken[];
  /** The `compilation_unit` node; null only when the source could not be decoded. */
  root: CstRuleNode | null;
  /** Zero when the source matches the grammar; the tree is then exact. */
  numSyntaxErrors: number;
}

/* Must match FMT_TOKEN_STRIDE / FMT_CST_STRIDE in wasm/bindings.cpp. */
const TOKEN_STRIDE = 8;
const CST_STRIDE = 5;

function unpackTokens(src: string, flat: Int32Array): FmtToken[] {
  const n = flat.length / TOKEN_STRIDE;
  const tokens: FmtToken[] = new Array(n);
  let off = 0;
  for (let i = 0; i < n; i++) {
    const b = i * TOKEN_STRIDE;
    const end = off + flat[b + 7]!;
    tokens[i] = {
      index: flat[b]!,
      type: flat[b + 1]!,
      channel: flat[b + 2]!,
      start: flat[b + 3]!,
      stop: flat[b + 4]!,
      line: flat[b + 5]!,
      col: flat[b + 6]!,
      utf16Start: off,
      utf16End: end,
      text: src.slice(off, end),
    };
    off = end;
  }
  return tokens;
}

/** Lex `src` into every token, trivia and error characters included. */
export function tokenize(src: string): FmtToken[] {
  const raw = requireLoadedModule()._fmtTokenize(src);
  return unpackTokens(src, raw.tokens);
}

/** Parse `src` into a concrete syntax tree over `tokenize(src)`. No AST is built. */
export function parseCst(src: string): Cst {
  const raw = requireLoadedModule()._fmtParseCst(src);
  const tokens = unpackTokens(src, raw.tokens);
  const flat = raw.nodes;
  const names = ruleNames();

  let pos = 0;
  const read = (): CstNode => {
    const b = pos * CST_STRIDE;
    pos++;
    const kind = flat[b]!;
    const nchildren = flat[b + 4]!;
    if (kind === 0) {
      const children: CstNode[] = new Array(nchildren);
      for (let i = 0; i < nchildren; i++) {
        children[i] = read();
      }
      return {
        kind: 'rule',
        rule: names[flat[b + 1]!] ?? '',
        ruleIndex: flat[b + 1]!,
        start: flat[b + 2]!,
        stop: flat[b + 3]!,
        children,
      };
    }
    // Terminals never have children; skip any rather than misread the rest.
    for (let i = 0; i < nchildren; i++) {
      read();
    }
    return { kind: kind === 2 ? 'error' : 'token', token: flat[b + 1]! };
  };

  const root = flat.length > 0 ? (read() as CstRuleNode) : null;
  return { tokens, root, numSyntaxErrors: raw.numSyntaxErrors };
}

let typeNames: Map<number, string> | null = null;
let ruleNameList: string[] | null = null;

/** Symbolic name of a token type -- `"ID"`, `"SL_COMMENT"`, `"ERROR_CHAR"` -- or `""`. */
export function tokenTypeName(type: number): string {
  if (!typeNames) {
    typeNames = new Map(requireLoadedModule()._fmtTypeNames());
  }
  return typeNames.get(type) ?? '';
}

/** Grammar rule names, indexed by `CstRuleNode.ruleIndex`. */
export function ruleNames(): string[] {
  if (!ruleNameList) {
    ruleNameList = requireLoadedModule()._fmtRuleNames();
  }
  return ruleNameList;
}
