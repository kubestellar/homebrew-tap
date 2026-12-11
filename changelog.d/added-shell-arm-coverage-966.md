## What changed

- `scripts/test_verify_release_artifacts.sh` gained two regression
  cases: a `--list` run with a working parser (asserting exit 0 and
  the exact `name<TAB>url<TAB>sha<TAB>bin` line the fuzz workflow's
  list-triples step greps - previously the only `--list` case in the
  suite paired the flag with a failing parser, so the print path
  never executed under coverage) and an unknown-argument case
  (asserting exit 2 and the diagnostic).
- `scripts/test_formula_fuzz.sh` gained a missing-metadata fixture
  (Formula subclass + install method, no desc/homepage/url) asserting
  exit 1 and the `Missing metadata in` log - the only structure guard
  that had no case.
- `scripts/test_run_shell_tests.sh` gained a nonexistent-search-dir
  case asserting exit 1, the explicit diagnostic and the error-status
  `RUN_SHELL_TESTS_SUMMARY:` line.

All four arms were reported as never-executed by the kcov shell
coverage gate's merged report while the suite passed; each new case
was red-first verified by breaking its arm and confirming the
assertion fails.
