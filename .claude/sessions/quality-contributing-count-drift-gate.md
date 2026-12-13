# Session: quality lane, CONTRIBUTING count-drift gate (branch quality/contributing-count-gate)

Filed kubestellar/homebrew-tap#969 and shipped this PR against it.
This is the tap-side adoption of the count-drift gate accepted in
kubestellar/console#25685 (option A), which lists this repository in
its ruling scope (#952 was the class's second instance).

- Measured drift: CONTRIBUTING.md said 676 tests (the 2026-12-10 count
  #954 wrote); scripts/unittest_summary.sh reports 732 on main. Five
  suites landed in the two days after the correction without a doc
  touch (#963's scheduled-signal drift, #958's audit-summary wiring
  suite, #959/#960's patrol-cutoff suites, #955's owner-ruling suites).
- Gate: scripts/check_contributing_count_drift.py recomputes both
  counts the way the doc's sentence describes them. The python count
  imports each discovered test module and counts every test* method of
  every TestCase subclass (inherited methods included; the
  burst-tracker suite's subclasses re-run their base class's tests, so
  a static def-test grep undercounts by 25 - verified 732 both ways
  before this PR). The shell count is run_shell_tests.sh's discovery
  total (test_*.sh minus test_lib.sh). Red-first verified: the
  pre-PR doc value 676 makes the gate exit 1.
- Wiring available to this lane: the regression suite's real-repo
  test, discovered by validate-formulae.yml's unittest step (every PR,
  every push touching scripts/test_*.py, and the daily schedule). A
  `run:` step in actionlint.yml's workflow-paths job would also cover
  main-side CONTRIBUTING-only pushes immediately, but that edit lives
  under .github/workflows/ and this lane's token cannot push workflow
  files; filed separately with the exact step text for a
  workflows-capable lane.
- Ratchet: module added to .coveragerc and coverage_gate.py's
  --include default (same change, per the parity gate), measured 100%
  (68 stmts / 24 branches) on the first run.
- Count after this PR: 752 (the suite's own 20 tests are counted too,
  by the same derivation - the doc says the suite's number, and the
  gate holds it there).

- 2026-12-12 (scanner, review-fix attempt 1/6): main's #979
  hand-corrected the same CONTRIBUTING.md count lines this gate pins
  (676 -> 755, dated 2026-12-12), leaving the PR CONFLICTING. Resolved
  by merging origin/main (da92a05) into the branch and keeping this
  branch's gate-naming sentence with the post-merge total: 776 =
  main's 755 + this suite's 21 tests. The gate itself verified the
  resolution: check_contributing_count_drift.py exits 0, the full
  discovery run is 776 OK (5 skips), run_shell_tests.sh 36/36,
  coverage 100%, jscpd 0 over baseline 0.
