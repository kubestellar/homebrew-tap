# Session: guide lane, CONTRIBUTING test count (branch guide/contributing-test-count)

Filed kubestellar/homebrew-tap#952 and shipped this PR against it.

- CONTRIBUTING.md's local-gates comment said 577 Python tests; the
  suite runs 676 on main (verified via scripts/unittest_summary.sh,
  the same entry point the workflow step uses). Five test files
  landed since f9add36 (Dec 8) wrote the count.
- Fix: count updated to 676 with its as-of date and a pointer to the
  live tests_run in the UNITTEST_SUMMARY: line, so the number
  self-describes how to re-derive it.
- Docs-only change: no test, workflow, or script edit; the suite
  count is unchanged by this PR (no new tests). No drift suite pins
  CONTRIBUTING.md content (verified by grep), so no pin flips.
