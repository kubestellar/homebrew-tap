## SLOs (Service Level Objectives) - alert layer and workflow-lint gates

- **Alert-workflow health** (the alert workflow's own job-level
  `failure` mode) has a tested detector in the canary's script layer:
  the `alert-failure-count` and `alert-failure-body` modes of
  `scripts/workflow_failure_notify.sh` (regression-tested in
  `scripts/test_workflow_failure_notify_alert_failure.sh`). The
  canary's liveness count (`canary-run-count`) is conclusions-free by
  design - the alert's runs are overwhelmingly `skipped` (the `if:`
  gate rejects the vast majority of watched completions), so
  any-conclusion-counts is the only query that answers "did it run" -
  and that same property is blind to health: an alert workflow stuck
  failing reads `run_count=100` and the canary's own outcome record
  prints `status: "pass"` while every failure alert it owes the nine
  watched workflows is offline. This repository lived exactly that
  shape on 2026-09-15/16: a 12-run failure burst (runs
  34932285931..35148794218, every run dying at the `Open new issue`
  step, [#447](https://github.com/kubestellar/homebrew-tap/issues/447)'s
  missing-checkout defect) left zero trackers, because the alert's own
  filing step is the failure path; the `startup_failure` mode is
  unreachable by physics (a `workflow_run` arm never fires for a
  source run that failed at startup, and the alert cannot watch
  itself - the #708 self-listing loop), and the patrol scopes to
  `pull_request_target` `startup_failure` bursts only. The count mode
  asks the complementary question through the same Actions API: of the
  alert's runs in the same window the liveness query reads, how many
  concluded `failure` and how many `startup_failure`, each through the
  server-computed `total_count` with the conclusion selected
  server-side (`status=`), so no page ceiling can undercount either.
  It exits 0 whatever the counts (a non-zero count is the detected
  state; the alarm branch belongs to the calling step) and 1 on a dead
  or unparsable query, so an unmeasured window can never read as a
  healthy one. The body mode renders the RUNNING-but-FAILING alarm -
  never the never-runs wording `canary-body` carries, because the
  liveness step counted these runs and a trigger hunt is provably the
  wrong response. Verified live 2026-12-16: the alert holds 13
  historical failures and zero in any recent window, so the detector
  lands while the window is clean, before the next instance. The canary's health step counts the alert workflow's own failing
  runs: `alert-canary.yml`'s `Check the alert workflow's runs are
  succeeding` step (issue #1063's workflow half) runs the count mode
  beside the liveness step every canary run, exits 0 on a measured
  clean window and alarms (exit 1, deduplicating onto the same
  `Workflow failure: Open Issue on Scheduled Workflow Failure`
  tracker title the liveness alarm files) on any in-window `failure`
  or `startup_failure`; a dead query writes `alert_failure_status=
  query_error` to its outputs before exiting 1, so an unmeasured
  window can never read as a healthy one. The both-directions wiring
  doc-drift suite `scripts/test_alert_failure_wiring_doc_drift.py`
  held this entry to the unwired state until the wiring landed and
  now holds the live-coverage wording. The by-hand form still works
  from any checkout between canary runs:
  `REPOSITORY=kubestellar/homebrew-tap ALERT_FILE=scheduled-workflow-failure-issue.yml scripts/workflow_failure_notify.sh alert-failure-count`.
  The health window's record legs (`alert_failure_status`,
  `alert_failure_count`, `alert_failure_startup_count` and
  `alert_failure_action`, the #1019 family's alert-health member) have
  landed script-side: the `canary-summary` mode reads them, guards
  them (fail-fast vocabulary, non-negative-integer counts,
  status/count and status/action coherence) and emits them between the
  weekly and stuck legs. Both halves have landed: the summary step's
  `env:` binds all four legs from the health step's `$GITHUB_OUTPUT`
  on every exit path, so every wired canary run carries the health
  window's measured state in the one grep-able record line (held to
  the wired state in both directions by
  `scripts/test_canary_summary_alert_failure_wiring_doc_drift.py`,
  whose `ALERT_FAILURE_LEGS_WIRED` constant flipped in the same
  change that landed the bindings).
- **Alert-dispatch health** (the alert layer's dispatch workflow
  itself) has the matching structured-summary record, script-side:
  `scripts/alert_issue_summary.sh` (issue
  [#1113](https://github.com/kubestellar/homebrew-tap/issues/1113),
  the console-marketplace #1428 class's tap instance, regression-
  tested in `scripts/test_alert_issue_summary.sh`) emits one bounded
  `ALERT_ISSUE_SUMMARY:` line (status/job/action/watched_count — no
  exporter, no external data flow) via
  `scripts/lib_emit_summary.sh`, the bash owner of the shared
  `'<PREFIX>: {json}'` contract. The `action` leg is the record's
  reason to exist: the dispatch job already delegates its whole
  filing decision to the tested `file-alarm` mode, whose write-ahead
  `action=comment|issue` line (#1028's rule) the step captures into a
  shell variable and never republishes — so on a firing run (verified
  live 2026-12-18 on run 49088667281, which commented on tracker
  #1001: zero `SUMMARY: {` lines in the whole run log) the one
  observable that says what the run did dies in the step log. The
  record also names the checked-nothing class: the workflow's
  lifetime runs are overwhelmingly `skipped` (the newest 600 all are
  — the `if:` gate correctly rejects green watched completions), and
  a skipped run produces zero log lines, so "the alert saw a green
  run and correctly did nothing" and "the gate drifted so far it
  admits nothing" read identically from the Actions tab. The
  `action` leg's absent word is the literal `unknown` — never `none`
  — so a gated-out job and a measured did-nothing stay
  distinguishable; `watched_count` is derived at run time from the
  workflow's own `on.workflow_run.workflows:` watch list (never a
  pasted constant, the #810 lesson). **The record is live**: the
  `alert-issue-summary` job of
  `scheduled-workflow-failure-issue.yml` (a `needs: [open-issue]` +
  `if: always()` sibling job — moved out of the `open-issue` job by
  [#1124](https://github.com/kubestellar/homebrew-tap/issues/1124),
  because a step-level `if: always()` cannot cross a job-level gate
  and every green watched completion skipped the whole job, leaving
  zero log lines — binding `JOB_STATUS` from
  `needs.open-issue.result`, `JOB_NAME=alert-issue`, and
  `ALERT_ISSUE_ACTION` from the `open-issue` job's re-published
  `alert_issue_action` output, the same #1019-family re-prefix every
  canary detector step applies) invokes the script on every
  workflow_run completion, so a firing, failing or
  correctly-gated-out run each leaves one grep-able record line
  behind. `scripts/test_alert_issue_summary_wiring_doc_drift.py`
  holds this entry to the wired state in both directions: a change
  that unwires the step must restore the pending sentence in the
  same change.
- **Failure-signal drift health** has a derivation gate for the
  alerting layer's coverage lists:
  `scripts/test_scheduled_workflow_failure_signal_drift.py` (issue #932,
  the tap instance of the class ruled on in
  kubestellar/console-marketplace#1200) derives the scheduled-workflow
  set from the workflow tree (a top-level `schedule:` block under
  `on:`) and checks all three hand-maintained failure-signal lists
  against it, both directions: the alert workflow's
  `on.workflow_run.workflows:` watch list (every scheduled workflow
  watched; every watched name a real workflow), the invariants suite's
  `EXPECTED_WATCHED_WORKFLOWS` set (equal to the derived set, so list
  and copy cannot drift together), and this document's alert-watch
  paragraph plus the runbook's When-to-Use trigger bullets (every
  watched name enumerated; the "all nine watched workflows" count
  claim matching the tree). It landed warning-only per the owner
  ruling on that proposal ("do it, as a warning-only gate first (one
  release), then enforce") and flipped to enforcing on 2026-12-10,
  after the gate survived a green release window (the scheduled
  07:48 UTC run and the 08:31 UTC main-push run both green): a
  mismatch now fails the suite. The `WARNING_ONLY = False` constant
  in the suite records the completed enforcement step. **One
  PR-surface caveat** ([#939](https://github.com/kubestellar/homebrew-tap/issues/939)):
  the gate's verdict is produced only by `validate-formulae.yml`'s
  unit-test job, whose dorny `detect-changes` filter carries no
  `.github/workflows/**` entry, so a workflow-file-only PR — the
  instance-five shape — skips that job and merges without seeing the
  verdict; the gate reaches such changes only on the daily scheduled
  run and the post-merge push. The #939 fix is to run this suite from
  `actionlint.yml`'s `workflow-paths` job (the job that always runs
  on workflow-file PRs), and the suite derives its caveat from both
  surfaces, so the wiring PR that lands the step must drop this
  caveat in the same change. Treat a
  `scheduled-workflow failure-signal drift gate` failure as instance
  five of the #441/#551/#620/#926 class: add the missing display name
  to the watch list and the lockstep edits the invariants suite and
  this paragraph pin.
- **Workflow-lint health** has the matching structured-summary record for
  the third `actionlint.yml` job: the `workflow-paths` job ("path filters
  cover invoked files", the gate added in #793) already ran
  `scripts/actionlint_summary.sh`, but the script's count table predated
  the job, so its `ACTIONLINT_SUMMARY:` line reported a literal
  `file_count:0` on every run since the job was added. The script now
  counts the workflow files that job's gate iterates, so its record
  matches the `actionlint`/`shellcheck` jobs' records (status/job/counts
  only — no exporter, no external data flow). Applied in
  [#811](https://github.com/kubestellar/homebrew-tap/pull/811), closing
  [#810](https://github.com/kubestellar/homebrew-tap/issues/810).
- **Workflow-lint health** also has a gate for GitHub's 360-minute default
  job timeout: the `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_timeouts.py` (tested in
  `scripts/test_check_workflow_timeouts.py`) as a sibling of its
  path-filter gate, so a normal job added without a `timeout-minutes:` cap
  fails the `path filters cover invoked files` check with a
  `workflow job-timeout gate: FAIL` banner instead of silently inheriting
  the 360-minute default (the gap tracked in
  [#806](https://github.com/kubestellar/homebrew-tap/issues/806), after
  #788/#789 had to cap `codeql.yml` and `pr-verifier.yml` by hand when a
  hung job billed a runner for six hours). Reusable-workflow callers
  are exempt by construction (GitHub rejects the key on a calling job),
  so their caps live in the reusable workflows themselves
  (`kubestellar/infra` for this tap, per #806's design). The gate
  and its wiring landed in
  [#807](https://github.com/kubestellar/homebrew-tap/pull/807) and
  [#812](https://github.com/kubestellar/homebrew-tap/pull/812). The
  runbook's "Immediate Triage" step 8 names the banner and the remedy,
  and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_timeouts_doc_drift.py`, the gate-family
  pin the action-pin and push-concurrency siblings now share.
- **Workflow-lint health** also has a gate for mistyped action pins: the
  `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_action_pins.py` (tested in
  `scripts/test_check_workflow_action_pins.py`) as a sibling of its
  path-filter and job-timeout gates, so an action pinned to two
  different commit SHAs across this repository's workflows fails the
  `path filters cover invoked files` check with a
  `workflow action-pin gate: FAIL` banner instead of reaching a
  scheduled run on `main` (the gap tracked in
  [#842](https://github.com/kubestellar/homebrew-tap/issues/842), where
  one hex digit of an `actions/checkout` pin in
  `startup-failure-patrol.yml` was mistyped and the patrol's own run
  failed `startup_failure` with an un-actionable `Unable to resolve
  action` error before its first step: a typo class actionlint cannot
  see, since a 40-hex-digit string is a syntactically valid ref). The
  gate aggregates every `uses:` SHA pin per action across all workflow
  files and fails on any disagreement; floating tags remain
  Scorecard's concern, not this gate's. The runbook's "Immediate
  Triage" step 9 names the banner and the remedy, and both documents'
  entries are held to the wiring by
  `scripts/test_check_workflow_action_pins_doc_drift.py` (the
  gate-family pin the job-timeout gate established), so a re-homed or
  renamed gate fails a test instead of leaving the docs misstating CI
  behaviour.
- **Workflow-lint health** also has a gate for push-burst run waste: the
  `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_concurrency.py` (tested in
  `scripts/test_check_workflow_concurrency.py`) as a sibling of its
  path-filter, job-timeout and action-pin gates, so a workflow
  triggered by `push` that omits a top-level `concurrency:` group or
  its `cancel-in-progress: true` fails the
  `path filters cover invoked files` check with a
  `workflow push-concurrency gate: FAIL` banner instead of silently
  running duplicate analyses on heads a later commit supersedes (the
  gap tracked and closed by
  [#869](https://github.com/kubestellar/homebrew-tap/issues/869),
  which landed with the script half in
  [#870](https://github.com/kubestellar/homebrew-tap/pull/870):
  `scorecard.yml` was the last bare push-triggered workflow, and
  goreleaserbot's per-formula push bursts — one commit per formula,
  seconds apart — produced seven overlapping Scorecard pairs in 30
  push runs). Scope is `push` only: a `pull_request`-triggered
  workflow keyed on `github.ref` sees one ref per branch, where a
  cancel-in-progress group buys nothing. The script half landed in
  [#870](https://github.com/kubestellar/homebrew-tap/pull/870) and the
  wiring landed with the `scorecard.yml` group it made green. The
  runbook's "Immediate Triage" step 10 names the banner and the
  remedy, and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_concurrency_doc_drift.py` (the same
  gate-family pin `scripts/test_check_workflow_timeouts_doc_drift.py`
  established), so a re-homed or renamed gate fails a test instead of
  leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a parity gate for the two copies of
  each PR-relevant path list: `brew-ci.yml` and `validate-formulae.yml`
  each carry the same list twice — the `on.push.paths` filter that
  decides whether a push to `main` re-runs the workflow, and the
  `dorny/paths-filter` `filters: |` block whose `any` output the
  `detect-changes` job uses to decide whether the main job runs on a
  `pull_request`. Nothing kept the two hand-synced copies equal: the
  drift already fired twice (#722 grew `push.paths` without the dorny
  list, and #731 filed the same two entries for the dorny half), and a
  third one-sided edit would again let a PR that touches only a
  brew-relevant helper skip `brew audit + install smoke test` on its
  own PR. `scripts/check_workflow_paths.py --pr-filter-parity` (same
  module as the path-filter gate, tested in
  `scripts/test_check_workflow_paths.py`) fails with a
  `workflow PR-filter parity gate: FAIL` banner while the two lists in
  one workflow disagree, naming each side's extra entries. The mode
  is live CI coverage: the `workflow-paths` job of `actionlint.yml`
  runs `scripts/check_workflow_paths.py --pr-filter-parity` (banner:
  `workflow PR-filter parity gate: FAIL`), whose own `paths:` filter
  covers `.github/workflows/**`, so a workflow-file-only PR — the
  exact PR shape that produces the drift — runs it on its own PR.
  `validate-formulae.yml`'s unit-test arm still runs the mode where
  its dorny filter matches, and the mode can be reproduced locally
  with `python3 scripts/check_workflow_paths.py --pr-filter-parity`.
  The wiring landed in
  [#883](https://github.com/kubestellar/homebrew-tap/pull/883) per
  the spec folded into the then-open
  [#869](https://github.com/kubestellar/homebrew-tap/issues/869),
  which closed as complete when #870 merged (the script half and the
  folded spec landed in
  [#866](https://github.com/kubestellar/homebrew-tap/pull/866) and
  [#851](https://github.com/kubestellar/homebrew-tap/issues/851));
  #869 is the closed record of the wiring, not an open tracker.
  The docs' wording is pinned in both directions by
  `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`,
  the same discipline the weekly-stale and patrol-liveness entries
  follow, so this clause tracks the wiring state.
- **Workflow-lint health** also has a count-drift gate:
  `scripts/check_contributing_count_drift.py` (tested in
  `scripts/test_check_contributing_count_drift.py`) fails with a
  `contributing-count-drift:` banner when CONTRIBUTING.md's
  local-gates suite counts no longer equal the suites themselves
  (the tap instance of the class accepted as
  [console#25685](https://github.com/kubestellar/console/issues/25685)
  option A; filed here as
  [#969](https://github.com/kubestellar/homebrew-tap/issues/969),
  where 676 claimed vs 732 actual had stood for two days). The gate
  recomputes each count the way the doc's own sentence describes it
  (unittest's discover-and-count for `scripts/test_*.py`,
  `run_shell_tests.sh` discovery for `scripts/test_*.sh`), so a PR
  that adds a test file without touching CONTRIBUTING.md fails its
  own CI run instead of drifting until the next manual recount;
  both directions fail (a doc that overstates and one that
  understates). The gate's script half landed in
  [#970](https://github.com/kubestellar/homebrew-tap/pull/970) and
  the workflow half — the `workflow-paths` job of `actionlint.yml`
  running it as a sibling of its five earlier gates, with
  `CONTRIBUTING.md` added to that workflow's path filters — landed
  in [#997](https://github.com/kubestellar/homebrew-tap/pull/997),
  after which the gate fired on `main` within the hour on the
  #970/#991 merge race (tracker
  [#995](https://github.com/kubestellar/homebrew-tap/issues/995):
  both PRs green at their own heads, only the combined `main`
  carried a stale count). The runbook's "Immediate Triage" step 12
  names the banner and the remedy, and both documents' entries are
  held to the wiring by
  `scripts/test_check_contributing_count_drift_doc_drift.py` (the
  gate-family pin the timeout gate established), so a re-homed or
  renamed gate fails a test instead of leaving the docs misstating
  CI behaviour.
- **Workflow-lint health** also has a mode-env gate:
  `scripts/check_workflow_mode_env.py` (tested in
  `scripts/test_check_workflow_mode_env.py`) fails with a
  `workflow mode-env gate: FAIL` banner when a workflow step invokes
  a mode of `workflow_failure_notify.sh` or
  `startup_failure_patrol.sh` whose `require` list names an env var
  the step neither binds in its `env:` block nor exports in its run
  block, and that is not in the runner's default env, so the mode
  would refuse at run time ("missing required env var") on the
  branch that reaches it — the class that fired twice in production
  and was found only by reddened scheduled runs after merge
  ([#982](https://github.com/kubestellar/homebrew-tap/issues/982)'s
  credential-less re-query,
  [#983](https://github.com/kubestellar/homebrew-tap/issues/983)'s
  never-exported `WEEKLY_FILE`). The gate extracts each mode's
  `require` list from the scripts and the step's supplied set from
  three sources (`env:` block keys, run-block `export` names, and
  the runner's documented default env — the set review added when
  the gate's first cut flagged the canary's two liveness steps for
  `GITHUB_SERVER_URL`/`GITHUB_RUN_ID`, which the runner sets on
  every step). The gate's script half landed in
  [#991](https://github.com/kubestellar/homebrew-tap/pull/991) and
  the workflow half — the `workflow-paths` job of `actionlint.yml`
  running it as a sibling of its six earlier gates — landed in
  [#1008](https://github.com/kubestellar/homebrew-tap/pull/1008).
  The runbook's "Immediate Triage" step 13 names the banner and the
  remedy, and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_mode_env_doc_drift.py` (the same
  gate-family pin), so a re-homed or renamed gate fails a test
  instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a download-digest gate:
  `scripts/check_workflow_download_digests.py` (tested in
  `scripts/test_check_workflow_download_digests.py`) fails with a
  `workflow download-digest gate: FAIL` banner when a workflow step
  fetches a release asset or installer script at run time and executes
  it without verifying a digest in the same step — the class #527
  filed (mutable tag plus no integrity check on the actionlint
  bootstrap), #528 half-fixed by pinning the installer *script* URL
  while explicitly deferring the digest check, and #1009's ruling
  (option A) closed with both the site pin (the actionlint bootstrap
  now fetches the tarball directly and checks `${ACTIONLINT_SHA256}`
  through `sha256sum -c`) and this standing check, because the class
  had already propagated into two sibling repos through porting — the
  propagation shape per-site fixes fail to stop. The gate's script
  half, its site pin and its workflow wiring landed together in the
  #1009 change. The runbook's "Immediate Triage" step 14 names the
  banner and the remedy, and both documents' entries are held to the
  wiring by `scripts/test_check_workflow_download_digests_doc_drift.py`
  (the same gate-family pin), so a re-homed or renamed gate fails a
  test instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a step-output gate:
  `scripts/check_workflow_step_outputs.py` (tested in
  `scripts/test_check_workflow_step_outputs.py`) fails with a
  `workflow step-output gate: FAIL` banner when a workflow step reads
  a `steps.<id>.outputs.<key>` expression whose key no step of that
  workflow writes to `$GITHUB_OUTPUT` (or whose id no step declares) -
  the class the live instance carried on `main` until #1034's fix:
  `alert-canary.yml`'s summary step had bound `RUN_COUNT` from
  `steps.alert-liveness.outputs.run_count` since the #971 wiring
  (2026-12-11), the alert-liveness step had never written a
  `run_count` output, and the binding's `|| 'unknown'` fallback fired
  on every canary run since - verified on the Dec-14 06:59 UTC run's
  env group (`RUN_COUNT: unknown`) while the record's `run_count`
  read its value only because the step re-queried the Actions API,
  a second authenticated query per run that existed to paper over
  the dead hand-off. The gate reads the three write shapes the tree
  carries (single-line `echo "key=..."`, the multi-line
  `{ ... } >> "$GITHUB_OUTPUT"` tally block, and the passthrough of a
  captured mode stdout, credited through the mode's own emitted-key
  lines) and the two read shapes (`env:` bindings and `if:`/`run:`
  expressions), from executed lines only. The gate runs in
  `actionlint.yml`'s `workflow-paths` job (the "Check step-output
  reads resolve to real writes" step, beside the mode-env gate that
  covers the env half of the same hand-off), and its real-repo test
  also runs through the daily `validate-formulae` unittest discovery
  ([issue #1034](https://github.com/kubestellar/homebrew-tap/issues/1034)
  landed both halves: the gate itself in PR #1035, the wiring and the
  one-line `run_count` write in its follow-up). The runbook's
  "Immediate Triage" step 15 names the banner
  and the remedy, and both documents' entries are held to the wiring
  by `scripts/test_check_workflow_step_outputs_doc_drift.py`, so a
  re-homed or renamed gate, a doc that claims the unwired gate as
  live CI coverage, or a wiring PR that forgets the doc flip fails a
  test instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a mode-arm lockstep gate:
  `scripts/check_mode_arm_lockstep.py` (tested in
  `scripts/test_check_mode_arm_lockstep.py`) fails with a
  `mode-arm lockstep: FAIL` banner when either dispatch script's
  unknown-mode error string and its `case "$mode"` arm set differ in
  either direction - a new arm whose name is missing from the
  `*)` arm's expected list (a caller passing it gets an error
  message that denies the mode exists), or a stale name for a
  removed arm - the class issue
  [#1042](https://github.com/kubestellar/homebrew-tap/issues/1042)
  filed after finding the suites spot-check the error string by
  name (3 of 11 names in the notify suites, 1 of 5 in the patrol
  suite) and nothing derives the lockstep, the same derivation gap
  the parked
  [console-marketplace#1379](https://github.com/kubestellar/console-marketplace/issues/1379)
  proposal names for the patrol family. The gate's arm parser is the
  nested-case-aware walk `check_workflow_mode_env.py` established,
  reduced to arm names. The gate runs in
  `actionlint.yml`'s `workflow-paths` job, in the step named
  "Check dispatch mode arms match the error strings" beside the
  mode-env and step-output gates (wired in the gate's own issue
  [#1042](https://github.com/kubestellar/homebrew-tap/issues/1042)),
  and its real-repo test
  `scripts/test_check_mode_arm_lockstep.py` runs in the daily
  `validate-formulae` unittest discovery beside it. The runbook's
  "Immediate Triage" step 16 names the banner and the remedy, and
  both documents' entries are held
  to the wiring by
  `scripts/test_check_mode_arm_lockstep_doc_drift.py` (the same
  gate-family pin), so a re-homed or renamed gate, a doc that
  claims the unwired gate as live CI coverage, or a wiring PR that
  forgets the doc flip fails a test instead of leaving the docs
  misstating CI behaviour.
