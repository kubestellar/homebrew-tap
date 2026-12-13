## What changed

- `scripts/check_contributing_count_drift.py`: a new gate that fails
  when CONTRIBUTING.md's local-gates comment states a
  `scripts/test_*.py` or `scripts/test_*.sh` count that differs from
  the suites themselves. This repository's instance of the count-drift
  class accepted in kubestellar/console#25685 (option A; prior
  instances console#25653, this repo's #952): #954 corrected the count
  to 676 by hand on 2026-12-10, and five suites landed in the next two
  days without the doc, leaving it at 676 against a 732-test suite.
  The gate counts the way the doc's own sentence describes: the python
  number is what unittest discovery counts (importing each discovered
  module and counting every `test*` method of every `TestCase`
  subclass, inherited methods included - the burst-tracker suite's
  subclassing shape a static `def test_` grep undercounts by 25), and
  the shell number is what `run_shell_tests.sh` discovers (`test_*.sh`
  files minus the shared `test_lib.sh`).
- `scripts/test_check_contributing_count_drift.py`: the gate's
  regression suite (21 tests after the callable-only fix, red-first
  verified: with the comparison removed every mismatch case fails,
  and the pre-PR doc value 676 makes the gate exit 1). The mechanism
  cases run against synthetic repositories; the real-repo case
  enforces the gate in CI (validate-formulae.yml's unittest discovery
  runs it on every PR, on every push touching `scripts/test_*.py`,
  and on the daily schedule).
- `CONTRIBUTING.md`: the count corrected to 776 (the post-merge suite
  size: main's 755 plus this branch's own regression suite) and the
  local-gates comment now names the gate that keeps it honest.
- `.coveragerc` + `scripts/coverage_gate.py`: the new module joined
  the 100% coverage ratchet (both lists, in the same change, per the
  parity and membership gates).
