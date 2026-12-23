# Session: quality lane, repin ratchet + membership widening (branch quality/repin-ratchet-1188)

Filed kubestellar/homebrew-tap#1188 and shipped this PR against it.

- Measured state: scripts/repin_quickstart_tag.py (#1181, issue #1179's
  repair half) is 100% line+branch covered by its own suite yet was on
  neither ratchet list (.coveragerc's 26-entry [run] include nor
  coverage_gate.py's --include default). #1181's diff never touched
  either list - the #510/#518/#814 three-misses class that #816's
  mandatory-membership gate exists for, except the gate's two duty
  sources are both structurally blind to the module shape: no workflow
  invokes it (hand-run runbook tool), and its suite imports it under a
  non-lib_ name the #880 discovery scan skips.
- Fix half 1 (the mechanical #1131 precedent): module added to both
  lists + the two test_coverage_gate.py include-default expectations
  + the membership-reason comment in .coveragerc. Gate stays green on
  landing: measured 100% (77 stmts / 24 branches), TOTAL 2177 -> 2254
  stmts.
- Fix half 2 (the class): _discovery_imported_libs widened to
  _discovery_imported_modules - every non-test scripts/*.py a
  discovered suite imports is now a duty, prefix or not;
  scripts/__init__.py filtered (stays a workflow-named duty via its
  paths-filter entry, so the stale-exclusion test still holds).
  Verified on main before editing: widening collects 27 modules and
  makes exactly one new duty (repin_quickstart_tag.py); nothing else
  reddens.
- Red-first: git stash of only .coveragerc while keeping the widened
  gate makes test_every_production_module_is_ratcheted fail naming
  scripts/repin_quickstart_tag.py (a duty via
  scripts/test_repin_quickstart_tag.py). New mechanism test
  test_non_lib_helper_imported_by_suite_is_collected fails against
  the old lib_-scoped scan by construction.
- Full battery on branch: 1282 Python tests OK (skipped=16;
  CONTRIBUTING count updated 1280 -> 1282, the count-drift gate's own
  contract, verified red before the update), 42/42 shell tests,
  coverage gate 100% x 27 modules, jscpd 0 over baseline 0,
  workflow-paths and PR-filter-parity gates OK, changelog fragment
  folded.
- No workflow edits needed: both halves run inside the existing
  `unit tests + drift check` job via unittest discovery.

## Review-fix pass 1 (attempt 1/6, 2026-12-23)

Review findings addressed on the PR branch after #1185 landed on main
over the PR's original base (7c71a0a), reddening tide with a
CHANGELOG.md + CONTRIBUTING.md conflict:

- Rebased the branch onto main's cee29ef (#1185) keeping both sides of
  each conflict: the Fixed section now carries #1185's three entries
  followed by this PR's entry, and CONTRIBUTING.md's suite-count line
  reads 1290 (main's 1288 after #1185 plus this PR's 2 new
  membership-mechanism tests). A naive resolution taking the PR side
  would have redden check_contributing_count_drift.py ("says 1282,
  suite holds 1290"), reproduced before resolving.
- _duty_set's docstring no longer describes the widened discovery
  source by its old #880 shape ("discovery-imported ``lib_`` helpers");
  it now names _discovery_imported_modules' actual contract (every
  non-test scripts/*.py a discovered suite imports, prefix or not,
  #880 widened by #1188), matching the module docstring and the
  renamed function's own docstring.
- Post-rebase verification on the merged tree: 1290 Python tests OK
  (skipped=16; UNITTEST_SUMMARY tests_run 1290), count-drift gate OK,
  coverage ratchet 100% x 27 modules (TOTAL 2293 stmts / 892 branches),
  coverage_gate's own suite (32 tests) and test_repin_quickstart_tag
  (27 tests) OK, 42/42 shell tests, canary-summary-legs gate OK,
  workflow-paths gate OK, jscpd 0 over baseline 0, validate_formulae
  OK, changelog fold check OK. shellcheck/actionlint not installed in
  this sandbox (left to the Validate Formulae CI run on the new head).
- Pushed as 37c6762d8a (force-with-lease over 5cc40faab4) so the PR's
  Validate Formulae run executes at the rebased head.
