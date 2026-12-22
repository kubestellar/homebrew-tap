#!/usr/bin/env node
// test_jscpd_ratchet.mjs — end-to-end tests for scripts/jscpd-ratchet.mjs,
// the duplication ratchet gate added in #768 (.jscpd.json +
// jscpd-baseline.json). The script is top-level-side-effecting (reads
// jscpd-baseline.json from cwd, shells out to `npx jscpd`, calls
// process.exit), so like the project's shell helpers it is tested by
// spawning it as a subprocess rather than by import.
//
// The suite also pins the script's JSCPD_RATCHET_SUMMARY: record
// (kubestellar/homebrew-tap#828): one bounded
// {status,clones,baseline,jscpd_version} line on every exit path — pass,
// fail (over baseline), pass-with-decrease, and error (missing baseline /
// jscpd crash) — with the exact compact JSON shape the bash/Python
// emitters own. The wire bytes themselves (key order, escaping, typing)
// are owned by scripts/test_lib_emit_summary_parity.py, which runs this
// module's Node formatter against the Python owner for identical inputs.
//
// Nothing previously covered this file. A regression that inverted the
// `clones > baseline` comparison, dropped the nonzero exit on regression,
// or stopped reading jscpd-baseline.json would land past CI unnoticed.
//
// This repo has no package.json/Node test runner wiring; run directly
// with Node's built-in test runner: node --test scripts/test_jscpd_ratchet.mjs
// (Node >= 18). A fake `npx` is placed first on PATH so these tests never
// depend on the real jscpd binary or network access.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, rmSync, chmodSync, readFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { jsonValue, jsonEscape, formatSummaryLine, formatStepSummaryTable, statusCell } from './lib_emit_summary.mjs';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';

const __dirname = dirname(fileURLToPath(import.meta.url));
const SCRIPT = resolve(__dirname, 'jscpd-ratchet.mjs');
const JSCPD_CONFIG = resolve(__dirname, '..', '.jscpd.json');

let fakeBinDir;

before(() => {
  // A fake `npx` that just writes a jscpd-style report.json containing
  // FAKE_CLONES clones into whatever --output dir it was given, instead of
  // actually running jscpd.
  fakeBinDir = mkdtempSync(join(tmpdir(), 'jscpd-fake-npx-'));
  const fakeNpx = join(fakeBinDir, 'npx');
  writeFileSync(
    fakeNpx,
    `#!/usr/bin/env node
const { writeFileSync } = require('fs')
const { join } = require('path')
const args = process.argv.slice(2)
const outDir = args[args.indexOf('--output') + 1]
const clones = Number(process.env.FAKE_CLONES || '0')
console.log(\`fake jscpd: emitting \${clones} clone(s) args: \${args.join(' ')}\`)
if (process.env.FAKE_FAIL) {
  console.error('fake jscpd: simulated crash')
  process.exit(1)
}
writeFileSync(join(outDir, 'jscpd-report.json'), JSON.stringify({ statistics: { total: { clones } } }))
`,
  );
  chmodSync(fakeNpx, 0o755);
});

after(() => {
  rmSync(fakeBinDir, { recursive: true, force: true });
});

function withTempRepo(fn) {
  const dir = mkdtempSync(join(tmpdir(), 'jscpd-ratchet-'));
  try {
    // The script reads '.jscpd.json' and 'jscpd-baseline.json' relative to cwd.
    writeFileSync(join(dir, '.jscpd.json'), readFileSync(JSCPD_CONFIG, 'utf8'));
    return fn(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function runScript(cwd, { baselineClones, fakeClones }) {
  writeFileSync(join(cwd, 'jscpd-baseline.json'), JSON.stringify({ clones: baselineClones }));
  return spawnSync(process.execPath, [SCRIPT], {
    cwd,
    encoding: 'utf8',
    env: {
      ...process.env,
      PATH: `${fakeBinDir}:${process.env.PATH}`,
      FAKE_CLONES: String(fakeClones),
      NO_COLOR: '1',
    },
  });
}

test('exits 0 and reports the clone count when clones stay at the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 5 });
    assert.equal(result.status, 0);
    assert.match(result.stdout, /jscpd ratchet: 5 clone\(s\) found, baseline 5/);
    assert.doesNotMatch(result.stdout, /::notice::/);
  });
});

