// lib_emit_summary.mjs — Node owner of the single-line, machine-readable
// '<PREFIX>: {json}' CI summary record, mirroring scripts/lib_emit_summary.sh
// (the bash owner, kubestellar/homebrew-tap#577) and
// scripts/lib_emit_summary.py (the Python owner, kubestellar/#581).
//
// scripts/jscpd-ratchet.mjs is the one CI gate in this repository written
// in Node (validate-formulae.yml's "Enforce duplication ratchet (jscpd)"
// step, kubestellar/homebrew-tap#771), so until this module it had no way
// to emit the structured *_SUMMARY: outcome record every sibling gate in
// the same job already emits (UNITTEST_SUMMARY, COVERAGE_GATE_SUMMARY,
// RUN_SHELL_TESTS_SUMMARY, SHELL_COVERAGE_SUMMARY, ...). Consumers grep
// '<PREFIX>_SUMMARY:' across CI logs in all three languages and rely on
// one record shape, so this module renders the exact same wire format:
//
//   - exactly one line: '<PREFIX>: {"k1":v1,"k2":v2,...}' — compact
//     separators, keys in caller-supplied insertion order (NOT sorted);
//   - int values become JSON numbers, null becomes JSON null, strings
//     are quoted with the same escapes the bash/Python owners use
//     (\\ \" \n \r \t \b \f short escapes, any other control character
//     including DEL as \u00XX; non-ASCII passed through verbatim);
//   - like the Python owner, values are typed by what the caller passes
//     (number | string | null), not inferred from a string's shape —
//     Node callers build real values, so there is no `:str` escape hatch;
//   - when $GITHUB_STEP_SUMMARY is set (GitHub Actions sets it for every
//     step), the same markdown table the bash/Python owners append —
//     a '### <Prefix>' heading plus one header row of keys and one row
//     of values, with a ✅/❌ icon on the `status` cell — is APPENDED.
//     Outside Actions this is a no-op, so local runs and tests are
//     unaffected.
//
// The wire-format twin-ness is enforced, not asserted:
// scripts/test_lib_emit_summary_parity.py runs this module in a subprocess
// and requires its line and its step-summary table to be byte-identical
// to the Python owner's format_summary_line()/format_step_summary_table()
// output for the same inputs (kubestellar/homebrew-tap#828).
//
// Stdout/file-only structured output: no exporter, metrics backend, or
// off-box data flow is added.
//
// Usage: import { emitCiSummary } from './lib_emit_summary.mjs';
//        emitCiSummary('JSCPD_RATCHET_SUMMARY', { status: 'pass', clones: 0 });
import { appendFileSync } from 'node:fs';

// Short JSON escapes, matching _emit_summary_json_escape / json_escape.
const SHORT_ESCAPES = new Map([
  ['\\', '\\\\'],
  ['"', '\\"'],
  ['\n', '\\n'],
  ['\r', '\\r'],
  ['\t', '\\t'],
  ['\b', '\\b'],
  ['\f', '\\f'],
]);

export function jsonEscape(text) {
  let out = '';
  for (const ch of text) {
    if (SHORT_ESCAPES.has(ch)) {
      out += SHORT_ESCAPES.get(ch);
    } else {
      const code = ch.codePointAt(0);
      // Anything below 0x20 plus DEL (0x7f): bash's [[:cntrl:]] class.
      if (code <= 0x1f || code === 0x7f) {
        out += `\\u${code.toString(16).padStart(4, '0')}`;
      } else {
        out += ch;
      }
    }
  }
  return out;
}

