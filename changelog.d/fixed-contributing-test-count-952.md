## What changed

- `CONTRIBUTING.md`: the "unit tests + drift check" comment in the
  Scripts and workflow gates section said the Python suite runs 577
  tests; it runs 676 on main (five test files landed since the count
  was written on 2026-12-08). The count is updated and now states
  its as-of date plus the way to get the live number (the
  `UNITTEST_SUMMARY:` line `scripts/unittest_summary.sh` prints), so
  the next drift is visible to whoever edits it.

## Why

The count was written as part of the local-gates documentation
(#910) and was accurate then, but nothing binds it to the suite, so
every landed test file silently widens the gap - 99 tests of drift
in two days. The neighboring shell-test count ("36 tests") is still
correct, which makes the stale Python count more misleading: a
reader trusting the pair assumes both are current. A contributor
sizing the suite before a change (the exact reader this section
serves) is misinformed about scope.