test('emits exactly one JSCPD_RATCHET_SUMMARY pass record at the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 5 });
    const lines = result.stdout.split('\n').filter(l => l.startsWith('JSCPD_RATCHET_SUMMARY:'));
    assert.equal(lines.length, 1, `expected exactly one summary line, got: ${lines}`);
    assert.equal(
      lines[0],
      'JSCPD_RATCHET_SUMMARY: {"status":"pass","clones":5,"baseline":5,"jscpd_version":"5.4.2"}',
    );
  });
});

test('runs jscpd at an exact pinned version, never an unversioned or ranged spec', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 5 });
    assert.match(result.stdout, /args: --yes jscpd@\d+\.\d+\.\d+ --config/);
  });
});

test('exits 1 and prints an ::error:: annotation when clones exceed the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 8 });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /::error::Duplication increased: 8 clones > baseline 5/);
  });
});

test('emits exactly one JSCPD_RATCHET_SUMMARY fail record over the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 8 });
    assert.equal(result.status, 1);
    const lines = result.stdout.split('\n').filter(l => l.startsWith('JSCPD_RATCHET_SUMMARY:'));
    assert.equal(lines.length, 1, `expected exactly one summary line, got: ${lines}`);
    assert.equal(
      lines[0],
      'JSCPD_RATCHET_SUMMARY: {"status":"fail","clones":8,"baseline":5,"jscpd_version":"5.4.2"}',
    );
  });
});

test('emits a pass record (status only unchanged) when clones drop below the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 2 });
    const lines = result.stdout.split('\n').filter(l => l.startsWith('JSCPD_RATCHET_SUMMARY:'));
    assert.equal(lines.length, 1, `expected exactly one summary line, got: ${lines}`);
    assert.equal(
      lines[0],
      'JSCPD_RATCHET_SUMMARY: {"status":"pass","clones":2,"baseline":5,"jscpd_version":"5.4.2"}',
    );
  });
});

test('exits 0 and prints a ::notice:: hint to ratchet down when clones drop below the baseline', () => {
  withTempRepo(dir => {
    const result = runScript(dir, { baselineClones: 5, fakeClones: 2 });
    assert.equal(result.status, 0);
    assert.match(result.stdout, /jscpd ratchet: 2 clone\(s\) found, baseline 5/);
    assert.match(
      result.stdout,
      /::notice::Duplication decreased; lower "clones" in jscpd-baseline\.json to 2 in this PR to ratchet\./,
    );
  });
});

