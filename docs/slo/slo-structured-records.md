## SLOs (Service Level Objectives) - structured-summary records and gates

- **Formula CI health** now has a grep-able, structured per-run outcome
  record: `brew-ci.yml`'s "Emit CI-observability summary" step (`if:
  always()`) runs `scripts/brew_ci_summary.sh` and emits a bounded
  `BREW_CI_SUMMARY:` line (job status, OS, formula counts — no exporter, no
  external data flow) per matrix OS, matching `validate_formulae.py`'s
  `VALIDATE_FORMULAE_SUMMARY:` and `verify_release_health.sh`'s
  `VERIFY_RELEASE_HEALTH_SUMMARY:`. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  `workflows` permission gap previously tracked here and in
  [#425](https://github.com/kubestellar/homebrew-tap/issues/425). The step
  runs before the ubuntu-only untap teardown empties the Cellar (issue
  [#1263](https://github.com/kubestellar/homebrew-tap/issues/1263)): for its
  first 102 days the teardown sat above the summary step, so every ubuntu
  run recorded `installed_count:0` no matter what the install leg
  installed, and the reorder is pinned by
  `scripts/test_brew_ci_summary_step_order_doc_drift.py`.
- **Formula CI health** also has a structured-summary record for the
  `brew-audit-and-install` job's own namesake step, the one every later
  per-step record in this section descends from:
  `scripts/brew_audit_all.sh` (the "brew audit --strict (all formulae)"
  step) emits a bounded `BREW_AUDIT_SUMMARY:` line
  (status/formula_count/warned_count/failed_formula — no exporter, no
  external data flow) on both the pass and fail paths, since
  [#544](https://github.com/kubestellar/homebrew-tap/pull/544)
  (2026-09-23; scripts-only, the step already ran the script). Reading
  the record when triaging a red `Homebrew CI` run: `warned_count` is
  the number of formulae absorbed by the known `redundant_version`
  false-positive tolerance ([#515](https://github.com/kubestellar/homebrew-tap/pull/515)'s
  ruling - a warning is not a failure), `failed_formula` names the
  first stem that failed outside that tolerance, and
  `failed_formula` `null` with a non-zero `warned_count` is the
  all-absorbed pass shape. The line is the step's only aggregate
  outcome record: everything above it in the log is per-formula
  `::group::` blocks. Verified live on scheduled run
  [49992296066](https://github.com/kubestellar/homebrew-tap/actions/runs/49992296066)
  (one line per matrix OS).
- **PR-gate health** (the merge-gate context `Verify PR Title` serves)
  has the matching structured-summary record for its gate:
  `scripts/verify_pr_title.sh` (the "Validate PR title" step of
  `pr-verifier.yml`) emits a bounded `VERIFY_PR_TITLE_SUMMARY:` line
  (status/title_length — no exporter, no external data flow) on both
  the accept and reject exit paths, since
  [#735](https://github.com/kubestellar/homebrew-tap/pull/735)
  (2026-10-13; scripts-only, the step's `run: scripts/verify_pr_title.sh`
  call site is unchanged, so the record needed no workflow half).
  `title_length` is a bounded integer rather than the title text
  (which may be arbitrary), so the record stays a fixed grep-able
  shape. Reading the record when triaging a red `Verify PR Title`
  check: `status` `fail` is the gate rejecting the title, and the
  record line is that rejection's only fixed-shape observable — the
  check's other output is the free-text `::error::` annotation and the
  help block, so a grep across a fork PR's awaiting-approval runs
  (where the red may have scrolled away) still finds every verdict.
  Verified live on run
  [50009565757](https://github.com/kubestellar/homebrew-tap/actions/runs/50009565757)
  (pass leg) and rejected-title run
  [49332752153](https://github.com/kubestellar/homebrew-tap/actions/runs/49332752153)
  (fail leg).
- **Formula fuzz health** has the matching structured-summary record:
  `fuzz.yml`'s "Emit CI-observability summary" step (`if: always()`, so it
  now runs even when an earlier step in the job fails) runs
  `scripts/fuzz_summary.sh` (tested in `scripts/test_fuzz_summary.sh`) and
  emits a bounded `FUZZ_SUMMARY:` line (job status and formula count — no
  exporter, no external data flow), replacing the old fixed free-text
  "Fuzzing summary" step. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  gap previously tracked in
  [#413](https://github.com/kubestellar/homebrew-tap/issues/413).
- **Formula drift health** has the matching structured-summary record for
  its unit-test step: `validate-formulae.yml`'s "Run all scripts/test_\*.py
  unit tests" step now delegates to `scripts/unittest_summary.sh` (tested in
  `scripts/test_unittest_summary.sh`), which emits a bounded
  `UNITTEST_SUMMARY:` line (status/counts only — no exporter, no external
  data flow) while preserving the full verbose `unittest` output, and
  distinguishes the "no tests ran" outcome (`unittest` exit code 5) from an
  undifferentiated non-zero exit — closing the silent-skip failure class
  tracked in #268. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  gap previously tracked in
  [#425](https://github.com/kubestellar/homebrew-tap/issues/425).
- **Formula CI health** also has a structured-summary record for the
  `brew-ci.yml` tap-registration step itself:
  `scripts/brew_tap_setup.sh` (the "Set up Homebrew tap" step) now emits a
  bounded `BREW_TAP_SETUP_SUMMARY:` line (status/tap_result/trust_supported/
  tap_name — no exporter, no external data flow) before every exit path,
  matching the other `*_SUMMARY:` lines above. Before this, the step
  emitted zero log output on any branch, which is the exact gap called out
  in the
  [`brew-ci.yml` Linux "untrusted tap"](../postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md)
  postmortem's Action Items ("a smoke check that fails loudly instead of
  silently degrading when tap-registration behavior changes"). Applied in
  [#654](https://github.com/kubestellar/homebrew-tap/pull/654).
- **Formula CI health** also has a structured-summary record for the
  `brew-ci.yml` tap-*teardown* step, the paired counterpart to the
  tap-registration step above: `scripts/brew_untap_self.sh` (the "Untap
  self before post-cleanup" step) now emits a bounded
  `BREW_UNTAP_SELF_SUMMARY:` line (status/untap_result/uninstalled_count/
  tap_dir_action — no exporter, no external data flow) before its single
  exit path, matching the other `*_SUMMARY:` lines above. Before this, the
  step emitted zero log output on any branch — the same gap
  `scripts/brew_tap_setup.sh` had before #654, except on the teardown side
  a reader could not tell whether `brew untap` succeeded, how many
  formulae were uninstalled first, or whether the tap directory needed to
  be forcibly recreated. Closes
  [#685](https://github.com/kubestellar/homebrew-tap/issues/685).
- **Formula CI health** also has structured-summary records for the two
  remaining `brew-audit-and-install` job steps that had none:
  `scripts/brew_install_smoke.sh` (the "brew install smoke test" step) now
  emits a bounded `BREW_INSTALL_SMOKE_SUMMARY:` line
  (status/formula_count/installed_count/skipped_count), and
  `scripts/brew_test_installed.sh` (the "brew test (installed formulae)"
  step) now emits a bounded `BREW_TEST_INSTALLED_SUMMARY:` line
  (status/formula_count/tested_count/skipped_count) — no exporter, no
  external data flow. Before this, the final `BREW_CI_SUMMARY:` line's
  `installed_count` was the only structured signal for either step,
  with no way to tell how many formulae were skipped (missing
  `pull_request` release artifact, or never installed) versus actually
  attempted.
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Enforce 100% coverage gate" step:
  `scripts/coverage_gate.py` (tested in `scripts/test_coverage_gate.py`)
  now emits a bounded `COVERAGE_GATE_SUMMARY:` line
  (status/threshold/percent_covered — no exporter, no external data flow)
  before every exit path, matching the `SHELL_COVERAGE_SUMMARY:` record its
  sibling `scripts/shell_coverage_gate.sh` already emitted for the shell
  branch-coverage gate in the same job (which also emits a bounded
  `SHELL_FILE_FLOORS_SUMMARY:` line — status/files/below_floor_count/
  unenumerated_count, no exporter, no external data flow — for the
  per-file floor half of that gate, the console-kb#4149 option-B
  ruling's port, so a reader can tell the aggregate ratchet's outcome
  from the per-file ratchet's in the same log). Before this, the step's only
  outcome record was the raw `coverage report` table, so a reader had to
  open the step log to tell whether/why the 100% ratchet passed, failed,
  or could not run at all (missing `coverage` package, missing `scripts/`,
  or an upstream test failure).
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Run scripts/test_\*.sh shell regression tests"
  step: `scripts/run_shell_tests.sh` now emits a bounded
  `RUN_SHELL_TESTS_SUMMARY:` line (status/pass/fail/total — no exporter,
  no external data flow) before every exit path, matching
  `scripts/unittest_summary.sh`'s `UNITTEST_SUMMARY:` record for the
  Python-side test-discovery step in the same job. Before this, the
  runner's only outcome record was its own free-text "run_shell_tests.sh
  summary: N passed, M failed, T total" line (still emitted unchanged),
  not a grep-able, fixed-shape JSON record.
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Enforce duplication ratchet (jscpd)" step:
  `scripts/jscpd-ratchet.mjs` (tested in `scripts/test_jscpd_ratchet.mjs`)
  now emits a bounded `JSCPD_RATCHET_SUMMARY:` line
  (status/clones/baseline/jscpd_version — no exporter, no external data
  flow) on every exit path, via `scripts/lib_emit_summary.mjs` — the Node
  owner of the shared `'<PREFIX>: {json}'` contract the bash
  (`scripts/lib_emit_summary.sh`) and Python (`scripts/lib_emit_summary.py`)
  owners already serve, held byte-identical to the Python owner by
  `scripts/test_lib_emit_summary_parity.py`. Before this, the step was the
  one gate in that job with no structured record: its only outcome record
  was the free-text "jscpd ratchet: N clone(s) found" line, while every
  sibling gate in the same job (`UNITTEST_SUMMARY`,
  `COVERAGE_GATE_SUMMARY`, `RUN_SHELL_TESTS_SUMMARY`,
  `SHELL_COVERAGE_SUMMARY`, `VALIDATE_FORMULAE_SUMMARY`,
  `VERIFY_RELEASE_ARTIFACTS_SUMMARY`) already emitted one, so a reader
  grepping `SUMMARY:` across the job log got six records and a gap.
- **Formula drift health** also has a hot-file size ratchet:
  `scripts/run_shell_tests.sh` runs `scripts/check_file_size_ratchet.sh`
  (tested in `scripts/test_check_file_size_ratchet.sh`) against
  `.github/file-size-ratchet.txt` after the shell suites (the
  [issue #1213](https://github.com/kubestellar/homebrew-tap/issues/1213)
  port of kubestellar-mcp #1800), so a PR that pushes a watched hot file
  past its recorded line-count ceiling fails `unit tests + drift check`
  in the same battery check the landing itself runs, and strict mode
  fails any over-800-line file whose row was deleted (the
  un-watch-by-deletion hole). The ratchet only tightens: a ceiling may
  be lowered any time, never raised without shrinking the file first.
  Its one known failure mode is a **seed race between two same-day
  landings** — the manifest is seeded from a base commit, a PR merged
  after that base but before the ratchet's own merge can grow a watched
  file past the seeded row, and every post-merge battery run on `main`
  then fails on a row no `main` commit ever satisfied (each PR green at
  its own head; only the combined `main` drifted). Confirmed live on
  the ratchet's first day ([#1224](https://github.com/kubestellar/homebrew-tap/issues/1224):
  #1216's rows seeded at `bf2f607` while #1223, merged 18 minutes
  earlier, had already grown both watched files past them; the same
  class fired for the count-drift gate on its first wired day,
  #970/#991). The remedy is a row reseed to the landed `main` size
  with a manifest-header provenance note — never a raise-without-shrink
  and never a row deletion (strict mode reddens the deletion). The
  runbook's "Immediate Triage" step 22 and the Known Recurring Failure
  Signatures row name the banner, the race's verify command and the
  remedy, and both documents' entries are held to the gate's wiring by
  `scripts/test_check_file_size_ratchet_doc_drift.py`, the same
  gate-family pin the count-drift and mode-env siblings carry, so a
  re-homed or renamed gate, or a doc that claims the ratchet where none
  runs, fails a test instead of leaving the docs misstating CI
  behaviour. The gate also emits its own bounded
  `FILE_SIZE_RATCHET_SUMMARY:` line
  (status/rows/failures/strict — no exporter, no external data flow) on
  every post-argument exit path via `scripts/lib_emit_summary.sh`, so
  the seed-race triage reads the row and failure counts (and whether
  the completeness arm ran) from a grep-able record instead of the
  free-text banner alone: before this, the gate was the one ratchet in
  `unit tests + drift check` with no structured record — every sibling
  gate in that job (`UNITTEST_SUMMARY`, `COVERAGE_GATE_SUMMARY`,
  `RUN_SHELL_TESTS_SUMMARY`, `SHELL_COVERAGE_SUMMARY`,
  `SHELL_FILE_FLOORS_SUMMARY`, `JSCPD_RATCHET_SUMMARY`,
  `VALIDATE_FORMULAE_SUMMARY`) already emitted one, and a
  ratchet-caused battery failure read in `RUN_SHELL_TESTS_SUMMARY` as
  `status:"fail"` with `fail:0`, indistinguishable from a suite
  failure without downloading the raw log.
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Check changelog fragments are folded" step:
  `scripts/assemble_changelog.py` (the #1003 fold consumer) now emits a
  bounded `CHANGELOG_FOLD_SUMMARY:` line
  (status/fragments/folded/check — no exporter, no external data flow)
  on every post-argument exit path via `scripts/lib_emit_summary.py`
  (the Python owner of the shared `'<PREFIX>: {json}'` contract, the
  same emitter `coverage_gate.py`, `check_formula_currency.py` and
  `repin_quickstart_tag.py` use from inside the same job), closing the
  #828/#1230 class one gate later
  ([#1277](https://github.com/kubestellar/homebrew-tap/issues/1277)):
  before this, the fold gate was the one gate in `unit tests + drift
  check` with no structured record, so a drift red (a PR landing
  fragments without folding them) read in the job log as ten green
  sibling records and one free-text `changelog drift: N unconsumed
  fragment(s)` stderr line - a responder opening the auto-filed
  `Workflow failure: Validate Formulae` tracker had to download the
  raw log to learn even how many fragments sat unconsumed. The
  `status` vocabulary is six members (`pass` the `--check` drift-free
  verdict and the `--dry-run` plan, `drift` the drift verdict, `clean`
  the empty-directory short-circuit, `fragment_error` and
  `no_changelog` the two refusals, `ok` the by-hand fold that wrote),
  `fragments` is the unconsumed-fragment count the drift verdict
  names, `folded` is the bullet count the fold path reports (`null`
  on the `--check` arms, which write nothing), and `check` is
  true/false for whether the CI `--check` mode ran. The usage-error
  exit-2 path (argparse's own refusal) carries no record, the same
  rule the file-size ratchet holds. The record's regression coverage
  lives in `scripts/test_assemble_changelog.py` (every exit arm pins
  the exact line) and
  `scripts/test_assemble_changelog_record_doc_drift.py` (both responder
  surfaces held to the emission in both directions, the wiring-family
  shape).
