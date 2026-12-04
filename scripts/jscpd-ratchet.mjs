// Duplication ratchet: runs jscpd with .jscpd.json and fails only when the
// clone count grows past the committed baseline (jscpd-baseline.json).
// Existing debt never fails the gate; a PR that lowers duplication should
// lower the baseline in the same PR.
//
// Unlike docs/console-marketplace, test_*.py/test_*.sh are NOT excluded
// here: this repo's repeated duplication findings (e.g. #704/#710/#743/
// #745/#756) were almost all duplicated test helpers/regexes across
// test_*.py and test_*.sh modules, not production code, so excluding
// tests would blind the gate to the exact class it exists to catch.
//
// This repo has no package.json/Node tooling elsewhere, so jscpd is
// fetched on demand via `npx --yes` at an exact pinned version, so a new
// upstream release cannot change the clone count or run unreviewed code in CI.
// Bump JSCPD_VERSION deliberately (and re-check the baseline) to upgrade.
// Run directly: node scripts/jscpd-ratchet.mjs
//
// Structured output: every exit path prints exactly one bounded
// `JSCPD_RATCHET_SUMMARY: {status,clones,baseline,jscpd_version}` line via
// scripts/lib_emit_summary.mjs (the Node owner of the shared
// '<PREFIX>: {json}' CI summary contract, byte-identical to the bash/Python
// owners; kubestellar/homebrew-tap#828). The `clones`/`baseline` integers
// are the exact quantities the pass/fail decision compares, so the
// "Formula drift health" record set in docs/slo.md covers this step too —
// before this, the step's only outcome record was the free-text
// "jscpd ratchet: N clone(s) found" line, whose shape has already drifted
// once (#770 added the leading blank line) with no test noticing.
// Stdout/$GITHUB_STEP_SUMMARY-only: no exporter, metrics backend, or
// off-box data flow, and no unbounded label values (status is
// pass/fail/error; version is the repo-controlled pinned constant).
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { emitCiSummary } from './lib_emit_summary.mjs';

const JSCPD_VERSION = '5.4.2';
const baselinePath = 'jscpd-baseline.json';

const emitSummary = (status, clones, baseline) =>
  emitCiSummary('JSCPD_RATCHET_SUMMARY', {
    status,
    clones,
    baseline,
    jscpd_version: JSCPD_VERSION,
  });

function readBaseline() {
  try {
    return JSON.parse(readFileSync(baselinePath, 'utf8')).clones;
  } catch (err) {
    // The baseline is unreadable: 0 would claim "passing against 0 clones",
    // so emit an error record (clones/baseline as null, never a guessed
    // number) and let the original ENOENT traceback surface on stderr.
    emitSummary('error', null, null);
    throw err;
  }
}

function run() {
  const baseline = readBaseline();
  const outDir = mkdtempSync(join(tmpdir(), 'jscpd-'));
  try {
    const spawn = spawnSync(
      'npx',
      ['--yes', `jscpd@${JSCPD_VERSION}`, '--config', '.jscpd.json', '--reporters', 'console,json', '--output', outDir],
      { stdio: 'inherit' },
    );
    if (spawn.error) throw spawn.error;
    if (spawn.status !== 0) throw new Error(`jscpd exited ${spawn.status}`);

    const report = JSON.parse(readFileSync(join(outDir, 'jscpd-report.json'), 'utf8'));
    const clones = report.statistics.total.clones;

    console.log(`\njscpd ratchet: ${clones} clone(s) found, baseline ${baseline}`);
    if (clones > baseline) {
      emitSummary('fail', clones, baseline);
      console.error(`::error::Duplication increased: ${clones} clones > baseline ${baseline}. Remove the new duplication (see clones above).`);
      process.exitCode = 1;
      return;
    }
    if (clones < baseline) {
      console.log(`::notice::Duplication decreased; lower "clones" in ${baselinePath} to ${clones} in this PR to ratchet.`);
    }
    emitSummary('pass', clones, baseline);
  } catch (err) {
    emitSummary('error', null, baseline);
    throw err;
  } finally {
    rmSync(outDir, { recursive: true, force: true });
  }
}

run();