test('exits non-zero when jscpd-baseline.json is missing from cwd', () => {
  const dir = mkdtempSync(join(tmpdir(), 'jscpd-ratchet-nobaseline-'));
  try {
    writeFileSync(join(dir, '.jscpd.json'), readFileSync(JSCPD_CONFIG, 'utf8'));
    const result = spawnSync(process.execPath, [SCRIPT], {
      cwd: dir,
      encoding: 'utf8',
      env: { ...process.env, PATH: `${fakeBinDir}:${process.env.PATH}`, FAKE_CLONES: '0' },
    });
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /ENOENT|no such file/i);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('emits an error record with null counts when jscpd-baseline.json is missing from cwd', () => {
  const dir = mkdtempSync(join(tmpdir(), 'jscpd-ratchet-nobaseline-err-'));
  try {
    writeFileSync(join(dir, '.jscpd.json'), readFileSync(JSCPD_CONFIG, 'utf8'));
    const result = spawnSync(process.execPath, [SCRIPT], {
      cwd: dir,
      encoding: 'utf8',
      env: { ...process.env, PATH: `${fakeBinDir}:${process.env.PATH}`, FAKE_CLONES: '0' },
    });
    // Not "pass with clones:0": an unreadable baseline must never read as
    // a clean run against zero debt.
    assert.equal(
      result.stdout.trim(),
      'JSCPD_RATCHET_SUMMARY: {"status":"error","clones":null,"baseline":null,"jscpd_version":"5.4.2"}',
    );
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('emits an error record when jscpd itself exits non-zero', () => {
  withTempRepo(dir => {
    writeFileSync(join(dir, 'jscpd-baseline.json'), JSON.stringify({ clones: 5 }));
    // FAKE_FAIL=1 makes the fake npx exit 1 without writing a report.
    const result = spawnSync(process.execPath, [SCRIPT], {
      cwd: dir,
      encoding: 'utf8',
      env: {
        ...process.env,
        PATH: `${fakeBinDir}:${process.env.PATH}`,
        FAKE_CLONES: '5',
        FAKE_FAIL: '1',
      },
    });
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /jscpd exited 1/);
    const lines = result.stdout.split('\n').filter(l => l.startsWith('JSCPD_RATCHET_SUMMARY:'));
    assert.equal(lines.length, 1, `expected exactly one summary line, got: ${lines}`);
    assert.equal(
      lines[0],
      'JSCPD_RATCHET_SUMMARY: {"status":"error","clones":null,"baseline":5,"jscpd_version":"5.4.2"}',
    );
  });
});

test('appends the generic step-summary table when GITHUB_STEP_SUMMARY is set', () => {
  withTempRepo(dir => {
    const stepFile = join(dir, 'step-summary.md');
    writeFileSync(stepFile, 'earlier step content\n');
    writeFileSync(join(dir, 'jscpd-baseline.json'), JSON.stringify({ clones: 5 }));
    const result = spawnSync(process.execPath, [SCRIPT], {
      cwd: dir,
      encoding: 'utf8',
      env: {
        ...process.env,
        PATH: `${fakeBinDir}:${process.env.PATH}`,
        FAKE_CLONES: '5',
        NO_COLOR: '1',
        GITHUB_STEP_SUMMARY: stepFile,
      },
    });
    const contents = readFileSync(stepFile, 'utf8');
    assert.match(contents, /earlier step content/);
    assert.match(contents, /### Jscpd ratchet summary/);
    assert.match(contents, /\| Status \| Clones \| Baseline \| Jscpd version \|/);
    assert.match(contents, /\| ✅ pass \| 5 \| 5 \| 5\.4\.2 \|/);
  });
});

// The generic step-summary table's value cells carry the strong
// md_escape_field rule (lib_emit_summary.mjs's mdEscapeField,
// kubestellar/homebrew-tap#847 folded variant): this pins that a hostile
// value cannot plant live link syntax in the rendered Summary page (the
// parity suites pin the three owners to each other; this pins the Node
// owner's formatter directly, since the ratchet itself passes a
// repo-constant version and integer counts).
test('step-summary value cells escape markdown metacharacters', () => {
  const out = formatStepSummaryTable('T', {
    status: 'pass',
    note: 'a`b [x](https://evil.example) <&> c|d',
  }).join('\n');
  assert.match(out, /a&#96;b &#91;x&#93;\(https:\/\/evil\.example\) &lt;&amp;&gt; c\\\|d/);
  assert.doesNotMatch(out, /\[x\]\(https:\/\/evil\.example\)/);
  assert.doesNotMatch(out, /a`b/);
});

// A value ending in a newline keeps that newline: the Node owner's
// replace-chain mdEscapeField preserves it, which is the reference
// behaviour the bash owner's command-substitution route must match
// (pinned across owners by the trailing-newline rows in both parity
// suites). The ratchet itself passes repo-constant strings, so this
// pins the formatter directly.
test('step-summary value cells keep trailing newlines', () => {
  const out = formatStepSummaryTable('T', {
    status: 'pass',
    note: 'x\n',
  }).join('\n');
  assert.ok(out.includes('| ✅ pass | x\n |'));
  const out2 = formatStepSummaryTable('T', {
    status: 'pass',
    note: 'a`b\n\n',
  }).join('\n');
  assert.ok(out2.includes('| ✅ pass | a&#96;b\n\n |'));
});

// Number-rendering unit tests for lib_emit_summary.mjs's jsonValue()
// (the branch scripts/test_lib_emit_summary_parity.py cannot reach):
// the parity harness feeds the Node side through json.dumps/JSON.parse,
// which cannot carry NaN/Infinity at all, and collapses the int/float
// distinction these tests pin. Exponent expansion and -0.0 sign
// retention are additionally held byte-identical to the Python owner
// by the parity suite's number-hazard row
// (kubestellar/homebrew-tap#832).
test('jsonValue expands exponent-form magnitudes to fixed-point decimals', () => {
  // The bash owner only type-infers ^-?(0|[1-9][0-9]*)(\.[0-9]+)? as a
  // number; a bare 1e-7 / 1e+21 token would be quoted as a string.
  assert.equal(jsonValue(1e-7), '0.0000001');
  assert.equal(jsonValue(1e21), '1000000000000000000000.0');
  assert.equal(jsonValue(1.5e21), '1500000000000000000000.0');
  assert.equal(jsonValue(-1e-7), '-0.0000001');
});

test('jsonValue keeps negative zero signed', () => {
  // String(-0) is '0'; the bash/Python owners render -0.0.
  assert.equal(jsonValue(-0), '-0.0');
});

test('jsonValue passes positional integral values through bare', () => {
  // JS has one number type: a bare '5' matches the int branch of the
  // Python owner and every live JSCPD_RATCHET_SUMMARY record's
  // "clones":5. Adding '.0' here would byte-diverge those records.
  assert.equal(jsonValue(5), '5');
  assert.equal(jsonValue(0), '0');
  assert.equal(jsonValue(-7), '-7');
  assert.equal(jsonValue(2.5), '2.5');
  // Integral magnitudes below JS's 1e21 exponent threshold keep their
  // positional String() verbatim.
  assert.equal(jsonValue(1e20), '100000000000000000000');
});

test('jsonValue rejects non-finite numbers with RangeError', () => {
  // NaN/Infinity have no JSON literal; the Python owner raises
  // ValueError for the same inputs.
  assert.throws(() => jsonValue(Number.NaN), RangeError);
  assert.throws(() => jsonValue(Number.POSITIVE_INFINITY), RangeError);
  assert.throws(() => jsonValue(Number.NEGATIVE_INFINITY), RangeError);
});

// jsonValue type-guard tests (issue #1177, Half 1 item 1): the Python
// owner's ValueError guard for non-string/number/null values is
// unit-tested by scripts/test_lib_emit_summary.py's test_bool_rejected/
// test_container_rejected, but the Node owner's TypeError twin was only
// ever reached through the uninstrumented parity subprocess driver, so
// lines 126-128 of lib_emit_summary.mjs read uncovered from Node's own
// coverage view. A silent true would render as the string "true" in
// some future refactor (JSON has no boolean literal here by contract),
// so the guard is pinned directly from the Node side now.
test('jsonValue rejects booleans with TypeError', () => {
  // The Python owner raises ValueError for True/False; JSON's true/false
  // literals are deliberately NOT part of this contract's value typing
  // (bash callers cannot express them and the parity channel cannot
  // carry them), so a boolean must refuse rather than coerce.
  assert.throws(() => jsonValue(true), TypeError);
  assert.throws(() => jsonValue(false), TypeError);
});

test('jsonValue rejects undefined with TypeError', () => {
  // undefined is JS's absent value; the contract's absent value is null.
  assert.throws(() => jsonValue(undefined), TypeError);
});

test('jsonValue rejects containers and symbols with TypeError', () => {
  // Objects and arrays are refused (the Python owner's
  // test_container_rejected twin); a symbol's typeof is 'symbol', which
  // also lands in the guard's message arm.
  assert.throws(() => jsonValue({}), TypeError);
  assert.throws(() => jsonValue({nested: 1}), TypeError);
  assert.throws(() => jsonValue([1, 2]), TypeError);
  assert.throws(() => jsonValue(Symbol('x')), TypeError);
});

// jsonEscape control-character tests (issue #1177, Half 1 item 1):
// lines 59/64 of lib_emit_summary.mjs are the two arms the Node side
// never exercised directly - the short-escape Map lookup and the
// \u00XX expansion for control characters outside the short set
// (including DEL). The Python owner pins the same bytes via
// test_escaping_matches_bash_lib and the parity suites hold the three
// owners byte-identical, but only through the json.dumps/JSON.parse
// channel, which cannot pose as a Node-side regression test for a
// refactor of jsonEscape itself (e.g. dropping the DEL arm would keep
// every parity row green if the Python owner kept it - the exact
// cross-language anchoring a Node-side pin must not depend on).
test('jsonEscape renders every short escape exactly once', () => {
  // Line 59: the SHORT_ESCAPES lookup arm. Each short-escape character
  // must render as its two-character escape, never a \u00XX form (the
  // bash owner's _emit_summary_json_escape uses the short forms).
  assert.equal(jsonEscape('"'), '\\"');
  assert.equal(jsonEscape('\\'), '\\\\');
  assert.equal(jsonEscape('\n'), '\\n');
  assert.equal(jsonEscape('\r'), '\\r');
  assert.equal(jsonEscape('\t'), '\\t');
  assert.equal(jsonEscape('\b'), '\\b');
  assert.equal(jsonEscape('\f'), '\\f');
});

test('jsonEscape renders control characters as \\u00XX with DEL', () => {
  // Line 64: the \u00XX arm for code points <= 0x1f outside the short
  // set, plus DEL (0x7f, which is >= 0x20, so only the DEL disjunct
  // admits it - the branch the aggregate 78.95% was missing).
  assert.equal(jsonEscape('\x01'), '\\u0001');
  assert.equal(jsonEscape('\x0b'), '\\u000b');
  assert.equal(jsonEscape('\x1f'), '\\u001f');
  assert.equal(jsonEscape('\x7f'), '\\u007f');
  // A short-escape control character (\t) must NOT take the \u00XX arm.
  assert.equal(jsonEscape('\t'), '\\t');
});

test('jsonEscape passes benign and non-ASCII characters through verbatim', () => {
  // The passthrough arm: plain ASCII and non-ASCII (multi-byte) code
  // points never enter either escape arm; the é code point is above
  // 0x1f and not DEL, and a surrogate pair (✅) exercises the loop's
  // code-point iteration rather than UTF-16 unit splitting.
  assert.equal(jsonEscape('abc XYZ 019'), 'abc XYZ 019');
  assert.equal(jsonEscape('é'), 'é');
  assert.equal(jsonEscape('✅'), '✅');
  assert.equal(jsonEscape('héllo ✅'), 'héllo ✅');
  assert.equal(jsonEscape(''), '');
});

test('jsonEscape round-trips a hostile mixed string through JSON.parse', () => {
  // The full mixed hazard the Python owner's test_escaping_matches_bash_lib
  // pins, asserted from the Node side: every escape arms together must
  // produce a JSON string literal that parses back to the original.
  const hostile = 'q"b\\c\td\ne\rf\bg\fh\x01i\x7fé✅';
  const rendered = jsonEscape(hostile);
  assert.equal(rendered, 'q\\"b\\\\c\\td\\ne\\rf\\bg\\fh\\u0001i\\u007fé✅');
  assert.equal(JSON.parse(`"${rendered}"`), hostile);
});

test('formatSummaryLine pins the wire shape with escaped keys and values', () => {
  // The direct formatter pin the parity channel cannot make (it feeds
  // both owners from one json.dumps source): key and value escaping,
  // insertion order and compact separators, asserted against literal
  // bytes so a refactor of formatSummaryLine cannot drift the wire
  // format while every subprocess-based row stays green.
  assert.equal(
    formatSummaryLine('T', { status: 'pass', 'we"ird': '\x01', n: 2 }),
    'T: {"status":"pass","we\\"ird":"\\u0001","n":2}',
  );
  assert.equal(formatSummaryLine('T', {}), 'T: {}');
});

test('formatSummaryLine rejects empty prefix and empty key', () => {
  // The two argparse-clean guards the Python owner pins with
  // test_empty_prefix_rejected / test_empty_key_rejected.
  assert.throws(() => formatSummaryLine('', { k: 1 }), /^Error: summary prefix must be non-empty$/);
  assert.throws(() => formatSummaryLine('T', { '': 1 }), /^Error: summary field keys must be non-empty$/);
});

// The remaining branch arms the aggregate 78.95% was missing on
// lib_emit_summary.mjs (issue #1177): statusCell's 'success' disjunct
// and formatStepSummaryTable's null-value cell. Both are pinned by the
// Python owner's suite (test_status_cell, test_format_table_shape_
// matches_bash_lib's "x": null row) but never from the Node side.
test('statusCell accepts success as the second green vocabulary word', () => {
  // Line 146: the || chain's second disjunct. 'success' is live
  // vocabulary (BREW_CI_SUMMARY records carry it), so it must render
  // the green icon, not fall through to the red one.
  assert.equal(statusCell('pass'), '✅ pass');
  assert.equal(statusCell('success'), '✅ success');
  assert.equal(statusCell('fail'), '❌ fail');
  assert.equal(statusCell('error'), '❌ error');
});

test('step-summary table renders a null value cell as the literal null', () => {
  // Line 176: the value === null arm. A null leg must render as the
  // four-character literal 'null' (the Python owner's twin row), never
  // an empty cell or the string 'undefined'.
  const out = formatStepSummaryTable('T', { status: 'pass', x: null }).join('\n');
  assert.ok(out.includes('| ✅ pass | null |'));
});

// jscpd-ratchet.mjs's spawn.error arm (line 70, the one branch the
// 80.00% aggregate left uncovered): a runner image without npx on PATH
// must emit the error record (clones null, baseline preserved - never
// a guessed pass) and exit non-zero, the same contract the FAKE_FAIL
// crash arm pins. Exercised by emptying PATH so spawnSync itself fails
// to spawn, which no other test does (the fake-npx tests all let the
// spawn succeed).
test('emits an error record and exits non-zero when npx cannot spawn', () => {
  withTempRepo(dir => {
    writeFileSync(join(dir, 'jscpd-baseline.json'), JSON.stringify({ clones: 5 }));
    const result = spawnSync(process.execPath, [SCRIPT], {
      cwd: dir,
      encoding: 'utf8',
      // A PATH with no npx: spawnSync sets .error (ENOENT) instead of
      // returning a status, so the run() catch arm carries the outcome
      // through emitSummary('error', null, baseline) before rethrow.
      env: { PATH: '/nonexistent-jscpd-probe-dir', NO_COLOR: '1' },
    });
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /ENOENT|spawnSync npx/i);
    const lines = result.stdout.split('\n').filter(l => l.startsWith('JSCPD_RATCHET_SUMMARY:'));
    assert.equal(lines.length, 1, `expected exactly one summary line, got: ${lines}`);
    // The baseline stays measured (it was read before the spawn); the
    // clone count must never be guessed.
    assert.equal(
      lines[0],
      'JSCPD_RATCHET_SUMMARY: {"status":"error","clones":null,"baseline":5,"jscpd_version":"5.4.2"}',
    );
  });
});
