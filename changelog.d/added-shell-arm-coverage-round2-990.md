## What changed

- Four shell test files gained one regression case per never-executed
  arm the kcov gate's merged report listed (issue #990, round 2):
  `test_shell_coverage_gate.sh` covers the `--kcov <value>` /
  `--kcov=<value>` parse arms (both spellings consume the flag's
  value; neither falls through to the unknown-argument arm) and the
  no-percent-field merged json exit-5 "could not parse percent_covered"
  path; `test_brew_test_installed.sh` covers the `brew list --formula`
  fallback when `INSTALLED_FORMULAE` is fully unset; `test_unittest_summary.sh`
  covers the `COVERAGE_SOURCE` discovery arm; `test_lib_emit_summary.sh`
  covers the zero-key step-table heading-only append.
- The shell coverage ratchet raised `SHELL_COVERAGE_MIN` 60 -> 80 in
  `.github/workflows/validate-formulae.yml` (issue #990's second
  half): the observed main floor is 82.36% (80.77 on Dec 8, 81.33 on
  Dec 11, 82.36 since), and 80 (not 82) leaves the observed
  run-to-run variance headroom while closing most of the 22-point
  gap. `scripts/shell_coverage_gate.sh`'s header comment, which cites
  the workflow's ratchet value, is updated in the same change.

## Why

The kcov gate's merged report on main showed five executable arms with
zero executions while their suites passed, so a regression in any of
them could not fail a test. One case per arm closes each window with
the file that already covers its siblings. All test-only changes; no
production edits.

The ratchet raise is the issue's second half: the gate's own header
says "Start at the observed baseline and ratchet up over time", and
the baseline sat 22 points below the observed floor — the gate could
not fail a change that dropped shell coverage by a fifth.
