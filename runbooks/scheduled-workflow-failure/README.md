# Scheduled Workflow Failure Runbook

**Repository:** `kubestellar/homebrew-tap`
**Applies to:** `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, `actionlint`, `Startup Failure Patrol`, `Alert Workflow Canary`, and the [`pull_request_target` `startup_failure` burst class](./incident_class_correlated.md)

This runbook was split from a single 1515-line file (issue #1047: 18
PRs touched it in one week, 9 concurrent pairs) into one page per
section. Every heading anchor the old single file carried is reachable
from this index:

- [When to Use This Runbook](#when-to-use-this-runbook) (below) — the
  auto-filed-issue contract and the alert-canary backstop
- [Immediate Triage](./immediate_triage.md) — the first ten minutes:
  classify, re-run or escalate
- [Known Recurring Failure Signatures](#known-recurring-failure-signatures)
  (below) — confirmed-root-cause table, check before investigating
- [Incident class: correlated `startup_failure` bursts on
  `pull_request_target` workflows](./incident_class_correlated.md) —
  the burst class, its detector and its response steps
- [Closing the Loop](./closing_the_loop.md) — the close conditions and
  the fix-verification rules
- [Notes](#notes) (below) — the drift gates that keep the lists honest

## When to Use This Runbook

Use this runbook when you are assigned, or notice, an auto-filed issue
titled `Workflow failure: <workflow name>` and labeled `workflow-failure`.
These issues are created by
[`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
(applied in #441; extended to `actionlint` in
[#551](https://github.com/kubestellar/homebrew-tap/pull/551)) whenever:

- A scheduled (`cron`) or manually (`workflow_dispatch`) triggered run of
  `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Stale Issues`,
  `actionlint`, `Startup Failure Patrol`, or `Alert Workflow Canary`
  fails, or
- `Homebrew CI` or `Validate Formulae` fails on `main`.

This closes the alert gap described in [`docs/slo.md`](../../docs/slo/README.md#slos-service-level-objectives):
previously these scheduled/`main` runs could fail silently, with detection
depending on someone noticing a red check.

The alert workflow itself is monitored by
[`alert-canary.yml`](../../.github/workflows/alert-canary.yml) (daily): if
`scheduled-workflow-failure-issue.yml` has no run in the last 24h, it files
`Workflow failure: Open Issue on Scheduled Workflow Failure`. Check whether the
workflow was disabled (60 days of inactivity) or its trigger list was broken.

A red run of the alert workflow or the patrol whose
`Check for existing open issue` step log says `gh issue list failed` is
the **dead dedup query** mode: the dedup step's query itself failed
(rate limit, API outage, expired token), and the step fails the job
instead of reporting `exists=false`. A dedup query that fails and reads
as "no open issue" would have the workflow file a
*duplicate* tracker/issue for something an open issue was already
tracking, so the failed-query-is-fatal policy is deliberate — the same
rule the canary's run-count query follows. The canary is in the same
contract with no step of that name to open: its dedup runs inside the
tested `file-alarm` mode each detector step invokes, so a red canary
run's `gh issue list failed` diagnostic appears in the log of the
detector step that invoked it, and the `CANARY_SUMMARY` record's
`query_error` legs (`weekly_error` non-zero, `alert_failure_status:
query_error`, `stuck_status: query_error` — the record-reading
paragraph below) carry the dead-query state. Nothing was filed by that
run; re-run the workflow (or wait for its next trigger) once the `gh`
failure clears, and check whether the burst/failure it was about to
dedup onto is still open before assuming it needs re-filing.
`scripts/test_alert_canary_dedup_read_doc_drift.py` pins this contract
to the canary's actual read shape (every filing site delegates its
dedup-then-file decision to the tested `file-alarm` mode, whose own
plain-capture `check-existing-issue` invocation keeps a dead query
fatal), in both directions.

The canary covers the patrol's own liveness too (its
`Check startup-failure patrol ran in last 24h` step, tracked in
[#837](https://github.com/kubestellar/homebrew-tap/issues/837)): a
patrol run that merely fails is already visible to the alert workflow's
`workflow_run` arm, but a patrol that **never runs at all** (disabled, broken
schedule trigger) is invisible to every arm, and the patrol is the only
detector for the burst class this section teaches. The step's tested
half resolves the alarm: `scripts/workflow_failure_notify.sh
patrol-canary-run-count` resolves the run count and `patrol-canary-body`
renders the alarm (both regression-tested in
`scripts/test_workflow_failure_notify_patrol_canary.sh`), filing the same
deduplicated `Workflow failure: Startup Failure Patrol` issue shape the
alert workflow's patrol arm uses for a failing run, so a dead patrol and
a failing patrol share one tracker.

The canary can also fail its own job: it resolves the run count through
`scripts/workflow_failure_notify.sh canary-run-count`, which exits 1 when its
`gh run list` query fails (expired token, API outage) rather than reporting a
count it could not compute. A **red `Alert Workflow Canary` run** is that
dead-query mode — the diagnostic is in the
run's `Check alert workflow ran in last 24h` step log, and the alert workflow
itself may be perfectly healthy; retry the run once the `gh` failure (auth,
rate limit, API) clears. Since the canary joined the alert workflow's watch
list ([#926](https://github.com/kubestellar/homebrew-tap/issues/926)), a red
`Alert Workflow Canary` run now files `Workflow failure: Alert Workflow
Canary` through the same deduplicated pipeline every other watched workflow
uses — the canary cannot safely watch itself (the #708 self-listing loop),
so the alert workflow is the reverse-direction observer, loop-free by
construction: the canary observes the alert workflow through an Actions-API
run-count query, not a `workflow_run` trigger, so a canary completion cannot
re-trigger the canary, and the alert workflow does not list itself. A
checkout failure or a rename of `workflow_failure_notify.sh` produces the
same shape: a red run, now an issue. Distinguish it from the **no-runs
alarm** above, which surfaces as a filed issue (and a red run that filed it)
and means the alert workflow really has not run in 24h — a red canary run
that fires that alarm files *two* issues (its own no-runs alarm plus the
watch's `Workflow failure: Alert Workflow Canary`), which is correct: they
record two distinct facts, each deduplicated to one open issue by the same
pipeline.

**The alert workflow's own job-level `failure` mode** is a third
shape, distinct from both the no-runs alarm and the dead-query mode:
the alert runs, its `if:` gate correctly selects a failing source
run, and its own steps die - which is exactly the state this
repository lived on 2026-09-15/16, when a 12-run failure burst (every
run dying at the `Open new issue` step, #447's missing-checkout
defect) left zero trackers because the alert's own filing step is the
failure path. The `workflow_run` arm cannot cover it (the alert does
not list itself, #708), the liveness count is conclusions-free by
design (the alert's runs are overwhelmingly `skipped`, so
any-conclusion-counts is the only correct "did it run" query), and
that same property is blind to health: an alert workflow stuck
failing reads `run_count=100` and the canary's record prints
`status: "pass"` while every failure alert it owes the nine watched
workflows is offline. The tested script half has landed: the
`alert-failure-count` and `alert-failure-body` modes of
`scripts/workflow_failure_notify.sh` (regression-tested in
`scripts/test_workflow_failure_notify_alert_failure.sh`) count the
alert's in-window `failure` and `startup_failure` conclusions through
the Actions API's server-computed `total_count` with the conclusion
selected server-side, render the RUNNING-but-FAILING alarm body
(never the never-runs wording - the liveness step counted these
runs, so a trigger hunt is provably the wrong response), and exit 0
whatever the counts (the alarm branch belongs to the calling step)
and 1 on a dead or unparsable query. The canary also checks the alert workflow's own runs are
succeeding: `alert-canary.yml`'s `Check the alert workflow's runs
are succeeding` step (issue #1063's workflow half) invokes
`alert-failure-count` beside the liveness step on every canary run,
exits 0 on a measured clean window, and on any in-window `failure`
or `startup_failure` renders the RUNNING-but-FAILING alarm through
`alert-failure-body` and deduplicates onto the same
`Workflow failure: Open Issue on Scheduled Workflow Failure`
tracker title the liveness alarm files (a failing alert and a dead
alert share one tracker); a dead query writes
`alert_failure_status=query_error` to the step's outputs before
exiting 1, so an unmeasured window can never read as a healthy one.
A measured clean window writes `alert_failure_status=clean` on its
exit-0 path and a failing window `alert_failure_status=failing`
ahead of its filings, so every exit path of the step names its
measured state. `scripts/test_alert_failure_wiring_doc_drift.py` held this section
to the unwired state until the wiring landed and now holds the
live-coverage wording. Between canary runs, the by-hand form still
answers the health question from any checkout:
`REPOSITORY=kubestellar/homebrew-tap ALERT_FILE=scheduled-workflow-failure-issue.yml scripts/workflow_failure_notify.sh alert-failure-count`
(prints `failure_count=<N>` and `startup_failure_count=<M>`; both
zero on a healthy window; a dead query exits 1 with a diagnostic).

**The canary that never runs at all** is the fourth shape, and the
one the #926 watch cannot see by construction: a red canary run is an
event (the watch fires on it), but a canary that stops triggering
entirely - disabled in the Actions UI, a `schedule:` block dropped in
a refactor, GitHub's 60-day scheduled-workflow inactivity
auto-disable - completes nothing, files nothing and reddens nothing,
and all ten of its detector windows (alert-liveness,
alert-failure, patrol-liveness, weekly-stale, stuck-queued,
event-caller, stranded-check, stuck-inprogress, cancelled-failure,
push-dispatch)
go quiet together. The canary cannot watch itself for this class (a dead
canary runs no step), and the alert workflow's `workflow_run` arm
needs a completed run to fire. The tested script half has landed
(issue [#1136](https://github.com/kubestellar/homebrew-tap/issues/1136)):
the `canary-liveness-count` and `canary-liveness-body` modes of
`scripts/workflow_failure_notify.sh` (regression-tested in
`scripts/test_workflow_failure_notify_canary_liveness.sh`) are the
mirror of the patrol-canary pair the canary itself runs (#837), with
the watched file bound to `alert-canary.yml`: the count mode reads
the canary's 24h run count through the Actions API's
server-computed `total_count` (failed-query-is-fatal, so a dead
query never reads as a quiet canary), and the body mode renders the
alarm naming all ten windows that die with the canary, deduping onto
the same `Workflow failure: Alert Workflow Canary` title the #926
watch files. The wiring host is the `Check alert canary ran
in last 24h` step in `startup-failure-patrol.yml` - the patrol, a
different daily scheduled workflow, so the mutual-watch pair is
loop-free by construction (an Actions-API query triggers no
`workflow_run` event; neither workflow lists the other). **The
workflow half is wired**: the step runs on every patrol run (daily
`13 8 * * *`), reads the count through the tested mode and files
through the tested `file-alarm` mode on a zero count, deduping onto
the same `Workflow failure: Alert Workflow Canary` title the #926
watch files. The between-schedules backstop stays the by-hand form:
`REPOSITORY=kubestellar/homebrew-tap CANARY_FILE=alert-canary.yml
scripts/workflow_failure_notify.sh canary-liveness-count` - a zero
count means every window the canary checks is unwatched, and the
Actions page for `alert-canary.yml` is the first place to look (a
disabled schedule re-enables from its "Enable workflow" button).

**The alert dispatch workflow's own runs leave a structured record**
(issue
[#1113](https://github.com/kubestellar/homebrew-tap/issues/1113),
the console-marketplace #1428 class): the workflow this runbook
documents files every `Workflow failure:` tracker the records above
justify, and its own runs — firing, failing or correctly gated out —
each leave one grep-able `ALERT_ISSUE_SUMMARY:` line behind (before
the wiring landed, verified live 2026-12-18 on firing run 49088667281,
which commented on tracker #1001: zero `SUMMARY: {` lines in the
whole run log; the job's filing decision is delegated to the tested
`file-alarm` mode, whose write-ahead `action=comment|issue` line the
step used to capture into a shell variable and never republish).
The skipped majority is the sharper half: the newest 600 runs are
all `skipped` (the `if:` gate correctly rejects green watched
completions), and a skipped run produces zero log lines, so "the
alert saw a green run and correctly did nothing" and "the gate
drifted so far it admits nothing" read identically from the Actions
tab — which is exactly the gap the record closes.
`scripts/alert_issue_summary.sh` (regression-tested in
`scripts/test_alert_issue_summary.sh`) emits one bounded
`ALERT_ISSUE_SUMMARY:` line (status/job/action/watched_count) whose
`action` leg names what the filing arm did — `comment`/`issue`, the
`file-alarm` mode's two write-ahead words, `none` for a measured
did-nothing, the literal `unknown` when unmeasured, never `none`, so
a gated-out job and a measured did-nothing stay distinguishable —
and whose `watched_count` is derived at run time from the workflow's
own `on.workflow_run.workflows:` watch list (never a pasted
constant). **The workflow half has landed: the `alert-issue-summary` job, a
`needs: [open-issue]` + `if: always()` sibling of the gated
`open-issue` job (moved out of the job itself by
[#1124](https://github.com/kubestellar/homebrew-tap/issues/1124) — a
step-level `if: always()` cannot cross the job-level gate, so every
green watched completion skipped the whole job and left zero record
lines), binding `JOB_STATUS` from `needs.open-issue.result`,
`JOB_NAME=alert-issue` and `ALERT_ISSUE_ACTION` from the job's
re-published `alert_issue_action` output. To read what a dispatch run did, grep its log for
`ALERT_ISSUE_SUMMARY:`; the by-hand form still answers the same
question from any checkout:
`JOB_STATUS=skipped JOB_NAME=alert-issue scripts/alert_issue_summary.sh`
(prints the record line; `skipped` exits 0 because it is this job's
correct state for a green source run).**
`scripts/test_alert_issue_summary_wiring_doc_drift.py` holds this
paragraph's wording to the workflow's actual wiring state in both
directions: a change that unwires the step must restore the pending
wording in the same change.

Every canary run leaves a `CANARY_SUMMARY:` record in the
`Emit canary CI-observability summary` step's log, and the record
carries all ten detector windows the summary step wires (issue
[#978](https://github.com/kubestellar/homebrew-tap/issues/978)):
`status`/`run_count` (the alert-liveness window),
`patrol_liveness`, the weekly tallies
(`weekly_fresh`/`weekly_stale`/`weekly_error`), the alert-health legs
(`alert_failure_status`/`alert_failure_count`/
`alert_failure_startup_count`/`alert_failure_action`), the stuck
legs (`stuck_status`/`stuck_run_count`), the event-caller legs
(`event_caller_status`/`event_caller_run_count`/
`event_caller_action`), the stranded-check legs
(`stranded_check_status`/`stranded_check_run_count`/
`stranded_check_action`), the finished-jobs residue legs
(`stuck_inprogress_status`/`stuck_inprogress_run_count`/
`stuck_inprogress_action`), the twin-push blind-spot legs
(`cancelled_failure_status`/`cancelled_failure_run_count`/
`cancelled_failure_action`) and the push/dispatch legs
(`push_dispatch_status`/`push_dispatch_run_count`/
`push_dispatch_action`), each leg `unknown` when its
measurement is not bound — never a clean-looking value, so an absent
leg reads as unmeasured, not as measured-clean. Reading the record
when triaging a red canary run: `weekly_error` non-zero,
`alert_failure_status: query_error`,
`stuck_status: query_error`,
`event_caller_status: query_error`,
`stranded_check_status: query_error`,
`stuck_inprogress_status: query_error`,
`cancelled_failure_status: query_error` or
`push_dispatch_status: query_error` is a dead query on that leg (the
record's
step re-surfaces it so an `if: always()` summary cannot wash a
sibling step's red out); `weekly_stale` non-zero,
`alert_failure_status: failing`,
`stuck_status: stuck`,
`event_caller_status: detected`,
`stranded_check_status: stranded`,
`stuck_inprogress_status: stuck`,
`cancelled_failure_status: detected` or
`push_dispatch_status: detected` on a green job is the canary
working — the
tracker the detected step filed is the alarm. **The summary step binds
all thirty detector legs** (the workflow half of #978 and its
successors: the weekly step writes its
`$GITHUB_OUTPUT` tally, the stuck step captures `status=`/`count=`
before its alarm branch, and the summary step's `env:` binds
`WEEKLY_*`/`STUCK_*`/`PATROL_LIVENESS` from those step ids, plus
the action legs `PATROL_LIVENESS_ACTION`/`STUCK_ACTION`/
`CANARY_ACTION`, the alert-health legs `ALERT_FAILURE_*` wired
by #1066, #1030/#1039 and #1076, the event-caller legs
`EVENT_CALLER_*` wired by #1112, the stranded-check legs
`STRANDED_CHECK_*` wired by the `Check for stranded checks`
step, the stuck-inprogress legs `STUCK_INPROGRESS_*` wired by
the `Check for stuck in_progress runs` step, the twin-push
blind-spot legs `CANCELLED_FAILURE_*` wired by the
`Check for cancelled-but-failing main runs` step, and the
push-dispatch legs `PUSH_DISPATCH_*` wired by the
`Check for push/dispatch startup failures` step), so a leg
reading `unknown` means its step genuinely did not run in that
invocation — visible, not silent.

**The stranded-check legs are wired**: the mode behind
them (`stranded-check-count`, the 19th triage step's detector) is
landed, tested, and invoked by the canary's `Check for stranded
checks` step, whose outputs the summary step binds as
`STRANDED_CHECK_STATUS`/`STRANDED_CHECK_RUN_COUNT`/
`STRANDED_CHECK_ACTION` — so a wired run reads the measured
window: `stranded_check_status: "stranded"` on a green canary is
the canary working (the tracker the step filed is the alarm) and
`stranded_check_status: "query_error"` a dead query the summary
step re-surfaces. The legs landed first, held to the vocabulary
and coherence guards (case 21 of
`scripts/test_workflow_failure_notify_canary_summary.sh`), the same
record-side-first order the stuck, alert-health and event-caller
families took; `scripts/test_canary_summary_stranded_wiring_doc_drift.py`
held this paragraph to the unwired state in both directions and the
wiring PR flipped it with the step.

**The stuck-inprogress legs are wired**: the finished-jobs residue
window (issue #1251, the stuck-run family's second member - a run
whose jobs completed while the run-level record never closed) is
measured by the canary's `Check for stuck in_progress runs` step
(the tested `stuck-inprogress-count` mode), whose outputs the
summary step binds as `STUCK_INPROGRESS_STATUS`/
`STUCK_INPROGRESS_RUN_COUNT`/`STUCK_INPROGRESS_ACTION`:
`stuck_inprogress_status: "stuck"` on a green canary is the canary
working (the tracker the step filed is the alarm) and
`stuck_inprogress_status: "query_error"` a dead query the summary
step re-surfaces. The triage for the tracker this step files is the
24th numbered step of the Immediate Triage page.

**The stuck arm's action leg** (`stuck_action`, the console #25766
record-contract class, this repository's 6th sibling instance): the
record now also says what the stuck arm **did** about its window, not
only what it measured — `none` for a measured clean window it filed
nothing about, `comment` or `issue` when it commented on or filed the
stuck tracker. The run-wide `action` leg cannot carry this: no
workflow expression derives it from the stuck step's filing branches,
so before this leg landed, a stuck run that commented on its tracker
recorded `action:"unknown"` one second after doing it. The leg
defaults to the literal `unknown` — never `none` — so an absent
binding reads as unmeasured, not as a measured did-nothing; a
`stuck_status: stuck` window with `stuck_action: unknown` is a
missing binding, not a filed-nothing. **Both halves have landed: the
stuck step writes `stuck_action=` to `$GITHUB_OUTPUT` on every
non-error exit path — `stuck_action=none` on the measured-clean exit
(before `exit 0`); on the alarm branch the filing itself is
delegated to the tested `file-alarm` mode of
`scripts/workflow_failure_notify.sh` (issue #1084's workflow half),
whose own write-ahead contract prints `action=comment`/`action=issue`
ahead of the gh call it describes and which the step derives its
`stuck_action` leg from — and the summary step's `env:` binds
`STUCK_ACTION: ${{ steps.stuck.outputs.stuck_action || 'unknown' }}`,
so every wired canary run carries the arm's measured action in the one
grep-able record line.** The dead-query arm writes no action (only
`unknown` describes a query that died before any branch ran), which
keeps the leg at its honest `stuck_action:"unknown"` default — never
a false `none`. `STUCK_ACTION_WIRED` sits at `True` in
`scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`,
flipped in the same change that landed the wiring, so the drift
suite and this paragraph cannot disagree about the state.

**The run-wide `action` leg** (issue
[#1028](https://github.com/kubestellar/homebrew-tap/issues/1028), the
#1019 remainder — the same record-contract class, on the one leg
#1019's optional final paragraph deferred to its own finding): the
record's trailing `action` leg says what the canary did about the
alert-liveness window itself — `none` for a measured pass it filed
nothing about, `comment` or `issue` when it commented on or filed the
workflow-failure alarm, `skipped` when a dead query skipped the alarm
branches. The mode has documented the `CANARY_ACTION` env since the
record landed (#839) and since
[#1020](https://github.com/kubestellar/homebrew-tap/pull/1020)'s
guards it carries a fail-fast vocabulary check
(`CANARY_ACTION_VOCABULARY`, one member wider than the stuck leg's:
`skipped` is the alarm-steps-skipped-after-query-error state) and
status/action coherence guards (a `pass` status requires `none` or
`skipped`; a `stale` status requires a filing action, never `none`; a
`query_error` status requires `none`, `skipped` or `unknown`). **Both
halves have landed: the alert-liveness step writes `action=` to
`$GITHUB_OUTPUT` on every non-error exit path — `action=none` on the
measured-pass exit (before `exit 0`); on the alarm branch the filing
itself is delegated to the tested `file-alarm` mode of
`scripts/workflow_failure_notify.sh` (issue #1084's workflow half),
whose own write-ahead contract prints `action=comment`/`action=issue`
ahead of the gh call it describes and which the step derives its
`action` leg from — and the summary step's `env:` binds
`CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}`,
so every wired canary run carries the arm's measured action in the one
grep-able record line.** The dead-query arm writes no action (only
`unknown` describes a query that died before any branch ran), which
keeps the leg at its honest `action:"unknown"` default — never a false
`none`. `CANARY_ACTION_WIRED` sits at `True` in
`scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`,
flipped in the same change that landed the wiring, so the drift suite
and this paragraph cannot disagree about the state.

**The patrol-liveness arm's action leg** (`patrol_liveness_action`,
the same record-contract family's patrol-liveness member): the record
also says what the canary's patrol-liveness step **did** about the
window it measured — `none` for a measured healthy patrol window it
filed nothing about, `comment` or `issue` when it commented on or
filed the dead-patrol tracker. The run-wide `action` leg cannot carry
this: no workflow expression derives it from the patrol-liveness
step's filing branches, so before this leg landed, a dead-patrol
alarm that commented on its tracker recorded
`patrol_liveness_action:"unknown"` one second after doing it. The leg
defaults to the literal `unknown` — never `none` — so an absent
binding reads as unmeasured, not as a measured did-nothing; a
`patrol_liveness: failure` window with `patrol_liveness_action:
unknown` is a missing binding, not a filed-nothing. The script half
has landed (the mode reads the env and guards it: a fail-fast
`PATROL_LIVENESS_ACTION_VOCABULARY` plus status/action coherence — a
`success` outcome requires `none`, a `failure` outcome requires a
filing action, an `unknown` outcome requires the literal `unknown`).
Both halves have landed: the patrol-liveness step writes
`patrol_liveness_action=` to `$GITHUB_OUTPUT` on every non-error exit
path (`none` on the measured-healthy exit; on the alarm branch the
filing itself is delegated to the tested `file-alarm` mode of
`scripts/workflow_failure_notify.sh` (issue #1084's workflow half),
whose own write-ahead contract prints `action=comment`/`action=issue`
ahead of the gh call it describes and which the step derives its
`patrol_liveness_action` leg from), and the summary step binds
`PATROL_LIVENESS_ACTION` to the patrol-liveness step's
`patrol_liveness_action` output, so every wired canary run carries
the arm's measured action in the one grep-able record line;
`PATROL_LIVENESS_ACTION_WIRED` sits at `True` in
`scripts/test_canary_summary_patrol_action_wiring_doc_drift.py`,
flipped in the same change that landed the wiring, so the drift suite
and this paragraph cannot disagree about the state.

**The alert-health window's record legs** (`alert_failure_status`,
`alert_failure_count`, `alert_failure_startup_count` and
`alert_failure_action`, the #1019 family's alert-health member, the
record half of issue
[#1063](https://github.com/kubestellar/homebrew-tap/issues/1063)'s
health step): the canary's `Check the alert workflow's runs are
succeeding` step measures the alert workflow's own failing runs and
writes its status (`clean`/`failing`/`query_error`), both in-window
counts and its action to `$GITHUB_OUTPUT` on every exit path, but the
record carried no leg for that window — the exact dead hand-off the
#1019 family exists to prevent (a canary run that measured a failing
alert workflow still printed no `alert_failure_*` leg, while the
health step's own comment promises the outputs reach the summary
step). The `canary-summary` mode now reads and guards the four legs
(a fail-fast `ALERT_FAILURE_ACTION_VOCABULARY`, non-negative-integer
counts, status/count coherence — `clean` requires both counts `0`,
`failing` requires at least one non-zero, `query_error` requires the
literal `unknown` counts — and status/action coherence: a `clean`
status requires `none`, a `failing` status requires a filing action,
a `query_error` status requires the literal `unknown`). The
`alert_failure_*` legs are
wired through the summary step's `env:` (all four bound from the
health step's `$GITHUB_OUTPUT` on every exit path), so every wired
canary run carries the health window's measured state in the one
grep-able record line; `ALERT_FAILURE_LEGS_WIRED` sits at `True` in
`scripts/test_canary_summary_alert_failure_wiring_doc_drift.py`,
flipped in the same change that landed the bindings, so the drift
suite and this paragraph cannot disagree about the state.

**The patrol record's own `action` leg carries the same guards** (issue
[#1031](https://github.com/kubestellar/homebrew-tap/issues/1031), the
kb sibling's #4238 vocabulary as the reference): the patrol's
`PATROL_SUMMARY` line ends in the same trailing `action` leg, and until
this fix its `PATROL_ACTION` env was read but never validated — a
typo'd binding emitted verbatim at exit 0, and the crossed pairs the
workflow's own step gating can never produce emitted the same way (a
`burst` window reading `"action":"none"` is the invisible-filing
shape: a run that opened a tracker looking like an idle run in the one
grep-able line a responder reads during a recurrence). The
`patrol-summary` mode of `scripts/startup_failure_patrol.sh` now
carries a fail-fast vocabulary guard
(`PATROL_ACTION_VOCABULARY`: `none`/`issue`/`comment`/
`clean_window`/`skipped`/`unknown`, the value set the env contract
has documented since the record landed) plus status/action coherence
keyed on the burst arm's step gating — the burst steps run only on
`run_count != '0'` and the clean-window resolution step only on
`run_count == '0'`, both behind the list step's success, so a `pass`
window pairs `none`/`clean_window`/`unknown`, a `burst` window pairs
`issue`/`comment`/`unknown` (never `none`), and a `query_error` pairs
`unknown`/`skipped`. An out-of-vocabulary or crossed binding exits 1
before any record is emitted, so the diagnostic lands in the step log
instead of a plausible-looking record line. Reading a patrol run's
log: `"action":"unknown"` on a green run means the binding was absent
(a by-hand run or a dropped env line), never a measured did-nothing —
`none` is the measured clean-window word. Every pair the workflow's
`PATROL_ACTION` expression can actually produce still emits unchanged,
so the guards close only the caller-bug class, not any measured state.

The count that step echoes is a **window count, not a page count**: the mode
reads the Actions API's server-computed `total_count` for its 24h lookback
(`gh api` on the workflow's runs endpoint, the window passed server-side as
the `created=` range parameter — the same mechanism the patrol's `list-runs`
uses), so the `Alert workflow runs since …: <N>` line counts every run
inside the window no matter how many there are. Getting here took two
steps, and both matter when reading older run logs: an active PR day
(2026-12-07: 182 alert-workflow runs in 24h, every completed run of a
watched workflow spawning one) first made the echo read `100` — gh's
`--limit 100` page ceiling, indistinguishable from a day with exactly 100
runs — and the window-bounded-page fix alone still reported `min(
runs_in_window, 100)`, verified live on 2026-12-08 when the echo read
exactly `100` against a 116+-run window. The alarm decision (`> 0`) was
never wrong in either state, but the echoed count was; treat any count of
exactly 100 on a busy day in a run log predating the `total_count` fix as a
page ceiling, not a window count.

The patrol's own list walk carries the same rule one tier up, because its
page cap could truncate without any signal: `startup_failure_patrol.sh
list-runs` walks up to 10 pages of 100 raw `startup_failure` runs
(`MAX_PAGES`), and before the guard landed, a window holding more than
1000 raw runs stopped at the cap with exit 0 and no marker anywhere — the
workflow's `run_count`, the burst body's counts and the `PATROL_SUMMARY`
record would all have carried 1000 (the cap, not the window), dropping
exactly the oldest runs that establish burst duration. The walk now reads
the API's server-computed `total_count` for the same window (the field
`canary-run-count` reads, same mechanism) and **fails the patrol run**
when the window holds more than the cap fetched: a red `Startup Failure
Patrol` run whose `List startup_failure runs in the lookback window` step
log says `page cap truncated the window` is that mode — the diagnostic
names both numbers (the API's window total and the fetched total) and the
remedy (raise `MAX_PAGES` in `scripts/startup_failure_patrol.sh`); the
burst is real and likely larger than the last filed issue says, so verify
the window by hand against the Actions API while the cap is raised. A
capped walk whose response carried no `total_count` at all fails the same
way (`carried no total_count to verify the window against`) rather than
assuming the window was complete. Distinguish both from the patrol's
ordinary red runs: a failed query says `gh api failed`, and a failing
patrol *step* (not the query) is the alert workflow's own
`workflow_run` arm firing on `Workflow failure: Startup Failure Patrol`.

The weekly workflows are covered by the canary's weekly-liveness half (the
modes landed; the canary's `Check weekly workflows are not stale` step
invokes them): this runbook's
alert fires only on `workflow_run` `completed` events, so a weekly-cron
workflow that stops triggering entirely (`codeql.yml`, `scorecard.yml`,
`fuzz.yml`, `actionlint.yml` — disabled in the Actions UI, `schedule:`
dropped in a refactor, or GitHub's 60-day scheduled-workflow inactivity
auto-disable) produces zero events and zero signal. The canary step
resolves each file's `verdict=fresh|stale` line on every daily run and
files or comments on a deduplicated per-file `Workflow failure: Weekly
liveness: <file>` tracker when the verdict is stale; between canary runs
the manual backstop is to check each workflow's Actions page for a run
in the last eight days (one week plus the 60h grace the landed mode
allows). Since [#1273](https://github.com/kubestellar/homebrew-tap/issues/1273)
the same step watches the three daily-cron workflows too (`brew-ci.yml`,
`validate-formulae.yml`, `stale.yml`) at a 24h period + 36h grace, so
the tap's artifact-drift detection cannot go dark with every alert
green; the daily three's own backstop is a run in the last ~60 hours
(one day plus the 36h grace their table entries allow). The
`weekly-stale` / `weekly-stale-body` modes of
`scripts/workflow_failure_notify.sh` (regression-tested in
`scripts/test_workflow_failure_notify_weekly_stale.sh`) are the tested
half the canary step calls: one `verdict=fresh|stale` line per
watched workflow (the period+grace pair is per-file, passed through
the mode's `PERIOD_HOURS`/`GRACE_HOURS` env), a failed query fatal,
a workflow with no runs at all
reported stale with `age_hours=unknown` — never fresh. The per-file
stale filing itself goes through the tested `file-alarm` mode, and
its exit is carried into the loop's `weekly_error` tally (issue
#1100: the step runs `set -uo pipefail` without `-e`, so the bare
invocation once discarded a dead dedup query's exit 1 — a detected
stale weekly workflow with no tracker filed and no red anywhere in
the run). A dead filing dedup therefore aborts the filing *without*
a duplicate tracker *and* lands in the tally, so the record's
`WEEKLY_ERROR` guard reds the run.


## Known Recurring Failure Signatures

These `Homebrew CI` failures have a confirmed root cause and a known outcome —
check here before re-investigating from scratch.

| Signature | Root cause | Expected outcome |
|-----------|------------|-------------------|
| `brew audit --strict` fails on exactly one formula with `` Stable: `version X.Y.Z` is redundant with version scanned from URL `` (no other finding) | `goreleaserbot`'s formula-bump commits always emit an explicit `version "X.Y.Z"` line. Homebrew's `redundant_version` strict-audit rule flags this whenever the tag is a plain semver (a stable release, e.g. `v0.9.15`) because the version is then also inferable from the download URL. It does **not** fire for nightly tags (e.g. `v0.9.15-nightly.20260920`), whose suffix isn't trivially URL-inferable — so this is specific to stable-version bump commits, confirmed recurring at [#426](https://github.com/kubestellar/homebrew-tap/issues/426) (`kc-agent` v0.3.41, 2026-09-13) and [#511](https://github.com/kubestellar/homebrew-tap/issues/511) (`kubestellar-deploy`, v0.9.15, 2026-09-20). | `brew audit --strict` is a lint, not an install check — `brew install`/`brew upgrade` are unaffected. In every observed case, main went green again within minutes once the next commit (usually a same-day nightly bump) superseded the flagged stable-version commit. **Confirm `main`'s current `Homebrew CI` run is green before closing** the auto-filed issue as resolved-by-supersession; do not treat it as a live incident once confirmed. The permanent fix (accepting a *sole* `redundant_version` finding as non-fatal in `scripts/brew_audit_all.sh`) landed in [#515](https://github.com/kubestellar/homebrew-tap/pull/515) (merged 2026-09-20) — the script now logs it as an `::warning::` and continues. If this signature re-appears on `main` after that date, look for a *regression* in the tolerance (e.g. an extra problem line alongside the redundant-version one, which is designed to still fail), not for an unfiled fix. |
| `Validate Formulae` → `unit tests + drift check` fails `test_console_quickstart_tag_matches_kc_agent_formula_tag` with `` README quick-start pins ['vX.Y.Z'] but Formula/kc-agent.rb serves release tag vA.B.C `` | `goreleaserbot` repins `Formula/kc-agent.rb` automatically on every console stable release while nothing updates `README.md`'s quick-start pin — the drift class recorded in the [nightly-clobber postmortem](../../docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md) and recurring at [#819](https://github.com/kubestellar/homebrew-tap/issues/819), [#834](https://github.com/kubestellar/homebrew-tap/pull/834), [#1001](https://github.com/kubestellar/homebrew-tap/issues/1001) and [#1150](https://github.com/kubestellar/homebrew-tap/issues/1150) (issue [1179](https://github.com/kubestellar/homebrew-tap/issues/1179) tracks the class). The drift test is the guard that makes the hand-edit mandatory — do not weaken it. | User installs are unaffected (`brew install kc-agent` reads the formula, not the README). Run the one-command repair half landed with #1179: `python3 scripts/repin_quickstart_tag.py` rewrites the README quick-start pin(s) to the tag the formula serves and prints a `REPIN_SUMMARY:` record (`--check` reports without editing). Open the repin as a PR citing the auto-filed issue, and close that issue on the green re-run of `Validate Formulae` on `main`. |
| `Validate Formulae` → `unit tests + drift check` fails only `test_formula_test_block_readonly_invariants...test_test_block_chains_at_least_two_readonly_system_calls` for `kubestellar-deploy` and/or `kubestellar-ops` with `test do body has 1 read-only ... invocations, want at least 2` | Historically, `goreleaserbot`'s nightly formula-bump commits regenerated the whole `.rb` from a `brews[].test` template in [kubestellar-mcp `.goreleaser.yaml`](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) that only emitted `system bin/"<tool>", "version"`, wiping every in-tap re-add of the second `--help` call ([#532](https://github.com/kubestellar/homebrew-tap/pull/532), [#556](https://github.com/kubestellar/homebrew-tap/pull/556), [#564](https://github.com/kubestellar/homebrew-tap/pull/564), [#572](https://github.com/kubestellar/homebrew-tap/issues/572)). The upstream template was fixed in [kubestellar-mcp#1003](https://github.com/kubestellar/kubestellar-mcp/pull/1003) (merged 2026-09-26): the `brews[].test` block for both `kubestellar-ops` and `kubestellar-deploy` now chains `system bin/"<tool>", "version"` **and** `system bin/"<tool>", "--help"`. | Since the upstream fix, a fresh recurrence of this exact signature on `main` means the `brews[].test` block in `.goreleaser.yaml` regressed (either call dropped, or `goreleaserbot` is pushing from a pre-1003 branch) — verify [`.goreleaser.yaml`'s `brews:` section](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) still chains both calls before re-adding `--help` in the tap as a temporary patch, and do **not** weaken the invariant in `scripts/test_formula_test_block_readonly_invariants.py`. |
| A `main` commit's CI shows a red X (`unit tests + drift check` = failure) while its workflow run reads `cancelled` and no issue was filed | The stable-release twin push: `goreleaserbot` pushes the two lockstep formulae as two separate commits about two seconds apart, and the second push lands inside the first run's window, so the shared `${{ github.workflow }}-${{ github.ref }}` concurrency group (the [#869](https://github.com/kubestellar/homebrew-tap/issues/869) fix working as designed) cancels the first run mid-flight while its jobs' verdicts stand. Recorded at v0.9.27 (run [49070710745](https://github.com/kubestellar/homebrew-tap/actions/runs/49070710745)), v0.9.28 (run [50584717228](https://github.com/kubestellar/homebrew-tap/actions/runs/50584717228)) and v0.9.29 (run [52061314961](https://github.com/kubestellar/homebrew-tap/actions/runs/52061314961)), all with the 5-assertion lockstep failure; issue [#1266](https://github.com/kubestellar/homebrew-tap/issues/1266) records the class and landed the detector. | Verify the second push arrived (`git log --oneline Formula/ | head` - two formula bumps about two seconds apart): if it did, the state is the 2-second intermediate and the tip commit's own run is the verdict to read (green means the release channel is healthy and the tracker closes as resolved-by-supersession); if it did not, that is the stuck-tail case and the fix is the missing formula bump (step 12's repair half, `python3 scripts/repin_quickstart_tag.py`). The cancelled-failure canary step now files the tracker automatically; the by-hand count is `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh cancelled-failure-count`. Do not change the concurrency group - it is the #869 fix. |
| `Validate Formulae` → `unit tests + drift check` fails the file-size ratchet on exactly one or two rows with `file-size-ratchet: <path> is N lines, over its M-line ceiling` where N is the file's size on the merge commit of a PR that merged cleanly with green checks | A seed race between two same-day landings, not a regrowth the gate caught: the ratchet's manifest was seeded from a base commit ([#1216](https://github.com/kubestellar/homebrew-tap/pull/1216), seeded at `bf2f607`) while another PR merged minutes earlier and grew exactly the watched files ([#1223](https://github.com/kubestellar/homebrew-tap/pull/1223), merged 18 minutes before #1216, grew `scripts/notify-modes/canary-summary.sh` 838→926 and `scripts/test_workflow_failure_notify_canary_summary.sh` 1261→1370), so from the ratchet's own landing commit every battery run on `main` failed on rows no `main` commit ever satisfied. Each PR was green at its own head; only the combined `main` drifted. Confirmed live as [#1224](https://github.com/kubestellar/homebrew-tap/issues/1224) (runs [51741570990](https://github.com/kubestellar/homebrew-tap/actions/runs/51741570990) and [51749950985](https://github.com/kubestellar/homebrew-tap/actions/runs/51749950985)); the same class fired for the count-drift gate on its first wired day (#970/#991, one minute apart). | No user-facing impact (`brew install` reads `Formula/`, not the manifest); the red is the gate reporting a fact, not a broken install. Verify the race shape with `git show <seed-commit>:<path> \| wc -l` against the row's ceiling, then reseed the row to the landed `main` size with a provenance note in the manifest header — the shape [#1227](https://github.com/kubestellar/homebrew-tap/pull/1227) landed (rows to 926/1370). Do not raise a row without shrinking the file first and do not delete a row to quiet the gate (strict mode fails any unlisted file over the 800-line default ceiling). Follow [Immediate Triage step 22](./immediate_triage.md) for the full ladder; close the auto-filed tracker on the first green `Validate Formulae` run on `main`. |
| `Validate Formulae` → `unit tests + drift check` fails only `test_startup_failure_patrol.list-runs.sh` (or another shell family part) on a dated-fixture assertion - `lookback-drop keeps fresh`, `now-anchored-window`, any `expected output to contain: <id>\t...\t2026-XX-XXT...` needle - with zero relevant commits on `main` in the window and the previous day's scheduled run green | A wall-clock-dependent fixture aging out of its lookback window overnight: the pre-#1232 `list-runs` mode computed its window bound from the raw wall clock (`date -u -d "<hours> hours ago"`) instead of the shared `now` clock, so the suite's 2026-12-05 fixtures needed the wall clock to stay within the 500h window the case asserted - its own test comment bounded freshness "for runs up to 2026-12-26", and the 07:47 UTC 2026-12-26 scheduled run ([#1232](https://github.com/kubestellar/homebrew-tap/issues/1232), run [51917501465](https://github.com/kubestellar/homebrew-tap/actions/runs/51917501465)) was the first past the boundary. Every sibling window mode (`event-caller-failure-count`, `stranded-check-count`) already anchored on `NOW`; `list-runs` was the outlier. | No user-facing impact (`brew install` reads `Formula/`, not the patrol suite); the red is the battery's own fixture expiring, not a product change. Fix per [Immediate Triage step 23](./immediate_triage.md): pin the clock (`NOW="<fixture day> <time> UTC"`) with the mode anchored on the shared `now` clock, plus the anchoring regression case (a pinned PAST clock with a narrow window) so a quiet revert to the wall clock fails immediately. Never bump `LOOKBACK_HOURS` to push the fuse out and never delete the failing case. Close the tracker on the first green `Validate Formulae` run on `main`. |
| `actionlint` → `path filters cover invoked files` (and `Validate Formulae` → `unit tests + drift check` on its Python arm) fails with a `contributing-count-drift:` banner naming ``CONTRIBUTING.md says N, the suite holds M`` where M is N±1 on a merge commit of two cleanly-merged, individually green PRs, each of which added or removed a `scripts/test_*.py` or `test_*.sh` suite | The twin-landing count race, not a defect in either PR: both PRs were cut from the same parent and each carried CONTRIBUTING.md's local-gates count to parent+1 for its own suite, so each PR's own gate run saw only its own suite and passed, while the merged `main` holds both new suites (M = parent+2). Fired twice: on the gate's first wired day ([#970](https://github.com/kubestellar/homebrew-tap/pull/970) at 04:09:40Z and [#991](https://github.com/kubestellar/homebrew-tap/pull/991) at 04:10:40Z, 2026-12-13, run [49065275590](https://github.com/kubestellar/homebrew-tap/actions/runs/49065275590), tracker [#995](https://github.com/kubestellar/homebrew-tap/issues/995), fixed by [#994](https://github.com/kubestellar/homebrew-tap/pull/994) carrying 776→857), and on 2026-12-31 ([#1281](https://github.com/kubestellar/homebrew-tap/pull/1281) at 04:26:19Z and [#1284](https://github.com/kubestellar/homebrew-tap/pull/1284) at 04:27:18Z, 59 seconds apart, runs [52901357695](https://github.com/kubestellar/homebrew-tap/actions/runs/52901357695) and [52901357660](https://github.com/kubestellar/homebrew-tap/actions/runs/52901357660), trackers [#1285](https://github.com/kubestellar/homebrew-tap/issues/1285) and [#1286](https://github.com/kubestellar/homebrew-tap/issues/1286), fixed by [#1287](https://github.com/kubestellar/homebrew-tap/pull/1287) carrying 1427→1428). The same merge-of-green-PRs shape fired for the file-size ratchet's seed race (row above). | No user-facing impact (`brew install` reads `Formula/`, not CONTRIBUTING.md); the red is the gate reporting a fact. Write M, not N, into the local-gates comment with a refreshed as-of date, in one PR (the [#1287](https://github.com/kubestellar/homebrew-tap/pull/1287) shape); do not change the gate to make a count pass - both directions fail by design. Follow [Immediate Triage step 12](./immediate_triage.md) for the full ladder; close each auto-filed tracker on the first green run of its workflow on `main` (for `Validate Formulae` that may be the next scheduled 07:43 UTC slot when the repair PR touched only CONTRIBUTING.md, which is in `actionlint`'s path filters but not `validate-formulae`'s). |

## Notes

- **Keeping the coverage lists honest: the failure-signal drift gate.**
  The three lists this runbook's When-to-Use section, the alert
  workflow's `on.workflow_run.workflows:` watch list and
  `docs/slo.md`'s alert-watch paragraph describe are hand-maintained,
  and four landed changes (#441, #551, #620, #926) each shipped a gap
  between them found only by hand. `scripts/
  test_scheduled_workflow_failure_signal_drift.py` (issue #932, the
  tap instance of the class ruled on in
  kubestellar/console-marketplace#1200) derives the scheduled-workflow
  set from the workflow tree and checks all three lists against it in
  both directions, so the next unwatched scheduled workflow fails (or,
  during the grace period, warns) in its own PR instead of shipping
  silently. It runs in the `validate-formulae.yml` unit-test step via
  the standard `test_*.py` glob — with one caveat
  ([#939](https://github.com/kubestellar/homebrew-tap/issues/939)):
  that job is gated on PRs by the dorny `detect-changes` filter, which
  carries no `.github/workflows/**` entry, so a workflow-file-only
  PR (the instance-five shape) skips it and merges without seeing the
  verdict; such a change reaches the gate only on the daily scheduled
  run or the post-merge push. The #939 fix is to also run this suite
  from `actionlint.yml`'s `workflow-paths` job (the job that always
  runs on workflow-file PRs; both suites are stdlib-only, so no
  dependency install is needed), and the suite derives its caveat
  from both surfaces, so the wiring PR that lands the step must drop
  this caveat in the same change. **It is enforcing** (it ran
  warning-only for its grace period per the owner ruling on that
  proposal, then flipped on 2026-12-10 after surviving a green
  release window - the scheduled 07:48 UTC run and the 08:31 UTC
  main-push run both green): a
  `scheduled-workflow failure-signal drift gate` failure in
  that step's log means a list and the tree disagree -
  add the missing display name to the watch list and the lockstep
  edits the invariants suite and `docs/slo.md` paragraph pin (the
  #926 landing is the worked example). The `WARNING_ONLY = False`
  constant in the suite records the completed enforcement step.
- The alert workflow only fires for `schedule`/`workflow_dispatch` events (for
  `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Stale Issues`,
  `actionlint`) or `main`-branch runs (for `Homebrew CI`, `Validate Formulae`)
  — pull-request failures are already visible via the PR's own status checks
  and do not need a duplicate issue. The one exception is the
  [`pull_request_target` `startup_failure` burst
  class](./incident_class_correlated.md)
  above: those runs produce no check run at all, so neither the PR's status
  rollup nor the alert workflow shows them. On 2026-12-04 that blindness was
  total for a full day (22/22 runs here, 100% of sibling runs too), detected
  only by an operator querying the Actions API — which is exactly what the
  [`startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml)
  patrol that response step 4 proposed now automates: since it landed, a
  daily scheduled run queries the Actions API for `startup_failure` runs
  over a 26-hour lookback and files a deduplicated `workflow-failure`
  issue, so the burst class is no longer blind.
- No runtime backend or metrics exporter is added by this mechanism; it is a
  GitHub Actions `workflow_run` → `gh issue create`/`comment` job only, per the
  no-backend-configured scope of this repository (see `docs/slo.md`).