// Fixed-point decimal form for a finite number, matching the Python
// owner's json_value() and the bash owner's number recognition (bash
// only type-infers ^-?(0|[1-9][0-9]*)(\.[0-9]+)? as a number).
// String() alone is not wire-safe for two classes:
//   * exponent-form magnitudes (1e-7, 1e21): String() keeps the
//     exponent, which the bash owner would type-infer as a *string*;
//   * negative zero: String(-0) is '0', losing the '-0.0' the other
//     owners render.
// Both are expanded here with mantissa-digit arithmetic on String()'s
// shortest round-tripping digits (the same digits the Python owner's
// repr() provides), never a formatter that could re-introduce exponent
// form.
//
// Deliberately NOT changed: integral values whose String() is already
// positional (3, 5, -7) render bare, with no '.0'. JS has one number
// type, so a bare '5' is indistinguishable from a float 5.0 at this
// layer; the live Node caller (jscpd-ratchet.mjs) passes integer clone
// counts whose pinned records say "clones":5, matching the int branch
// of the Python owner and the bash owner's positional argv. Adding
// '.0' unconditionally would byte-diverge every live record.
function formatFixedPoint(value) {
  if (!Number.isFinite(value)) {
    throw new RangeError(`summary number values must be finite, not ${value}`);
  }
  if (Object.is(value, -0)) return '-0.0';
  const repr = String(value);
  if (/[eE]/.test(repr)) {
    const match = repr.match(/^(-?)(\d+)(?:\.(\d+))?e([+-]\d+)$/);
    if (!match) {
      throw new RangeError(`summary number has no fixed-point form: ${repr}`);
    }
    const sign = match[1];
    const digits = match[2] + (match[3] ?? '');
    const point = match[2].length + Number(match[4]);
    let body;
    if (point <= 0) {
      body = `0.${'0'.repeat(-point)}${digits}`;
    } else if (point >= digits.length) {
      body = `${digits}${'0'.repeat(point - digits.length)}.0`;
    } else {
      body = `${digits.slice(0, point)}.${digits.slice(point)}`;
    }
    return sign + body;
  }
  return repr;
}

export function jsonValue(value) {
  if (value === null) return 'null';
  if (typeof value === 'number') {
    return formatFixedPoint(value);
  }
  if (typeof value === 'string') return `"${jsonEscape(value)}"`;
  throw new TypeError(
    `summary values must be string, number or null, not ${typeof value}`,
  );
}

export function formatSummaryLine(prefix, fields) {
  if (!prefix) throw new Error('summary prefix must be non-empty');
  const body = Object.entries(fields).map(([key, value]) => {
    if (!key) throw new Error('summary field keys must be non-empty');
    return `"${jsonEscape(key)}":${jsonValue(value)}`;
  });
  return `${prefix}: {${body.join(',')}}`;
}

export function humanize(identifier) {
  const text = identifier.toLowerCase().replaceAll('_', ' ');
  return text.slice(0, 1).toUpperCase() + text.slice(1);
}

export function statusCell(status) {
  const icon = status === 'pass' || status === 'success' ? '✅' : '❌';
  return `${icon} ${status}`;
}

// Render text as inert markdown table-cell or inline-code-span content:
// the Node twin of the bash owner's md_escape_field (kubestellar/
// homebrew-tap#847, folded variant). Escapes & < > ` [ ] as HTML
// entities (they render as the literal characters on GitHub) and | as \|
// so a value cannot break out of a code span, split a table row, or
// plant live link syntax. Held to the bash/Python owners by the parity
// suites' hostile-value cases.
export function mdEscapeField(text) {
  return String(text)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('`', '&#96;')
    .replaceAll('[', '&#91;')
    .replaceAll(']', '&#93;')
    .replaceAll('|', '\\|');
}

export function formatStepSummaryTable(prefix, fields) {
  const lines = [`### ${humanize(prefix)}`, ''];
  const entries = Object.entries(fields);
  if (entries.length > 0) {
    let header = '|';
    let divider = '|';
    let row = '|';
    for (const [key, value] of entries) {
      let cell = value === null ? 'null' : String(value);
      // The status cell is repo vocabulary (pass/fail/success/...), so it
      // keeps its raw form plus the icon; every other value cell is
      // caller-controlled and gets the strong escaping rule.
      if (key === 'status') {
        cell = statusCell(cell);
      } else {
        cell = mdEscapeField(cell);
      }
      header += ` ${humanize(key)} |`;
      divider += '--------|';
      row += ` ${cell} |`;
    }
    lines.push(header, divider, row);
  }
  lines.push('');
  return lines;
}

export function emitCiSummary(prefix, fields, stream = process.stdout) {
  const line = formatSummaryLine(prefix, fields);
  stream.write(`${line}\n`);
  const stepSummary = process.env.GITHUB_STEP_SUMMARY;
  if (stepSummary) {
    appendFileSync(stepSummary, `${formatStepSummaryTable(prefix, fields).join('\n')}\n`);
  }
  return line;
}
