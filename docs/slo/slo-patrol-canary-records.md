## SLOs (Service Level Objectives) - patrol and canary records

- **Burst-patrol health** has the matching structured-summary record
  for the patrol itself: `scripts/startup_failure_patrol.sh` (tested in
  `scripts/test_startup_failure_patrol.patrol-summary.sh`) gained a
  `patrol-summary`
  mode that emits a bounded `PATROL_SUMMARY:` line
  (status/run_count/lookback_hours/action — no exporter, no external
  data flow) via `scripts/lib_emit_summary.sh`, the bash owner of the
  shared `'<PREFIX>: {json}'` contract, and
  `.github/workflows/startup-failure-patrol.yml` invokes it from its
  final `if: always()` step (#839), so the record appears on every exit
  path and its `action` field can report what the workflow actually did
  (filed an issue, commented, or neither). The record distinguishes a
  clean window (`pass`,
  count 0) from a detected burst (`burst`, the detected count and
  whether an issue was filed or commented on) from a failed query
  (`query_error`, run_count `unknown` — never a clean zero — and
  exit 1), so a green patrol run leaves a grep-able outcome behind and
  a dead query cannot read as a clean window; the `PATROL_STATUS`
  expression keys on the list step's outcome rather than its count for
  exactly that reason. The record's trailing **run-wide `action` leg
  is guarded** (issue
  [#1031](https://github.com/kubestellar/homebrew-tap/issues/1031),
  the same record-contract class every sibling closed for its own
  record - console #25766, docs #7932, console-kb #4197/#4238,
  kubestellar-mcp #1595, console-marketplace #1335, and this
  repository's own canary record for its two action legs, #1020 and
  #1028): the `PATROL_ACTION` env was read but never validated, so a
  typo'd binding emitted verbatim at exit 0 as a plausible-looking
  value, and the crossed pairs the workflow's own step gating can
  never produce (`burst` with `none` - a run that filed a tracker
  reading as an idle run in the one grep-able line - or `pass` with a
  filing word) emitted the same way. The mode now carries a fail-fast
  vocabulary guard (`PATROL_ACTION_VOCABULARY`, the six-member set
  the env contract documents: `none`/`issue`/`comment`/
  `clean_window`/`skipped`/`unknown`) plus status/action coherence
  keyed on the burst arm's step gating (a `pass` window pairs
  `none`/`clean_window`/`unknown`, a `burst` window pairs
  `issue`/`comment`/`unknown` - never `none`, the invisible-filing
  shape - and a `query_error` pairs `unknown`/`skipped`), so an
  out-of-vocabulary or crossed binding exits 1 before any record is
  emitted. The absent binding stays the literal `unknown` on every
  status (the one-sided rule, so a by-hand run that binds no
  `PATROL_ACTION` is unmeasured, not refused), and every pair the
  workflow's `PATROL_ACTION` expression can actually produce still
  emits unchanged. The patrol is the only detector for the
  `pull_request_target` `startup_failure` burst class (the gap entry
  below records why no `workflow_run` arm can serve), so its own
  outcome record closes the same every-sibling-emits-one gap the
  fuzz/brew-ci/unittest/jscpd records closed for their steps. The
  `list-runs` and `patrol-body` modes stay stdout-only unchanged (the
  workflow captures the former in a command substitution and greps it
  for the run count; the latter's stdout becomes the issue body).
  The `run_count` the record carries is the count of runs the list
  walk actually collected, and that walk can no longer report a
  ceiling as a window: its 10-page cap used to end a 1000+-raw-run
  window with exit 0 and no marker (the #846 page-ceiling class one
  tier up), so the record would have carried the cap as if it were
  the window; the walk now cross-checks the API's server-computed
  `total_count` for the same window (the same field the canary's
  `canary-run-count` reads) and exits 1 on a capped window it could
  not cover — which surfaces as `query_error`/run_count `unknown`
  in the record through the list step's failed outcome, not as a
  burst with a silently short count.
  The list walk's window is anchored on the shared `now` clock (the
  documented `NOW` override, the same bound discipline
  `event-caller-failure-count` and `stranded-check-count` carry -
  tracker [#1232](https://github.com/kubestellar/homebrew-tap/issues/1232)):
  the pre-#1232 mode computed its lower bound from the raw wall
  clock, so the regression suite's dated fixtures needed the wall
  clock to stay inside their asserted windows, and the 2026-12-26
  07:47 UTC scheduled run reddened the battery on a window the
  commit history never touched (a fixture time bomb: the failing
  case's own comment had bounded its freshness "for runs up to
  2026-12-26"). The window is now `now` minus `LOOKBACK_HOURS`, the
  suite pins `NOW` per fixture day, and an anchoring regression case
  (a pinned past clock with a narrow window) fails any quiet revert
  to the wall clock on the first post-revert run.
- **Burst-patrol health** also has the matching structured-summary record
  for the patrol's close-audit step ([#957](https://github.com/kubestellar/homebrew-tap/issues/957)):
  `scripts/check_burst_tracker_closes.py` (tested in
  `scripts/test_check_burst_tracker_closes.py`, with the classification
  and walk suites split out as `scripts/test_burst_close_rules.py` and
  `scripts/test_burst_api_walk.py` by issue
  [#1043](https://github.com/kubestellar/homebrew-tap/issues/1043))
  gained a `--summary` flag
  that emits a bounded `AUDIT_SUMMARY:` line
  (status/tracker_count/close_count/violation_count — no exporter, no
  external data flow) via `scripts/lib_emit_summary.py`, the Python owner
  of the shared `'<PREFIX>: {json}'` contract, closing the
  every-sibling-emits-one gap for the last repo script the patrol workflow
  runs with no record (wired 2026-12-09 by #920, after the
  `PATROL_SUMMARY` convention landed). The record distinguishes a
  successful read with reported violations (`pass` — violations are
  recorded facts, not gate regressions, so the exit stays 0) from a
  failed query (`query_error`, all three counts `unknown` — never 0 —
  and exit 1), so a green audit run leaves a grep-able outcome behind
  and a dead query cannot read as a clean audit. The flag is additive:
  every existing output contract (per-close verdict lines, the prose
  summary line, both exit codes) is byte-identical without it. The
  workflow passes the flag: `startup-failure-patrol.yml`'s
  "Audit closed burst trackers" step runs
  `python3 scripts/check_burst_tracker_closes.py --summary --audit
  "$REPOSITORY"`, so every patrol run's log carries the `AUDIT_SUMMARY:`
  line (the wiring-state suite
  `scripts/test_audit_summary_wiring_doc_drift.py` holds this entry to
  the workflow's argv in both directions).
  The audit's verdicts are also **read at audit time, not close
  time** ([#1024](https://github.com/kubestellar/homebrew-tap/issues/1024),
  the folded #1004 finding): the Actions API retains no
  conclusion-at-instant history, so a keyword close whose verifying
  run was created after the close - the live #1001 shape, closed
  2026-12-13T08:44:41Z with its run created one second later - reads
  `OK` forever on the historical read, and a verdict for a tracker
  closed within the last patrol cadence can flip on the next read
  with no close-event change (the #1015 flicker). The verdict line
  names the distinction through a bounded post-close probe
  (`the run was created <instant>, after the close; the close outran
  its verifying run by <gap>` when a success was created within the
  hour after the close) so a settled verification and an outrun one
  are distinguishable on one line; the runbook's Closing the Loop
  section carries the full rule, the probe's bound and the
  re-read-once guidance.
- **Alert-canary health** has the matching structured-summary record
  for the canary itself, landed by the workflow step that invokes it:
  `scripts/workflow_failure_notify.sh` (tested in
  `scripts/test_workflow_failure_notify_canary_summary.sh`) gained a
  `canary-summary` mode that emits a bounded `CANARY_SUMMARY:` line
  (status/run_count/window_hours/action — no exporter, no external data
  flow) via `scripts/lib_emit_summary.sh`, the bash owner of the shared
  `'<PREFIX>: {json}'` contract, the same two-half shape the patrol's
  `PATROL_SUMMARY` record took. The record distinguishes a healthy
  window (`pass`, the measured count) from the canary's alarm condition
  (`stale`, count 0 — the detected state, not a canary failure) from a
  failed query (`query_error`, run_count `unknown` — never a clean
  zero — and exit 1), so a green canary run leaves a grep-able outcome
  behind and a dead query cannot read as a healthy window. The
  `run_count` the record carries is a **window count**: the
  `canary-run-count` query reads the Actions API's server-computed
  `total_count` for its lookback window (`gh api` on the workflow's
  runs endpoint with the window passed server-side as the `created=`
  range parameter), so a busy day (2026-12-07: 182 alert-workflow runs
  in 24h) counts as 182 in the wired record. This took two steps:
  bounding the fetched page to the window server-side alone was not
  enough — a window-bounded `--limit 100` page still reported `min(
  runs_in_window, 100)`, and on 2026-12-08 the mode printed exactly
  `100` while the window held 116+ runs — so the count now comes from
  the API's own total, the #846 page-ceiling class closed for good
  before the record inherited it. The mode is invoked by the canary:
  `alert-canary.yml` carries an `if: always()` `canary-summary` step
  (the `Emit canary CI-observability summary` step, reading the
  alert-liveness and patrol-liveness steps' outcomes through their
  step ids), so every canary run's log carries the `CANARY_SUMMARY:`
  line. **The record carries all ten detector windows the summary
  step wires** (issue
  [#978](https://github.com/kubestellar/homebrew-tap/issues/978),
  the record-contract class kubestellar/console#25736 landed for its
  patrol): one canary run measures the alert-liveness window
  (`status`/`run_count`), the patrol-liveness step's outcome
  (`patrol_liveness` - the env the summary step has bound since #972
  landed; before #978 the mode never read it, a dead hand-off), the
  three weekly-cron liveness verdicts (`weekly_fresh`/`weekly_stale`/
  `weekly_error`), the alert-health window
  (`alert_failure_status`/`alert_failure_count`/
  `alert_failure_startup_count`/`alert_failure_action`, the #1067
  record half whose workflow binding landed with #1076), the
  run-that-never-starts window
  (`stuck_status`/`stuck_run_count`, the console #25737 shape; the
  mode behind the leg is regression-tested in
  `scripts/test_startup_failure_patrol.stuck.sh`, the issue #1213
  split family part), the
  event-caller window (`event_caller_status`/
  `event_caller_run_count`/`event_caller_action`, the #1111 record
  half whose workflow binding landed with #1112), the
  stranded-check window (`stranded_check_status`/
  `stranded_check_run_count`/`stranded_check_action`, whose
  workflow binding landed with the `Check for stranded checks`
  step), the finished-jobs
  residue window (`stuck_inprogress_status`/
  `stuck_inprogress_run_count`/`stuck_inprogress_action`, issue
  #1251's workflow half, the stuck-run family's second member),
  and the twin-push blind-spot window
  (`cancelled_failure_status`/`cancelled_failure_run_count`/
  `cancelled_failure_action`, issue #1266's workflow half, the
  cancelled-`main`-run class the job-level read discriminates),
  and the push/dispatch window
  (`push_dispatch_status`/`push_dispatch_run_count`/
  `push_dispatch_action`, issue #1294's workflow half, the
  push/dispatch-runs-that-never-started class no event- or
  conclusion-based detector scopes to),
  each
  leg defaulting to the literal `unknown` - never
  `success`/`fresh`/`0`/`clean` - when its measurement is not bound,
  so an absent leg cannot read as a measured clean window. Reading
  the record: a green canary job with `weekly_stale` non-zero,
  `stuck_status: stuck`,
  `cancelled_failure_status: detected` or
  `push_dispatch_status: detected` is the canary working (the
  tracker the detected step filed is the alarm); a red one is either
  a dead query on any leg (`status: query_error`, `weekly_error`
  non-zero, `stuck_status: query_error` or
  `cancelled_failure_status: query_error` - the summary step
  re-surfaces a
  sibling step's dead query so an `if: always()` step cannot wash it
  out) or that step's own alarm exit. **The summary step binds all
  thirty detector legs** (the workflow half of #978 and its
  successors: the weekly step writes its `$GITHUB_OUTPUT` tally, the
  stuck step captures `status=`/`count=` before its alarm branch,
  and the summary step's `env:` binds
  `WEEKLY_*`/`STUCK_*`/`PATROL_LIVENESS` from those step ids, plus
  the action legs `PATROL_LIVENESS_ACTION`/`STUCK_ACTION`/
  `CANARY_ACTION`, the alert-health legs `ALERT_FAILURE_*`
  wired by #1066, #1030/#1039 and #1076, the event-caller legs
  `EVENT_CALLER_*` wired by #1112, the stranded-check legs
  `STRANDED_CHECK_*` wired by the `Check for stranded checks`
  step, the stuck-inprogress legs `STUCK_INPROGRESS_*` wired by
  the `Check for stuck in_progress runs` step, the twin-push
  blind-spot legs `CANCELLED_FAILURE_*` wired by the
  `Check for cancelled-but-failing main runs` step, and the
  push-dispatch legs `PUSH_DISPATCH_*` wired by the
  `Check for push/dispatch startup failures` step), so a
  leg reading `unknown` means its step genuinely did not run in that
  invocation - a skipped weekly window or a stuck step that never
  reached its outputs - never a binding that silently went missing.
  The stranded-check legs landed record-side first (PR #1173),
  closed when the wiring flipped the stranded wiring suite.
  The canary's detector steps (alert-liveness, alert-failure,
  patrol-liveness, weekly-stale, stuck, event-caller,
  stranded-check, stuck-inprogress, cancelled-failure,
  push-dispatch) each carry
  `if: always()` themselves
  ([#987](https://github.com/kubestellar/homebrew-tap/issues/987)),
  so a detected window that reds one step never suppresses the
  measurement of a later one - each detector's verdict is independent
  of the earlier detectors' alarm exits, and the record's legs stay
  measured (or honestly `skipped`/`unknown`) on every alarm path. The
  canary is the alerting layer's own watchdog (the one scheduled
  workflow in this repository whose green run otherwise leaves nothing
  grep-able behind but a free-text run-count echo), and the only one
  that was still running repo scripts with no structured record once
  the patrol's record landed; its own outcome record closes the same
  every-sibling-emits-one gap the fuzz/brew-ci/unittest/jscpd/patrol
  records closed for their steps. The `canary-run-count`,
  `check-existing-issue` and `canary-body` modes stay stdout-only
  unchanged (the workflow captures the first in a command substitution;
  the others' stdout feeds issue bodies). The canary's dedup read
  carries the failed-query-is-fatal policy: every filing site in
  `alert-canary.yml` delegates its dedup-then-file decision to the
  tested `file-alarm` mode (issue #1084's workflow half), whose own
  plain-capture `check-existing-issue` invocation keeps the mode's
  exit 1 fatal, so a dead dedup query reds the canary instead of reading
  as *no open issue* and filing a duplicate `workflow-failure` issue —
  the same contract the alert workflow and the patrol carry (all three
  now delegate their filing decisions to the tested `file-alarm` mode,
  issue #1084's workflow half complete across its 7 tracked sites) and
  the runbook's dead-dedup-query paragraph describes.
  `scripts/test_alert_canary_dedup_read_doc_drift.py` pins this
  paragraph to the workflow's actual read shape in both directions,
  re-arming the pending wording if any future read reintroduces a
  `| sed` pipeline between the mode and its capture. The record also
  carries the stuck arm's **action** leg (`stuck_action`, the console
  #25766 record-contract class): `none` for a measured clean window
  the arm filed nothing about, `comment`/`issue` when it commented on
  or filed the stuck tracker, defaulting to the literal `unknown` -
  never `none` - so a `stuck_status: stuck` window with
  `stuck_action: unknown` is a missing binding, not a filed-nothing.
  Both halves have landed: the stuck step writes `stuck_action=` to
  `$GITHUB_OUTPUT` on every non-error exit path (`none` on the
  measured-clean exit; on the alarm branch the filing is delegated
  to the tested `file-alarm` mode, whose own write-ahead contract
  prints `action=comment`/`action=issue` ahead of the gh call it
  describes, and the step derives its `stuck_action` leg from that
  line) and the
  summary step binds `STUCK_ACTION` from it, so every wired canary
  run carries the arm's measured action in the one grep-able record
  line (a step that died before any branch ran still reads the
  honest `stuck_action: "unknown"` - never a false `none`), held to
  the landed state in both directions by
  `scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`
  (the `STUCK_ACTION_WIRED` constant flipped in the same change that
  landed the wiring). The record's trailing **run-wide
  `action` leg** is the same class's remainder (issue #1028, the half
  #1019's optional final paragraph deferred to its own finding): the
  mode has documented the `CANARY_ACTION` env since the record
  landed and its value set (`none` for a pass, `comment`/`issue`
  when it filed or commented on the alarm, `skipped` when a dead
  query skipped the alarm branches) is guarded by a fail-fast
  vocabulary check plus status/action coherence guards
  (`CANARY_ACTION_VOCABULARY`, one member wider than the stuck leg's
  - `skipped`, which the stuck arm has no query-then-skip shape to
  produce), but no workflow expression derives it from the
  alert-liveness step's filing branches. Both halves have landed: the
  alert-liveness step writes `action=` to `$GITHUB_OUTPUT` on every
  non-error exit path (`none` on the measured-pass exit; on the alarm
  branch the filing is delegated to the tested `file-alarm` mode,
  whose own write-ahead contract prints `action=comment`/
  `action=issue` ahead of the gh call it describes, and the step
  derives its `action` leg from that line) and the summary step binds
  `CANARY_ACTION` from it, so every wired canary run carries the
  arm's measured action in the one grep-able record line (a step that
  died before any branch ran still reads the honest
  `action: "unknown"` - never a false `none`), held to the landed
  state in both directions by
  `scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`
  (the `CANARY_ACTION_WIRED` constant flipped in the same change that
  landed the wiring). The guards themselves derive from the constants
  they name (issue
  [#1192](https://github.com/kubestellar/homebrew-tap/issues/1192)):
  every action leg's fail-fast check calls the shared
  `in_action_vocabulary` helper with its `*_ACTION_VOCABULARY`
  constant - an exact-string membership walk over the pipe-separated
  members, the mechanical form the derivation takes because `case`
  cannot interpolate an alternation (an unquoted expansion's `|` is
  a literal pattern character, not an arm separator) - so the
  constant a refusal message interpolates is also the set the guard
  enforces; before that derivation the guards hand-copied the
  spellings into `case` arms and the widening direction (a typo'd
  member admitted to a spelling) was invisible to every gate.
  `scripts/check_action_vocabulary_derivation.py` fails with an
  `action-vocabulary derivation gate: FAIL` banner when a guard
  reverts to a hand-copied spelling, a constant loses its guard, or
  a call names the wrong leg's constant. The gate runs in
  `actionlint.yml`'s `workflow-paths` job, in the step named
  "Check canary-summary action guards derive from their
  vocabularies" beside the canary-summary leg-set gate (the workflow
  half of [issue
  #1194](https://github.com/kubestellar/homebrew-tap/issues/1194),
  whose repo-side doc-drift suite landed first), and its real-repo
  test `scripts/test_check_action_vocabulary_derivation.py` runs in
  the daily `validate-formulae` unittest discovery beside it. The
  runbook's "Immediate Triage" step 21 names the banner and the
  remedy, and this entry is held to the wiring by
  `scripts/test_check_action_vocabulary_derivation_doc_drift.py`
  (the same gate-family pin), so a re-homed or renamed gate, a doc
  that claims the unwired gate as live CI coverage, or a wiring PR
  that forgets the doc flip fails a test instead of leaving the docs
  misstating CI behaviour. The same family's
  **patrol-liveness member**
  (`patrol_liveness_action`, the leg that says what the
  patrol-liveness arm did about the dead-patrol window it measured -
  `none` for a measured healthy patrol window it filed nothing about,
  `comment`/`issue` when it commented on or filed the dead-patrol
  tracker, defaulting to the literal `unknown` - never `none` - so an
  absent binding reads as unmeasured, not as a measured
  did-nothing) follows the two-half shape its two siblings took: the
  mode reads it and guards it (fail-fast
  `PATROL_LIVENESS_ACTION_VOCABULARY` plus status/action coherence -
  a `success` outcome requires `none`, a `failure` outcome requires a
  filing action, an `unknown` outcome requires the literal
  `unknown`), because the run-wide `CANARY_ACTION` cannot carry it:
  no workflow expression derives it from the patrol-liveness step's
  filing branches, so a dead-patrol alarm that comments on its
  tracker records `patrol_liveness_action: "unknown"` one second
  after doing it. Both halves have landed: the patrol-liveness step
  writes `patrol_liveness_action=` to `$GITHUB_OUTPUT` on every
  non-error exit path (`none` on the measured-healthy exit; on the
  alarm branch the filing is delegated to the tested `file-alarm`
  mode, whose own write-ahead contract prints `action=comment`/
  `action=issue` ahead of the gh call it describes, and the step
  derives its `patrol_liveness_action` leg from that line), and the
  summary step binds
  `PATROL_LIVENESS_ACTION` to the patrol-liveness step's
  `patrol_liveness_action` output, so every wired canary run carries
  the arm's measured action in the one grep-able record line
  (held to the landed state in both directions by
  `scripts/test_canary_summary_patrol_action_wiring_doc_drift.py`,
  whose `PATROL_LIVENESS_ACTION_WIRED` constant flipped in the same
  change that landed the wiring).
