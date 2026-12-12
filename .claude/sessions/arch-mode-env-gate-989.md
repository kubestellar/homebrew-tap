# Session notes — arch/mode-env-gate-989 (PR #991)

- 2026-12-12 (scanner, review-fix attempt 1/6): review's high finding was
  correct — step_supplies returned only env-block keys and export names, so
  the gate flagged alert-canary.yml's two liveness steps (4 violations) for
  GITHUB_SERVER_URL/GITHUB_RUN_ID, which the GitHub Actions runner sets on
  every step; the "canary reddens and files nothing" flagship incident was a
  non-incident. Fix: added RUNNER_DEFAULT_ENV (frozen tuple of the runner's
  every-event default vars; GITHUB_HEAD_REF/BASE_REF/RUNNER_DEBUG excluded
  as event-shaped) as always-supplied in step_supplies; gate now reports
  zero on the real tree. RepoTests rewritten both directions: real tree
  clean; same tree with the set emptied reports exactly the four; a copy
  with the weekly loop's WEEKLY_FILE export deleted reddens (#983 shape);
  main() FAIL path pinned on that copy (OK path on the real tree).
- Medium (latent): made the arm close depth-aware (nested case open/close
  counting, `;;` only closes at depth 0, clamp not guard so coverage stays
  100%); added two pinning cases (own-line `;;` and the real tree's inline
  `;;` shape); extraction re-diffed equal to the 15 modes' ground truth.
- Medium (narrative): corrected the changelog, gate docstring, suite
  preamble and .coveragerc membership comment — class now stands on #982
  and #983, the liveness instance is described as same-shape-but-never-
  refuses, and the "two-line fix for the live instance" note is dropped.
- Low (style): deleted the two dead first writes (demo.yml overwrite in
  test_main_ok_path_prints_ok, unused _step(...) in
  test_env_block_keys_are_collected); the now-unused _step helper was
  removed with them. Suite grew 18 → 24 cases; full repo suite 769 green,
  36/36 shell tests, coverage gate 100% on all modules, jscpd 0 clones.
