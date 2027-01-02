## SLOs (Service Level Objectives) - alert-coverage gaps and formula currency

- **Alert-coverage gap for `pull_request_target` `startup_failure` bursts
  (was unalerted; now patrolled):** correlated
  `pull_request_target` `startup_failure` bursts (all four such workflows
  failing with zero jobs, zero check runs and 404 logs on one PR event,
  while every `pull_request`-triggered workflow on the same head SHA stays
  green) were **not alerted on** from first observation until the
  scheduled Actions-API patrol landed
  ([`startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml),
  which files a deduplicated `workflow-failure` issue from a daily
  26-hour-lookback query of the Actions API). The patrol is detection
  only; classification still follows the runbook's response ladder
  (verify the signature, corroborate against siblings, no workflow churn
  on an externally correlated burst). First
  observed in this repository on 2026-12-04 06:43:51 UTC on
  PR [#807](https://github.com/kubestellar/homebrew-tap/pull/807)'s head;
  the event did not stay a short transient — **every** `pull_request_target`
  run that day failed (22 of 22 in this repository, 06:43:51Z through at
  least 12:44:26Z), same-minute correlated with sibling `kubestellar/*`
  repositories across an org-wide window that began at 02:54:36Z, ran past
  12:46Z, and hit 100% of checked sibling runs too — an external condition
  on GitHub's privileged dispatch path, not a repo-local defect (evidence
  and the response ladder:
  [Scheduled Workflow Failure Runbook — incident
  class](../../runbooks/scheduled-workflow-failure/incident_class_correlated.md)).
  Merge safety was never at risk (both required checks run on
  `pull_request` and were green on every affected head), so the cost of the
  gap is misdirected triage time, not user impact — and paging on every
  external burst would alert on a condition this repository cannot act on
  beyond the runbook's response steps. The runbook names the exact
  escalation criterion for proposing detection (a burst recurring at a rate
  that materially delays PR processing — crossed by the full-day,
  100%-failure 2026-12-04 event, on which the PR-title check, greetings and
  both Copilot conveniences ran on zero PR events) and records the
  constraint proven in
  [kubestellar/console-kb#3980](https://github.com/kubestellar/console-kb/issues/3980):
  a `workflow_run`-triggered arm in
  [`scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  can never observe these runs (GitHub does not start the downstream run for
  a `startup_failure` source), so the only viable detector is a scheduled
  Actions-API patrol, which lives under `.github/workflows/` and needs a
  workflows-capable lane or maintainer to land. That patrol has since
  landed as
  [`startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml)
  (daily 08:13 UTC, 26-hour lookback, deduplicated `workflow-failure`
  issue), so the gap entry above records the pre-patrol state and the
  constraint that ruled out the `workflow_run`-arm alternative; the
  patrol's query, window filter and body rendering are regression-tested
  in `scripts/startup_failure_patrol.sh`
  (`scripts/test_startup_failure_patrol.list-runs.sh`, the split family
  part that carries them). One property of that
  coverage is worth reading before relying on it during a burst: the
  26-hour lookback is measured **from run time**, so the patrol's record
  of a burst is only as complete as its own run cadence — every day the
  patrol does not run (a failed run, a dead schedule, a fix awaiting the
  next cron) permanently drops that day's pre-~06:13 UTC runs from every
  future window. On 2026-12-05 the patrol's first scheduled run failed
  before its first step (mistyped action pin, #842) and the fix
  (PR #843) was not followed by a `workflow_dispatch` run, so the last 17
  in-class runs of the 2026-12-04 outage will never appear in any
  auto-filed burst issue. The patrol's first completed run (2026-12-06
  08:19 UTC, filing #867) then demonstrated both halves of the property
  in one day: it detected the live recurrence (112 in-class runs across
  17 branches, still externally correlated), and it also showed what the
  missing dispatch cost: the 65 in-class runs between the #843 fix and
  that cron sat unwatched by the only detector for ~19.5 hours because
  the fix was again left to the next cron rather than dispatched (the
  runbook's 2026-12-06 recurrence record carries both figures). The
  runbook's Closing the Loop section carries the dispatch-and-verify
  rule that prevents a recurrence; the 2026-12-06 event is its first
  recorded violation. The burst itself ended **2026-12-09** by
  root-cause remedy (repository Actions policy 28097 re-allowing
  `pull_request_target`; first healthy start 15:38:49Z, first
  `success` 16:38:00Z, last in-class run 14:54:44Z), the owner closed
  the count-record tracker #906 at 15:40:12Z on that evidence, and the
  record is finalized, not rotated: no successor tracker is open, the
  2026-12-10 patrol files a fifth tracker for the burst's tail
  (expected, not a regression), and the first clean window is the
  2026-12-11 08:13 UTC run (the runbook's fifth-day record carries the
  boundary runs and the close-audit ruling).
- **Alert-coverage gap for weekly workflows that stop running (was
  unwatched; script half landed, now wired):** four workflows in
  this repository run on a weekly cron — `codeql.yml` (Mon 04:00 UTC),
  `scorecard.yml` (Mon 06:00), `fuzz.yml` (Mon 08:00) and `actionlint.yml`
  (Mon 12:00) — and the scheduled-workflow-failure alert fires only on
  `workflow_run` `completed` events. A weekly workflow that stops
  triggering entirely (disabled in the Actions UI, `schedule:` dropped in
  a refactor, or GitHub's 60-day scheduled-workflow inactivity
  auto-disable) produces zero events, so the alert cannot see it; the
  canary's 24h liveness check watches only
  `scheduled-workflow-failure-issue.yml` itself (and the patrol since
  the #837 wiring landed — both near-daily); and this document's
  "fraction of scheduled runs that succeed" SLI is vacuous with no runs
  in the denominator. A weekly period also means up to seven days of
  blindness before a human could even suspect the loss. The historical
  instance: `actionlint.yml`'s weekly schedule landed Sunday 2026-09-20
  ([#517](https://github.com/kubestellar/homebrew-tap/pull/517)) and its
  first scheduled run was 2026-09-28 — the missing Monday produced no
  signal anywhere, and only a later audit reading the run history
  noticed. `scripts/workflow_failure_notify.sh` gained the tested
  `weekly-stale` / `weekly-stale-body` modes (pinned by
  `scripts/test_workflow_failure_notify_weekly_stale.sh`, red-first
  verified): `weekly-stale` resolves one weekly workflow's newest run of
  any event and prints a single `verdict=fresh|stale  age_hours=<A>
  limit_hours=<P+G>  created_at=<ISO>` line (period default 168h + 60h
  grace; a failed query is fatal, exit 1, never a verdict; a workflow
  with no runs at all prints `stale` with `age_hours=unknown`, never
  fresh), and `weekly-stale-body` renders the single-line alarm body
  carrying the weekly-cadence context. The modes are invoked by the canary: the
  `Check weekly workflows are not stale` step in
  `.github/workflows/alert-canary.yml` (the natural home: it is already
  the daily watchdog, and a fresh-check on all four files costs four
  API calls in the same run) resolves each of the four files' verdict
  and files or comments on a deduplicated per-file tracker when the
  verdict is stale, so a canary run's log carries all four
  `verdict=` lines. Since
  [#1273](https://github.com/kubestellar/homebrew-tap/issues/1273) the
  same step also watches the three daily-cron workflows
  (`brew-ci.yml`, `validate-formulae.yml`, `stale.yml`) through the
  mode's `PERIOD_HOURS`/`GRACE_HOURS` env at 24h + 36h — the
  two-periods-at-most rule this table's weekly rows use, scaled to the
  daily cadence — because a daily workflow that stops triggering is
  invisible to the same `workflow_run` arm (zero events, zero signal)
  and `brew-ci.yml`/`validate-formulae.yml` carry this repository's
  artifact-drift detection; a canary run's log therefore carries seven
  `verdict=` lines.
- **Formula currency** (the missed-update direction of channel
  integrity, issue
  [#1128](https://github.com/kubestellar/homebrew-tap/issues/1128)) has
  its detector script half:
  `scripts/check_formula_currency.py` (regression-tested in
  `scripts/test_check_formula_currency.py`, 37 cases) compares every
  formula's pinned `version` - read through
  `scripts/formula_parser.py`, the single `.rb` parsing owner this
  repository mandates - against its upstream repository's newest
  stable (non-prerelease, non-nightly) releases, queried through the
  read-only GitHub API with the same `subprocess.run` touchpoint
  `scripts/lib_burst_api_walk.py`'s `_gh_api` established, one query
  per distinct upstream repository. A formula more than one stable
  release behind (the threshold absorbing the same-day publish lag
  the git history shows; `BEHIND_THRESHOLD`, default 1) is the stale
  verdict: the release exists, the artifacts exist, and the
  brew-publish leg that should have landed the formula commit
  silently did not - the direction the nightly-clobber postmortem's
  detection findings name for the channel that never even had the
  WARN ("wrong content lands" is `validate_formulae.py`'s
  non-fatal nightly-channel WARN; "update never lands" is this
  check). Every run emits one bounded `FORMULA_CURRENCY_SUMMARY:`
  line (status/formula_count/stale_count/max_behind/stale_list - no
  exporter, no external data flow) via `scripts/lib_emit_summary.py`,
  the Python owner of the shared `'<PREFIX>: {json}'` contract, and
  the exit polarity is the failed-query-is-fatal rule every detector
  here carries: `ok` exits 0, `stale` exits 1 (a detected state, the
  WARN the issue's detect-and-record-first discipline asks for, not
  a gate regression), and a dead or unparsable query, a truncated
  stable list, a formula from an unmapped upstream or an unmeasurable
  gap exits 1 with `status: query_error` and every count the literal
  `unknown` - never 0 - so an unmeasured window can never read as a
  current one. `scripts/test_formula_currency_doc_drift.py` pins the
  SLI row above to the script and its record in both directions.
  **The workflow half is wired** (issue #1139 landed it): the
  `Check formula currency against upstream releases` step in
  `validate-formulae.yml`'s `unit tests + drift check` job runs the
  detector on the daily `43 7 * * *` schedule and on every
  push/pull_request path that already runs the drift checks - the
  workflow runs daily for exactly this class of time-passing drift,
  and its `permissions: contents: read` covers the releases read.
  The by-hand form stays the between-schedules backstop the doc
  has always taught:
  `python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap`
  (verified live 2026-12-18: `status:"ok"`, `formula_count:3`,
  `max_behind:0` - all three formulae current against
  `v0.9.27`/`v0.4.2`).
- **Alert-coverage gap for the eight event-triggered reusable-caller
  workflows (script half landed, now wired):** `add-help-wanted.yml`
  ("Add Help Wanted Label", `issues: labeled`), `assignment-helper.yml`
  ("Assignment Helper", `issue_comment: created`), `copilot-dco.yml`
  ("Copilot DCO", `pull_request`), `feedback.yml` ("Feedback Wanted",
  `pull_request: closed`), `label-helper.yml` ("Label Helper",
  `issue_comment: created`), `greetings.yml` ("Greetings", `issues` +
  `pull_request_target`), `ai-fix.yml` ("AI Fix with Copilot",
  `issues` + `pull_request_target` + `workflow_dispatch`) and
  `copilot-automation.yml` ("Copilot PR Automation",
  `pull_request_target` + `workflow_dispatch`, the #1294 widening's
  member - its dispatched runs are dropped by the burst projection's
  event-scoped select and by nothing else) delegate
  their entire job body to
  `kubestellar/infra` reusables at pinned SHA `220beeeb`, and every
  startup-failure detector in this repository is structurally blind
  to them: the alert workflow's `workflow_run` arm can never observe
  a `startup_failure` source (GitHub does not start the downstream
  run, the console-kb#3980 constraint), `list-runs` filters to the
  `pull_request_target` burst class by design (an **event-scoped**
  filter — the projection selects `.event == "pull_request_target"`,
  so a dual-trigger caller's `issues`-event runs are dropped exactly
  like a pure event caller's runs, the boundary the
  [#1132](https://github.com/kubestellar/homebrew-tap/issues/1132)
  widening corrected by keying class membership on the event: a
  workflow carrying `pull_request_target` is excluded only when that
  is its sole event trigger, so `greetings.yml` and `ai-fix.yml` are
  table members since the widening, the same class rule the mcp
  (#1716) and console-marketplace (#1440) sibling fixes landed), the
  weekly-stale liveness table watches `schedule:`-bearing files only,
  and the stuck-queued window holds runs that never concluded. The
  class hit this repository on **2026-07-03 01:40–03:15 UTC** — four
  runs (`add-help-wanted` ×2, `assignment-helper` ×2, each concluding
  `startup_failure` with zero jobs) riding the org-wide
  permissions-reshape window console records as its
  [#20190](https://github.com/kubestellar/console/issues/20190)
  instance (88 `feedback` + 39 `label-helper` runs there over 3.25
  days, found by a chance audit, not a detector) — and the same
  June-30..July-3 window held four Greetings `issues`-event
  `startup_failure` runs (2026-06-30T05:12:25Z through
  2026-07-01T21:59:07Z, run ids 28421904595, 28470488157,
  28484478197, 28550492997, each verified zero-job) the five-member
  table counted as zero. Nothing fired here:
  the four runs were found by the Actions-API query the landed mode
  automates. The script half has landed:
  `scripts/startup_failure_patrol.sh`'s `event-caller-failure-count`
  mode (eleven red-first cases plus the e10a warn-arm case in
  `scripts/test_startup_failure_patrol.event-caller.sh`, e1–e11) counts the watch
  table's (`EVENT_CALLER_WATCH_TABLE`) runs concluded
  `startup_failure` in a 26-hour window (`EVENT_CALLER_WINDOW_HOURS`,
  overridable), with both window bounds stated server-side, the name
  filter riding the `--jq` projection, pagination on each page's raw
  count, and a page-cap-exhausted walk fatal — and
  `scripts/test_event_caller_watch_table_doc_drift.py` pins the watch
  table to the eight workflow files in both directions (a deleted
  file leaves a stale entry; an un-enumerated event-triggered infra
  caller lands un-enumerated, and the two dual-trigger members are
  held in the table against a re-application of the old file-scoped
  exclusion). The workflow half has landed too: the
  `Check for event-caller startup failures` step of
  `alert-canary.yml` reads the count and files on a detected window
  with the same dedup and `file-alarm` shape the stuck step carries,
  and the summary record binds the `EVENT_CALLER_*` legs from the
  step's outputs (issue #1110's wiring half). The record legs carry
  the same contract the script half established —
  `scripts/workflow_failure_notify.sh`'s `canary-summary` mode reads
  `EVENT_CALLER_STATUS` / `EVENT_CALLER_RUN_COUNT` /
  `EVENT_CALLER_ACTION` (each defaulting to the literal `unknown`,
  guarded by the vocabulary and status/count and status/action
  coherence checks the stuck legs established, case 20 of
  `scripts/test_workflow_failure_notify_canary_summary.sh`), and
  `scripts/test_canary_summary_event_caller_wiring_doc_drift.py`
  pins both halves to the wired state. The manual triage shape is
  the runbook's 18th numbered triage step
  ([Immediate Triage](../../runbooks/scheduled-workflow-failure/immediate_triage.md)),
  and the by-hand command remains the between-runs backstop. This is
  the tap port of console-kb#4311 / console#26039; the class is
  org-wide because all five files are near-identical across the
  kubestellar repositories (the two dual-trigger members are
  near-identical across the siblings too — docs#8092 is the docs
  instance of the same boundary gap).
- **Alert-canary health** has the same gap shape for the state class
  no conclusion-based arm can see: a **cancelled** run. The
  cross-PR cancellation defect
  ([#1158](https://github.com/kubestellar/homebrew-tap/issues/1158),
  `pr-verifier.yml`'s `github.ref` concurrency group collapsing every
  `pull_request_target` run into one shared group) stranded the
  `Verify PR Title` check on open PRs #1154/#1155 at the 2026-12-21
  07:49Z dependabot burst, and nothing noticed: the canary's failure
  window counts `failure`/`startup_failure` conclusions (a cancelled
  run has neither), the patrol's `list-runs` and
  `event-caller-failure-count` modes filter those same conclusions,
  `stuck-queued-count` holds runs that never concluded, and
  `weekly-stale` reads the newest run's age — which a cancelled
  newest run satisfies as fresh. Seven cross-PR cancellations sat in
  the Actions tab between 2026-10-05 and 2026-12-21 before a manual
  Actions-API analysis found them. The script half has landed:
  `scripts/startup_failure_patrol.sh`'s `stranded-check-count` mode
  (twenty-two red-first cases plus the sc10a warn-arm case in
  `scripts/test_startup_failure_patrol.stranded.sh`, sc1-sc22) counts
  (workflow, head-branch) pairs whose **newest** run concluded
  `cancelled` **and** whose branch still has an **open PR** — the
  same-PR supersede is excluded by construction (the walk is
  newest-first and only a pair's first-seen run counts, so a
  superseded pair's newest run is the green canceller), with both
  window bounds stated server-side, pagination on each page's raw
  count, and a page-cap-exhausted walk fatal. The open-PR resolution
  reads each run's **own head-repository owner** (this repository
  carries thirteen `pull_request_target` runs on fork heads —
  `test/patrol-policy-cutoff` under ChinesePrince07,
  `fix/issue-858` under kr-subh — so resolving a fork head against
  the repository owner would query the wrong owner and silently drop
  the strand), and an octal-shaped or zero
  `STRANDED_CHECK_WINDOW_HOURS` is rejected loudly rather than
  octal-read by the arithmetic. The workflow half is landed: the
  `Check for stranded checks` step of `alert-canary.yml` reads the
  count (the tested stranded-check-count mode) and files on a
  detected window, with `STRANDED_CHECK_STATUS`/
  `STRANDED_CHECK_RUN_COUNT`/`STRANDED_CHECK_ACTION` legs in the
  summary record (the record half landed first: the
  `canary-summary` mode reads the three legs, each defaulting to
  the literal `unknown`, guarded by the vocabulary and
  status/count and status/action coherence checks the stuck legs
  established, case 21 of
  `scripts/test_workflow_failure_notify_canary_summary.sh`), the
  record-side-first order every window family took.
  `scripts/test_stranded_check_wiring_doc_drift.py` held both docs
  to the unwired state in both directions until the step landed,
  and the mode header is held by the fourth site of
  `scripts/test_script_docstring_wiring_doc_drift.py` (the #1152
  class's pin). The manual triage shape is the runbook's 19th
  numbered triage step, and the by-hand command remains the
  between-runs backstop. The structural fix has landed: PR #1159
  (issue #1158) re-keyed `pr-verifier.yml`'s group on the PR
  number, so future bursts no longer cancel across PRs; the mode
  stays as the class's coverage (a re-introduced shared
  `pull_request_target` group, on this workflow or any other,
  strands checks again) and for residue a burst leaves behind.
- **Alert-canary health** has the same gap shape for the state class
  neither a conclusion-based arm nor an age-based liveness read can
  see: a run whose **jobs ran and completed while the run-level
  record never closed** - `status=in_progress`, `conclusion=null`,
  forever. Every conclusion-based detector is blind by construction
  (the alert workflow's `workflow_run` arms fire only on completed
  events such a run never emits, `list-runs` and
  `event-caller-failure-count` query runs that CONCLUDED, and
  `stranded-check-count` filters `cancelled` conclusions), and the
  weekly-stale liveness read counts the stuck run's own
  `created_at`/`updated_at` timestamps as freshness (a workflow
  whose runs stick reads as perfectly alive), while
  `stuck-queued-count` scopes to `status=queued`, which a run stuck
  `in_progress` is outside by definition. The worst case is a
  PR-gating workflow stuck this way: the check sits pending on the
  PR forever WITH green jobs behind it, so the run's own log page
  looks healthy while the merge is silently blocked - strictly worse
  to triage than the queued shape, where at least no job pretends to
  have passed. The class is proven live in the org: console's
  `Label Helper` run
  [30165202220](https://github.com/kubestellar/console/actions/runs/30165202220)
  has sat `in_progress` since 2026-07-25T16:13:43Z while its one and
  only job completed `success` seven seconds after the run was
  created, invisible to console's own hourly stuck-detection patrol
  for five months (console issue
  [#26612](https://github.com/kubestellar/console/issues/26612):
  that patrol queried the runs endpoint without the status filter,
  so it only ever inspected the newest 30 runs - the structural
  blindness the server-side `status=in_progress` filter closes by
  construction). This repository held zero in_progress zombies at
  the mode's landing (verified live), so the coverage is preventive
  for the org-wide class. The script half has landed:
  `scripts/startup_failure_patrol.sh`'s tested
  `stuck-inprogress-count` mode (issue
  [#1251](https://github.com/kubestellar/homebrew-tap/issues/1251),
  the stuck-run family's second member after the queued zombie, the
  console-marketplace [#1544](https://github.com/kubestellar/console-marketplace/issues/1544)
  sibling's shape) counts runs still `in_progress` older than
  `STUCK_INPROGRESS_THRESHOLD_HOURS` (default 6) over the
  server-side `created=*..<before>` window reading the Actions API's
  server-computed `total_count` (`per_page=1`, so a residue set
  larger than any client page still counts exactly - the #846
  page-ceiling class closed by construction), with the
  dead-query-reds-the-detector polarity every mode carries
  (`query_error` exits 1, never a fake zero); the si1-si10 section
  of `scripts/test_startup_failure_patrol.stuck.sh`
  regression-tests it. The workflow half is landed: the
  `Check for stuck in_progress runs` step of
  `alert-canary.yml` reads the count and files on a detected window
  (deduping onto the stable `Workflow failure: run stuck
  in_progress after its jobs completed` tracker title through the
  tested `file-alarm` mode), and the summary record binds the
  `stuck_inprogress_status`/`stuck_inprogress_run_count`/
  `stuck_inprogress_action` legs from the step's outputs (each
  defaulting to the literal `unknown` - never `clean`/`0`/`none` -
  guarded by the vocabulary and status/count and status/action
  coherence checks the stuck legs established, case 22 of
  `scripts/test_workflow_failure_notify_canary_summary.sh`),
  pinned to the wired state in both directions by
  `scripts/test_canary_summary_stuck_inprogress_wiring_doc_drift.py`.
  The manual triage shape is the runbook's 24th numbered triage step
  (the class, the manual check, the 409-terminal-residue cancel
  expectation, and the jobs-endpoint discriminator from the queued
  class: a stuck-inprogress run's jobs completed; a stuck-queued
  run's jobs endpoint reports `total_count: 0`), and the by-hand
  command remains the between-runs backstop:
  `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh stuck-inprogress-count`
  (a non-zero count is the alarm).
- **Alert-canary health** has the same gap shape for the state class
  no conclusion-based arm, no age-based liveness read and no
  status-based window can see: a `main` push whose CI **job failed**
  while its **run-level conclusion is `cancelled`**. The combination
  is invisible to every detector this repository runs: the alert
  workflow's gate reads `workflow_run.conclusion == 'failure'` (a
  cancelled run has neither conclusion the failure arms read), the
  canary's failure window counts `failure`/`startup_failure`
  conclusions (`list-runs` and `event-caller-failure-count` filter
  those same sets), `stranded-check-count` requires an open PR on
  the head branch (a `main` push has none), `weekly-stale` reads the
  newest run's age (a cancelled newest run is fresh), and the stuck
  modes scope to `status=queued`/`status=in_progress` while a
  cancelled run is `status=completed`. The failing job's own
  check-run on the commit reads `failure`, so a human browsing the
  commit sees a red X - but nothing files, comments, or records it.
  The class is not hypothetical: it fires on every stable
  `kubestellar-mcp` release, because `goreleaserbot` pushes the two
  lockstep formulae as two separate commits about two seconds apart,
  and the second push lands inside the first run's window, so the
  shared `${{ github.workflow }}-${{ github.ref }}` concurrency group
  (the #869 fix working as designed) cancels the first run
  mid-flight while its jobs' verdicts stand: runs
  [50584717228](https://github.com/kubestellar/homebrew-tap/actions/runs/50584717228)
  (v0.9.28, 2026-12-20 05:12:41Z) and
  [52061314961](https://github.com/kubestellar/homebrew-tap/actions/runs/52061314961)
  (v0.9.29, 2026-12-27 05:13:10Z), both with `unit tests + drift
  check` = failure (5 lockstep assertions), neither filed anything
  (issue
  [#1266](https://github.com/kubestellar/homebrew-tap/issues/1266)
  records the evidence table). The script half has landed:
  `scripts/startup_failure_patrol.sh`'s tested
  `cancelled-failure-count` mode counts completed runs on `main`
  whose run-level conclusion is `cancelled` while any of their jobs
  concluded `failure`, over the server-side
  `branch=main&created=<since>..<until>`
  window with both bounds stated server-side and the `cancelled`
  conclusion selected client-side in the `--jq` projection
  (`select(.conclusion == "cancelled")`, the stranded-check mode's
  projection discipline for its own conclusion field: the runs
  endpoint does not apply a `conclusion` filter alongside `created`,
  verified live 2026-12-31, so a server-side-only filter there reads
  the page as every main run in the window), pagination on each
  page's raw count, a page-cap-exhausted walk fatal (never a
  truncated clean window, the #846 class's contract), and the
  job-level read as the discriminator: a cancelled run with ZERO
  failing jobs is the legitimate merge-train cancel (the exact noise
  treating every `cancelled` as failure would page on), while a
  cancelled run hiding a failing job is the detected state - the
  cf1-cf12 section of
  `scripts/test_startup_failure_patrol.stuck.sh` regression-tests
  it. The workflow half is landed: the
  `Check for cancelled-but-failing main runs` step of
  `alert-canary.yml` reads the count (the tested
  cancelled-failure-count mode) and files on a detected window
  (deduping onto the stable `Workflow failure: cancelled main run
  hiding a failing job` tracker title through the tested
  `file-alarm` mode), and the summary record binds the
  `cancelled_failure_status`/`cancelled_failure_run_count`/
  `cancelled_failure_action` legs from the step's outputs (each
  defaulting to the literal `unknown` - never `clean`/`0`/`none` -
  guarded by the vocabulary and status/count and status/action
  coherence checks the stuck legs established), pinned to the wired
  state in both directions by
  `scripts/test_canary_summary_cancelled_failure_wiring_doc_drift.py`.
  The manual triage shape is the runbook's 25th numbered triage step
  (the twin-push signature, the second-push check, and the
  tip-commit run as the verdict to read), and the by-hand command
  remains the between-runs backstop:
  `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh cancelled-failure-count`
  (a non-zero count is the alarm).

- **Push/dispatch startup failures** close the last event-shaped
  blind spot in the startup-failure space: a run whose event is
  `push` or `workflow_dispatch` that concluded `startup_failure`
  with zero jobs. No detector this repository ran could see the
  class: the alert workflow's gate reads
  `workflow_run.conclusion == 'failure'` (a different conclusion,
  and the workflow_run arm cannot observe a startup_failure source
  at all — GitHub does not start the downstream run,
  console-kb#3980), the patrol's `list-runs` selects
  `.event == "pull_request_target"` inside its `--jq` projection
  (a push run is dropped by construction),
  `event-caller-failure-count` keys on the watch table's names
  (`OpenSSF Scorecard` is not a member), `weekly-stale` reads the
  newest run of ANY event (a failing push run refreshes the
  freshness signal, so the arm reads verdict=fresh on a workflow
  failing every push), the stuck windows scope to
  `queued`/`in_progress` statuses a completed startup_failure run is
  outside by definition, `stranded-check-count` requires an open PR
  on the head branch (a `main` push has none), and
  `cancelled-failure-count` selects `cancelled` conclusions. The
  class is proven live on this tap: **14 OpenSSF Scorecard
  `push`-event `startup_failure` runs on `main` between
  2026-06-24 and 2026-06-27** (run ids 28124166120 through
  28281451972, every one verified zero-job), filed by nothing and
  ended only by sync PR #137's scorecard.yml permissions reshape —
  the same window that produced the `#945` burst, arriving on
  `push` instead of `pull_request_target`
  ([#1294](https://github.com/kubestellar/homebrew-tap/issues/1294)
  records the class with the full evidence). The script half has
  landed: `scripts/startup_failure_patrol.sh`'s tested
  `push-dispatch-failure-count` mode counts runs with
  `status=startup_failure` and event `push`/`workflow_dispatch`
  over the standard 26-hour window (`PUSH_DISPATCH_WINDOW_HOURS`,
  overridable), excluding `pull_request_target` (already covered by
  `list-runs`) so the two arms partition the startup_failure space
  instead of double-counting it, with both window bounds stated
  server-side, the event filter riding the `--jq` projection,
  pagination on each page's raw count, and a page-cap-exhausted walk
  fatal (never a truncated clean window, the #846 class's contract)
  — the pd1-pd10 section of
  `scripts/test_startup_failure_patrol.push-dispatch.sh`
  regression-tests it. The workflow half is landed: the
  `Check for push/dispatch startup failures` step of
  `alert-canary.yml` reads the count (the tested
  push-dispatch-failure-count mode) and files on a detected window
  (deduping onto the stable `Workflow failure: push or dispatched
  run that never started` tracker title through the tested
  `file-alarm` mode), and the summary record binds the
  `push_dispatch_status`/`push_dispatch_run_count`/
  `push_dispatch_action` legs from the step's outputs (each
  defaulting to the literal `unknown` - never `clean`/`0`/`none` -
  guarded by the vocabulary and status/count and status/action
  coherence checks the stuck legs established), pinned to the wired
  state in both directions by
  `scripts/test_canary_summary_push_dispatch_wiring_doc_drift.py`.
  The same issue's second member is the dispatched
  `copilot-automation.yml` run (a `pull_request_target`-only caller
  whose dispatch runs the burst projection drops): the #1294
  widening added that workflow to `EVENT_CALLER_WATCH_TABLE` (eight
  members) and corrected the drift suite's `_prt_only` boundary to
  treat a `workflow_dispatch` trigger as breaking prt-only, the same
  correction the mcp sibling's `prt_only_events` rule needs. The
  manual triage shape is the runbook's 27th numbered triage step,
  and the by-hand command remains the between-runs backstop:
  `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh push-dispatch-failure-count`
  (a non-zero count is the alarm).
