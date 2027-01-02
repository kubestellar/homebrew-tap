# Changelog

All notable changes to the KubeStellar Homebrew Tap are documented in
this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
every pull request ships one fragment under `changelog.d/`
(`<category>-<slug>.md`, categories `added`, `changed`, `fixed`,
`improved`, `removed`, `security`, body as bullets or prose only - no
intra-file section headers) and the fragment is folded into the
`[Unreleased]` section below by `python3 scripts/assemble_changelog.py`
(the consumer half of the convention #1003 adopted; the fragment rule
is stated in CONTRIBUTING.md). The `--check` mode of the same script
is the CI drift gate: a PR that lands fragments without folding them
reddens `unit tests + drift check` in `Validate Formulae`.

This tap distributes formulae whose versions, URLs and checksums are
synchronized by GoReleaser on every upstream release, so the curated
record below tracks the tap's own tooling, gates and documentation
rather than formula version bumps (those ride the auto-generated
formula commits).

## [Unreleased]

### Added
- `scripts/patrol-modes/stuck-inprogress-count.sh`: the finished-jobs residue detector (the stuck-run family's second member). A run whose jobs ran and completed while the run-level record never closed sits `in_progress` with `conclusion=null` forever - no completed event, no conclusion, and it updates the timestamps the liveness arms read as freshness, so every conclusion-based and age-based detector is blind to it while a PR-gating check it holds shows green jobs behind a pending merge block. The class is proven live in the org (console's Label Helper run 30165202220, stuck in_progress since 2026-07-25 with its one job green seven seconds in, invisible to console's status-filter-less patrol for five months - console #26612; the console-marketplace sibling landed the same mode first, its #1544). This tap held zero such runs at landing, so the coverage is preventive. The mode counts runs still `in_progress` older than `STUCK_INPROGRESS_THRESHOLD_HOURS` (default 6) over the server-side `created=*..<before>` window reading the API's server-computed `total_count`, with the dead-query-reds-the-detector polarity every mode carries; the si1-si10 section of `scripts/test_startup_failure_patrol.stuck.sh` regression-tests it, the mode-arm lockstep gate holds the dispatch's three sites together, the runbook gains a 24th numbered triage step (manual check, the 409-terminal-residue cancel expectation, the jobs-endpoint discriminator from the queued class), and `scripts/test_stuck_inprogress_wiring_doc_drift.py` plus the fifth docstring-wiring site hold the runbook paragraph and the mode header to the unwired state in both directions - the alarm step in `alert-canary.yml` needs a workflows-capable lane or a maintainer, the same two-half shape the stuck-queued detector took. The class's `docs/slo.md` entry is deliberately deferred: that file sits at its file-size-ratchet ceiling (1550 lines, zero headroom), so the coverage record lives single-sourced in the runbook step until the doc's split lands.
- `runbooks/scheduled-workflow-failure/immediate_triage.md`: the
  run-that-never-starts paragraph the stuck-queued alarm body has
  pointed at since the #978 wiring (issue #1055: the pointer named a
  paragraph that was never written - `git log --all -S` finds the
  phrase only in `alert-canary.yml` itself, and the file it names
  became a 17-line redirect stub in #1050's split). A 17th numbered
  triage step now writes the class (a run `queued` with zero jobs,
  no conclusion, no events, invisible to every conclusion-based
  detector), the alarm (the canary's stuck step,
  `STUCK_THRESHOLD_HOURS` default 6, the deduplicated tracker title),
  the response (the two API commands the alarm body inlines, and why
  the cancel is a maintainer step - agent tokens are denied the
  Actions write endpoints), and the record legs to read
  (`stuck_status`/`stuck_run_count`/`stuck_action`, the `query_error`
  polarity that never reads as a fake zero, the #1019 action-leg
  contract). `scripts/test_stuck_alarm_runbook_target_doc_drift.py`
  pins the alarm body's pointer and its runbook target together in
  both directions: while the pointer exists the paragraph must carry
  the class, the response, the threshold and the record legs; a
  reworded pointer trips the suite's state-decided test so the pin
  cannot silently go stale behind a workflow edit. The workflow half
  (repointing the alarm body's `See runbooks/` text at the split
  page's exact anchor) needs a workflows-capable lane; the paragraph
  landing makes the existing pointer resolve honestly through the
  stub's index, so that half is polish, not a prerequisite.
- `.github/workflows/actionlint.yml`: the `workflow-paths` job now
  runs `python3 scripts/check_contributing_count_drift.py` as a
  sibling step after the pr-filter-parity gate, and `CONTRIBUTING.md`
  joined the workflow's `on.push.paths` and `on.pull_request.paths`
  filters. Until now the count-drift gate's only CI surface was its
  regression suite's real-repo test (validate-formulae.yml's unittest
  discovery: every PR, every push touching `scripts/test_*.py`, and
  the daily schedule), so a `CONTRIBUTING.md`-only push to `main`
  that drifted the count reddenend nothing until the next daily run
  - the exact gap issue #971's spec 4 names (the wiring was deferred
  until #970 merged because the step runs a script that only existed
  on that PR's branch). The actionlint job runs on every
  workflow-file PR and on the weekly catch-all schedule, so the gate
  now covers main-side doc-only pushes immediately. The step text is
  the verbatim spec from #971; `scripts/check_workflow_paths.py` and
  its `--pr-filter-parity` mode both exit 0 on the edited workflow
  (the step's script is covered by the existing `scripts/**` path
  entry, and `CONTRIBUTING.md` is an additive trigger entry no gate
  forbids).
- `CONTRIBUTING.md`: no net change. The branch's first push carried
  the count to 800 (the then-live main suite) so the new step passed
  on its own wiring PR; main has since moved through PR #994's merge
  (which carries the same sentence to the post-#991+#993-suite total
  857), so this branch now merges main in and keeps main's 857 - the
  drift gate exits 0 on the merged tree either way, and the wiring
  step is the change that matters.
- `.github/workflows/actionlint.yml`: the `workflow-paths` job now runs
  `python3 scripts/check_workflow_mode_env.py` as a sibling step after
  the count-drift gate. Until now the mode-env gate's only CI surface
  was its regression suite's real-repo test (validate-formulae.yml's
  unittest discovery: every PR, every push touching `scripts/test_*.py`,
  and the daily schedule), so a workflow-file-only push to `main` that
  added an unbound `require` reddenend nothing until the next daily run
  - the exact gap issue #989's wiring spec names (the wiring was
  deferred until PR #991 merged because the step runs a script that
  only existed on that PR's branch). The actionlint job runs on every
  workflow-file PR and push to `main`, plus the weekly catch-all
  schedule, so the gate now covers workflow-file changes at PR time.
  The step text follows the spec recorded on #989 by the architect
  lane's park withdrawal; `scripts/check_workflow_mode_env.py` reports
  `workflow mode-env gate: OK` on today's tree, so the wiring cannot
  redden main (verified read-only on the pre-change tree). The script
  is covered by the existing `scripts/**` path entry, and the path
  filter, timeout, action-pin and concurrency gates all exit 0 on the
  edited workflow.
- `.github/workflows/scheduled-workflow-failure-issue.yml`: `Alert
  Workflow Canary` joins `on.workflow_run.workflows:` (with a header
  comment recording the #926 reasoning), so the canary's own red runs
  now file `Workflow failure: Alert Workflow Canary` through the same
  deduplicated pipeline every other watched workflow uses. Loop-free
  by construction: the canary observes the alert workflow through an
  Actions-API run-count query, not a `workflow_run` trigger, so a
  canary completion cannot re-trigger the canary, and the alert
  workflow does not list itself (the #708/#709 self-watch loop).
- `scripts/test_scheduled_workflow_failure_issue_invariants.py`:
  `EXPECTED_WATCHED_WORKFLOWS` and the module docstring carry the 9th
  name with a comment citing #926.
- `scripts/test_alert_canary_watch_wiring_doc_drift.py` (new): a
  both-directions doc-drift suite pinning the canary-watch coverage
  claim to `scheduled-workflow-failure-issue.yml`'s actual
  `workflow_run.workflows:` list - green while `Alert Workflow
  Canary` is unlisted and both docs carry the accurate pending
  wording, red the moment the list entry lands without its doc
  flips (runbook dead-query paragraph, SLO alert-watch paragraph).
- `scripts/lib_wiring_doc_drift.py`: `read_watch_list_state()`, the
  fourth family reader - decides the wiring state from the
  alert-issue workflow's non-comment list lines instead of a mode
  invocation in `alert-canary.yml`, the reverse-direction detection
  this entry needs.
- `docs/slo.md`: the alert-watch paragraph now names
  `Alert Workflow Canary` in the watched list with the reason (the
  canary cannot safely watch itself, #708's self-listing loop, so the
  alert workflow is the reverse-direction observer) and the count
  flips from eight to nine.
- `runbooks/scheduled-workflow-failure.md`: the dead-query paragraph
  flips to the wired statement (a red `Alert Workflow Canary` run now
  files `Workflow failure: Alert Workflow Canary` through the same
  pipeline), keeping the dead-query diagnostic guidance and recording
  that the no-runs alarm firing both watchers files two issues,
  correctly (two distinct facts, each deduplicated to one open
  issue); the Applies-to line and the When-to-Use trigger bullet gain
  the canary.
- `scripts/test_workflow_failure_notify_canary_summary.sh`: its header
  comment's "alert for eight watched workflows" becomes nine.
- The canary is the last watcher in this repository's alerting chain:
it is the only detector for the alert workflow stopping triggering,
and its dead-query mode (`canary-run-count` exit 1 on a failed
`gh api` call, before any issue is considered) is a red run with no
issue filed anywhere - invisible to the alert workflow's own watch
list (the canary is not in it), to the patrol (a step-level failure
started its jobs, so it is not in the `startup_failure` class), and
to the next day's canary run (which queries the alert workflow, not
itself). The canary cannot watch itself (#708's self-listing loop),
but the reverse direction - the alert workflow watching the canary -
is loop-free and was simply never wired (#926 specs the one-line
list entry for a workflows-capable lane). The canary had run 60
times since landing, all green, so the gap never fired - the worst
property of a watchdog blind spot, since the first live instance is
the day the whole alerting layer's liveness signal dies silently.
- This PR lands both halves: the record half (the drift suite plus the
pending wording that stated the gap) and, from the workflows-capable
lane, the list entry with its lockstep flips. Red-first verified
both directions: with the two doc edits stashed and the list entry
in place, 2 of 4 suite cases fail; restored, all pass; with only the
record half on the pristine tree, the suite passes in the correct
pending direction.
- The canary's no-runs alarm path exits 1 by design after filing its
own issue; once watched, that same red run also makes the alert
workflow file `Workflow failure: Alert Workflow Canary`. Two issues
from one event is correct, not a defect: they record two distinct
facts, each deduplicated to one open issue by the existing pipeline.
- A canary that stops **triggering entirely** (GitHub's 60-day
scheduled-workflow inactivity auto-disable, a dropped `schedule:`)
still files nothing: a never-started run produces no `workflow_run`
completion to see. That residual needs the #837 shape (a run-count
liveness check from a different scheduled workflow) and is
deliberately out of scope here.
- `scripts/check_burst_tracker_closes.py`: a third mode,
  `--audit-all-titles REPOSITORY`, extends the close audit to every
  other `Workflow failure:` tracker title (issue #993's enforcement
  half - the burst audit above it judges exactly one title, so the
  keyword ban had no mechanical enforcement for any other auto-filed
  tracker). For each such tracker the audit resolves the named
  workflow from the repository's workflow listing, reads the runs of
  that workflow created at or after the fix the close rode (the
  commit recorded on the close event - the squash commit for a
  squash-merged keyword PR, the PR head for a merge-commit PR - else
  the referenced event at the close second, else the close instant
  itself), and rules the close compliant only when a run of the
  workflow **concluded success at or after the fix**, or when the
  owner left a ruling comment on the timeline (the same
  `OWNER`/`MEMBER` association evidence the burst audit accepts).
  A close with zero runs at or after the fix - the #983/#985 shape
  the issue filed: #983 closed two seconds after PR #984 merged and
  #985 one second after PR #986, with zero runs of either workflow
  at the fix SHA - and a close whose runs exist but none succeeded
  are both reported as violations. A tracker whose named workflow no
  longer resolves (renamed or deleted after filing) is reported as a
  violation with the resolution gap named, never silently skipped.
  The verifying-run read passes the conclusion server-side
  (`status=success`, one run body), so the boolean answer cannot be
  truncated by a page boundary; the mode carries the same
  report-and-exit-0 polarity as the burst audit (violations are
  recorded facts; only a dead query exits 1), the same
  `AUDIT_SUMMARY` record shape under `--summary`, and its own
  verdict-line prefix (`tracker close audit:`).
- `.github/workflows/startup-failure-patrol.yml`: the patrol's
  "Audit closed burst trackers" step now runs the second mode after
  the burst read (`--summary --audit-all-titles "$REPOSITORY"`, the
  same `if:` guard), so every successful patrol run observes both
  contracts and both `AUDIT_SUMMARY` records land in one step's log.
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  section gains the all-titles audit's paragraph - the compliance
  rule, the owner-ruling escape hatch, the unresolvable-workflow
  rule, the server-side conclusion filter, the polarity, and the
  verdict-line prefix - beside the burst audit's own paragraph.
- `scripts/test_check_burst_tracker_closes.py`: thirty-six new
  regression checks (80 -> 116 in this suite) - the pure
  classifier's eight shapes (zero-run keyword close,
  runs-but-none-succeeded, verified, open-not-judged, owner-ruling,
  human-close-without-runs, unreadable-commit, unknown-count), the
  title resolver's four (prefix, burst-title exclusion, non-matching,
  bare prefix), the live walk's (both Dec-12 closes reported with
  their merge commits named, the burst title excluded from the walk,
  the CLI's report-and-exit-0 with the record, the
  unresolvable-workflow report, the open-tracker pass-through and
  the CLI verdict line for a tracker still open awaiting its
  verifying run (the print loop's `{closed_at}` on a verdict the
  walk emits without a close instant - the crash shape the
  walk-level test alone could not reach), the
  dead-query exit 1, the full-page workflow-listing refusal), and
  the coverage-floor additions the 100% gate enforces: the
  `_gh_api` envelope unwrapping (both Actions envelopes, bare
  array, scalar, dict-without-envelope-keys), the listing walk's
  dedup and prefix shapes, the workflow-name resolution's
  directoryless-path and empty-path shapes, the count read's four
  failure modes, the events and comments full-page refusals, the OK
  verdict line without `--summary`, the no-trackers branch with and
  without the record, the query_error record, and the defensive
  bare-prefix skip. Red-first verified: with the script change
  stashed, the new dependent checks fail; restored, the suite is
  green and the module's coverage is 100% (statements and branches)
  under the gate's include list.
- `scripts/test_patrol_fix_verification_doc_drift.py`: six new pins
  holding the runbook's all-titles paragraph to its rule sentences
  and the patrol workflow to the second mode's invocation (29 -> 35),
  the same wiring-pair discipline the burst audit's own pins carry.
- Issue
  [#993](https://github.com/kubestellar/homebrew-tap/issues/993):
  the Closing the Loop keyword ban widened to "ANY PR kind" on
  2026-12-07 (#897) and fired twice more on 2026-12-12 - both of
  that morning's auto-filed trackers closed by `Closes` keywords in
  their fix PRs at merge time, with zero runs of either workflow at
  the fix SHA. The ban's only mechanical enforcement
  (`check_burst_tracker_closes.py --audit`) judged the burst-tracker
  title alone, so neither close had an observer. The runbook record
  (landed with #994) is the receipt; this mode is the observer: the
  next such close is reported on the next patrol run instead of
  waiting for a human to notice a tracker that closed two seconds
  after a merge. Verified live against the repository before
  landing: the mode reads 19 non-burst trackers and reports exactly
  the two 2026-12-12 keyword closes as the only violations - the
  record and the audit now agree.
- `scripts/check_burst_tracker_closes.py`: the live `--audit` mode
  gained a `--summary` flag that emits one bounded
  `AUDIT_SUMMARY: {status,tracker_count,close_count,violation_count}`
  line via `scripts/lib_emit_summary.py` (the Python owner of the
  shared `'<PREFIX>: {json}'` wire contract), plus the generic
  `$GITHUB_STEP_SUMMARY` table when that variable is set. The record
  distinguishes a successful read with reported violations
  (`status:"pass"`, exit 0 - violations are recorded facts, not gate
  regressions) from a failed query (`status:"query_error"`, all three
  counts the literal `"unknown"` - never 0 - and exit 1), emitted
  before the exit-status decision so a dead query leaves a grep-able
  record behind. Without the flag, every existing output contract
  (per-close verdict lines, the prose summary line, both exit codes)
  is byte-identical.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `AuditSummaryRecordTests` class (7 tests, red-first verified: with
  the `--summary` handling removed every assertion fails) pinning the
  record on the violations path, the no-trackers path, the dead-query
  path, the flag's additivity (no record without it), the line's
  byte-shape against the shared wire contract, the sys.path-insert
  branch of the lazy import, and the `--selftest`
  path's unchanged stdout. The class subclasses
  `AuditRepositoryTests` for its fixture map, so its 5 inherited
  repository-walk cases re-run under the new name (the suite total is
  63 -> 75, not 63 -> 70).
- `scripts/test_audit_summary_wiring_doc_drift.py`: a new
  wiring-state doc-drift suite (the family's fifth member) holding
  `docs/slo.md`'s AUDIT_SUMMARY entry and the runbook's close-audit
  paragraph to `startup-failure-patrol.yml`'s actual argv, both
  directions: while the workflow passes no `--summary` flag, both
  docs must carry the not-yet wording and their grep-for-the-record
  diagnostics; once the one-word argv edit lands, the pending wording
  must come out in the same PR. Red-first verified both directions
  (5 failures with the doc lines reverted; 4 failures against a
  simulated wired argv).
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the
  matching AUDIT_SUMMARY entries, stating the flag's contract and the
  pending wiring.
- The patrol workflow's "Audit closed burst trackers" step (wired
2026-12-09 by #920) was the last repo script a scheduled workflow runs
with no structured `*_SUMMARY:` outcome record: every sibling in that
job emits one (`PATROL_SUMMARY` for the patrol's own outcome), and the
audit's outcome - trackers walked, closes judged, violations found -
lived only in prose lines a consumer must parse per line. The counts
are load-bearing facts in this repo's records (the runbook's dated
patrol records cite them), and a dead query reds the job with nothing
grep-able left behind. The record closes the every-sibling-emits-one
gap (#544, #726, #730, #735, #811, #829, #839, #865) for the audit
step, script-first: the one-word workflow argv edit
(`... --audit "$REPOSITORY" --summary`) is specced in issue #957 for a
workflows-capable lane, and the new drift suite makes that PR remove
the pending wording in the same change instead of leaving a stale one
behind.
- Refs #957
- `runbooks/scheduled-workflow-failure.md`: the dead-dedup-query triage
  paragraph no longer claims the canary shares the
  failed-query-is-fatal contract. The alert workflow and the patrol read
  the tested `check-existing-issue` mode with a plain capture, so the
  mode's exit 1 reds their jobs - but the canary's two liveness steps
  strip the mode's `issue_number=` line through a `| sed` pipeline, and
  under a GitHub `run:` block's default `bash -e` (no pipefail) a
  pipeline's status is the last command's, so `sed`'s 0 swallows the
  mode's exit 1 (the exact swallow the run-count read in the same step
  was reworked away from in PR #849). A new pending paragraph states
  what actually happens in the canary on a dead dedup query: it reads
  as no-open-issue, the step files a duplicate `workflow-failure`
  issue for an alarm an open issue already tracks, and the run still
  exits 1 - a red run that DID file, the inverse of the
  nothing-was-filed contract the paragraph above it teaches.
- `docs/slo.md`: the Alert-canary health entry now states the dedup
  read's pending state rather than implying the mode's
  failed-query-is-fatal policy reaches the canary.
- `scripts/test_alert_canary_dedup_read_doc_drift.py` (5 checks, new
  suite): pins both docs to `alert-canary.yml`'s actual read shape, in
  both directions - while a canary step still pipes `check-existing-issue`
  into `sed`, the runbook's pending paragraph and the SLO entry's
  pending clause must stay (red-first verified: all five checks fail
  against the pre-change docs); once every read is a plain capture
  (verified against a simulated flip), both pending clauses must drop
  in the same PR that flips the reads. Detection keys on the read
  shape itself (a command substitution piping the mode into `sed`), so
  any future read that reintroduces the swallow re-arms the pending
  branch.
- The `check-existing-issue` mode gained its failed-query-is-fatal policy
on 2026-12-08 (exit 1 on a dead `gh issue list`, never `exists=false`),
and the runbook's triage paragraph landed in the same change teaching
that a red run with `gh issue list failed` in its step log filed
nothing. That contract holds for the two workflows whose steps capture
the mode's output into a variable, but the canary's two liveness steps
read the same mode through a `sed` pipeline, and without pipefail the
pipeline returns `sed`'s 0 - the mode's exit 1 never reaches the step.
The two canary steps therefore kept the exact silent branch the policy
was written to close, and the runbook's triage guidance for them is
inverted: an on-call reader who hits a dead canary dedup query during
an API incident (the moment several workflows fail together) is told
nothing was filed, while the step has just filed a duplicate
workflow-failure issue. The workflow-file fix (flipping the two reads
to the capture-then-strip shape the sibling workflows use) needs a
workflows-capable lane; this change lands the record half - the honest
docs plus the both-directions pin - so the flip PR has a contract to
satisfy and the gap is not invisible until then.
- `startup-failure-patrol.yml`'s "Audit closed burst trackers" step
  now passes `--summary` (issue #971, wiring the script half #957
  landed): every patrol run's log carries the bounded `AUDIT_SUMMARY:`
  record alongside the per-close verdict lines, so a green audit run
  leaves a grep-able outcome behind and a dead query cannot read as a
  clean audit. The flag is additive - exit codes and per-close output
  are byte-identical without it.
- `alert-canary.yml` gained its `Emit canary CI-observability summary`
  step (the wiring half of #839's `canary-summary` mode): an
  `if: always()` final step that reads the alert-liveness and
  patrol-liveness steps' outcomes through their new step ids and
  emits the bounded `CANARY_SUMMARY:` line, so a healthy window, the
  canary's stale alarm condition and a dead query are distinguishable
  in the job log.
- `alert-canary.yml` gained its `Check weekly workflows are not
  stale` step (the wiring half of #877's `weekly-stale` /
  `weekly-stale-body` modes): the four weekly-cron workflows
  (`codeql.yml`, `scorecard.yml`, `fuzz.yml`, `actionlint.yml`) each
  get a fresh/stale verdict on every daily canary run - the
  workflow_run alert fires only on completed runs, so a weekly
  workflow that stops triggering entirely produced no signal anywhere
  - and a stale verdict files or comments on a deduplicated
  per-file `Workflow failure: Weekly liveness: <file>` tracker.
  `age_hours=unknown` (a workflow with no runs at all, the
  most-alarming state) passes the literal through so the alarm body
  renders instead of the body mode's missing-env refusal exiting 1
  with no tracker filed.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md` flipped
  the three entries' pending wording to the live-coverage wording in
  the same change as each wiring act, the doc flip the wiring-state
  suites (`test_audit_summary_wiring_doc_drift.py`,
  `test_canary_summary_wiring_doc_drift.py`,
  `test_weekly_stale_wiring_doc_drift.py`) require in the same PR.
- `scripts/workflow_failure_notify.sh`: the `canary-summary` mode gains
  a `stuck_action` record leg beside the stuck measurement legs - what
  the stuck arm DID about its window (`none` for a measured clean
  window it filed nothing about, `comment` or `issue` when it
  commented on or filed the stuck tracker), defaulting to the literal
  `unknown`, never `none`: the absent binding is not a measured
  did-nothing, the same absent-measurement polarity every leg carries.
  The run-wide `CANARY_ACTION` cannot carry this (no workflow
  expression derives it from the stuck step's filing branches), so a
  stuck run that comments on its tracker recorded `action:"unknown"`
  one second after doing it - the console #25766 record-contract
  class, this repository's 6th sibling instance (console #25766,
  docs #7932, console-kb #4197, kubestellar-mcp #1595,
  console-marketplace #1335). A shared `STUCK_ACTION_VOCABULARY`
  constant (`none|issue|comment|unknown` - no `cancel_clean`: this
  repository's stuck arm has no self-heal sweep) backs a fail-fast
  vocabulary guard and three status/action coherence guards (a clean
  status requires `none`, a stuck status requires a filing action,
  a `query_error` status requires the literal `unknown`), the same
  broken-hand-off class the status/count cross-checks reject.
- `scripts/test_workflow_failure_notify_canary_summary.sh`: case 16 -
  the absent-binding default, the measured-clean and filing records,
  the vocabulary refusal (no record emitted), the three coherence
  refusals, the unknown-status-keeps-any-action one-sided rule, and
  the fully-bound record; the byte-pins and step-summary table pins
  updated to the additive shape (37 shell tests unchanged in count;
  the file's assertions grew within its cases).
- `scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`
  (new, 5 checks): a both-directions wiring-state suite holding the
  workflow half to its recorded unwired state - while no executed
  line of `alert-canary.yml` writes or binds `STUCK_ACTION`, the
  docs must say so; the dead-write arm (a write nothing reads) is
  refused in the unwired state; the `STUCK_ACTION_WIRED` constant
  must flip in the same change that lands the wiring.
- `runbooks/scheduled-workflow-failure.md` and `docs/slo.md`: the
  stuck-action how-to-read (a `stuck_status: stuck` window with
  `stuck_action: unknown` is a missing binding, not a filed-nothing)
  and the workflow half's exact spec (the stuck step's
  `stuck_action=` writes on every non-error exit path, the summary
  step's `STUCK_ACTION` binding), each pinned to the unwired state by
  the new drift suite.
- `CONTRIBUTING.md`: suite count carried 881 -> 886.
- The canary's own record could not say what its stuck arm did. The
record's per-window legs carry measurements
(`stuck_status`/`stuck_run_count`), but the run-wide `action` leg keys
on the alert-liveness window's outcome expression only - no leg says
the stuck arm commented on a tracker, filed one, or filed nothing.
Every sibling fixed exactly this through its own ordinary finding
(console #25766 via #25765, docs #7932 via #7937, console-kb #4197 via
#4198, kubestellar-mcp #1595 via #1597, console-marketplace #1335 via
the folded #1350); this repository's instance is the 6th, verified
live: every canary run's record reads `"action":"unknown"` while the
stuck step's dedup-and-file branch sits unwritten in the summary
step's env map.
- `.github/workflows/alert-canary.yml`: the canary's `Emit canary
  CI-observability summary` step now binds all six record legs issue
  #978's script half added, completing the four-window
  `CANARY_SUMMARY` record. The weekly-liveness step (new `id: weekly`)
  tallies its verdicts into `$GITHUB_OUTPUT`
  (`fresh=`/`stale=`/`error=`, written after the loop so a dead query
  still writes `error >= 1`), the new `Check for stuck queued runs`
  step (id `stuck`, the run-that-never-starts window, invoking the
  tested `stuck-queued-count` mode carried here from #971's branch)
  captures `status=`/`count=` before its alarm branch, and the summary
  step's `env:` binds `WEEKLY_*`/`STUCK_*` from those step ids with
  `PATROL_LIVENESS`'s default flipped from `'skipped'` to `'unknown'`
  (a measured skip is an outcome; an absent binding must not read as
  one). The summary step moved after the two steps it reads, so the
  `steps.<id>.outputs` expressions resolve at its position. A dead
  weekly query (`WEEKLY_ERROR` non-zero) or a stuck `query_error`
  reds the summary step, so an `if: always()` record cannot wash a
  sibling step's red out; a detected state (stale weekly, stuck
  zombie) stays exit 0 with the alarm on the detecting step.
- `scripts/test_canary_summary_legs_wiring_doc_drift.py`: the
  `SUMMARY_STEP_BINDS_ALL_LEGS` pin flipped to `True` in the same
  change, per the recorded-broken-state convention (#25697).
- `docs/slo.md` / `runbooks/scheduled-workflow-failure.md`: the
  "does not yet bind the new legs" pending clauses replaced with the
  wired wording, as the drift suites require.
- `scripts/startup_failure_patrol.sh`,
  `scripts/test_startup_failure_patrol.sh`,
  `scripts/test_stuck_queued_wiring_doc_drift.py`,
  `changelog.d/added-stuck-queued-count-mode.md`: carried from the
  `ops/dec11-stuck-queued-count` branch (#973) so the workflow half's
  stuck step invokes a mode that exists on this tree; #973 remains
  the PR of record for the mode itself.
- `scripts/workflow_failure_notify.sh`'s `canary-summary` mode gained
  the record legs for the canary's three other detector windows
  (issue #978, the record-contract class kubestellar/console#25736
  landed for its patrol): `patrol_liveness` (the env the summary step
  has bound since #972 - before this change the mode never read it, a
  dead hand-off), `weekly_fresh`/`weekly_stale`/`weekly_error` (the
  weekly-liveness step's verdict tallies) and
  `stuck_status`/`stuck_run_count` (the console #25737 shape, for the
  stuck-queued step). Each leg defaults to the literal `unknown` -
  never `success`/`fresh`/`0`/`clean` - when its measurement is not
  bound, so an absent measurement reads as unmeasured, not as
  measured-clean. Exit contract: a dead query on any leg
  (`weekly_error` non-zero, `stuck_status: query_error`) exits 1 so an
  `if: always()` summary step cannot wash a sibling step's red out; a
  detected state (`weekly_stale` non-zero, `stuck_status: stuck`)
  stays an info-level incident marker that exits 0, the same polarity
  the canary's own `stale` carries.
- The record and its `$GITHUB_STEP_SUMMARY` table are additive: a
  caller that binds no new env gets its previous field set plus the
  `unknown` defaults.
- 34 new red-first assertions in
  `scripts/test_workflow_failure_notify_canary_summary.sh` (the
  unbound-legs default, the `PATROL_LIVENESS` dead-hand-off
  regression, the weekly tallies' clean/detected/dead-query/incoherent
  arms, the stuck legs' clean/detected/dead-query/incoherent arms, the
  vocabulary guards, the fully-bound record, and the extended
  step-summary table).
- New drift suite
  `scripts/test_canary_summary_legs_wiring_doc_drift.py`: the
  `#25697` recorded-broken-state pin for the workflow half (the
  weekly step's `$GITHUB_OUTPUT` tally, the stuck step's outputs
  capture and the summary step's env bindings need a workflows-capable
  lane; `SUMMARY_STEP_BINDS_ALL_LEGS` records the absent state and
  flips in the same change that lands them), plus both-direction doc
  pins anchored to the four-window record in `docs/slo.md` and the
  failure runbook.
- One canary run measures four detector windows; the record described
only the first, so a detected window on any other leg read as a clean
canary in the one grep-able line the `CI_OBSERVABILITY` convention
exists to produce. The console sibling (kubestellar/console#25736,
closed by merged PR #25737) is the landed model for the stuck legs and
the pin convention.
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
- `scripts/test_scheduled_workflow_failure_signal_drift.py` (new): the
  failure-signal drift gate, the tap instance of the class ruled on in
  kubestellar/console-marketplace#1200 (issue #932). It derives the
  scheduled-workflow set from the workflow tree (a top-level
  `schedule:` block under `on:`) and checks the three hand-maintained
  failure-signal lists against it in both directions: every scheduled
  workflow's display name is on the alert workflow's
  `on.workflow_run.workflows:` watch list and every watched name maps
  to a real workflow; the invariants suite's
  `EXPECTED_WATCHED_WORKFLOWS` set equals both the watch list and the
  derived set (list and copy cannot drift together); `docs/slo.md`'s
  alert-watch paragraph names every watched workflow and its count
  claim ("all nine watched workflows") matches the tree; the runbook's
  When-to-Use trigger bullets enumerate the scheduled set.
- Lands **warning-only** per the owner ruling on that proposal ("do it,
  as a warning-only gate first (one release), then enforce"): a
  mismatch writes a `::warning::` annotation (via `os.write(2, ...)`,
  which survives `unittest discover --buffer`) and the suite stays
  green; the `WARNING_ONLY = True` constant is the grace-period
  switch, pinned boolean by its own test, and flipping it to `False`
  is the enforcement step once the gate has survived a green release
  window.
- `docs/slo.md`: a "Failure-signal drift health" record bullet joins
  the structured-records list (the gate's existence, warning-only
  state, annotation location and flip condition).
- `runbooks/scheduled-workflow-failure.md`: a "Keeping the coverage
  lists honest" note records the gate, its warning-only state and the
  response path for its annotation (the #1257 lesson from the
  marketplace sibling: a gate with no doc surface leaves a responder
  seeing its warning with nowhere to go).
- The failure-signal wiring for unattended workflows lives in three
hand-maintained places (the alert workflow's watch list, the
invariants suite's hardcoded set plus the runbook's enumeration, and
the SLO doc's alert-watch paragraph with its count claim), none
derived from the tree. Four landed changes each shipped a gap between
them found only by hand after the fact: #441 (the alert workflow
itself watched a hand-listed subset), #551 (actionlint's weekly
schedule landed unwatched), #620 (the main-push arm narrowed to a
2-name subset), #926 (the canary's red runs unwatched until today's
list entry). The next instance - a PR adding a `schedule:` block
without the watch-list edit - merges green on every gate, and its
scheduled failures then file no issue, the pre-#441 blindness. The
ruling on console-marketplace#1200 accepted exactly this gate for
that class (warning-only first, then enforce), and this is the tap's
port of it.
- A PR that adds or removes a `schedule:` block, renames a watched
workflow, drops a name from the runbook's trigger bullets or the SLO
paragraph, edits `EXPECTED_WATCHED_WORKFLOWS` alone, or lets the
watch list drift from the invariants set, sees a
`scheduled-workflow failure-signal drift gate` `::warning::`
annotation in the `validate-formulae.yml` unit-test step's log (the
suite stays green during the grace period); after the enforcement
flip, the same PR fails that step. Red-first verified against ten
mutations (unwatched new scheduled workflow, renamed watched workflow,
dropped runbook name, dropped main-push bullet, dropped `schedule:`
block, staled invariants set, staled SLO count claim, dropped SLO
paragraph name): each trips the warning under `WARNING_ONLY = True`
and fails the suite under `WARNING_ONLY = False`; the pristine tree
is green under both switch states.
- `alert-canary.yml` gained its `Check startup-failure patrol ran in
  last 24h` step: the workflow half of #837, wiring the tested
  `patrol-canary-run-count` / `patrol-canary-body` modes of
  `scripts/workflow_failure_notify.sh` (PR #872) into the daily
  canary run. A patrol that never runs at all is invisible to every
  `workflow_run` arm; this step resolves the patrol's 24h run count
  through the tested mode and, on zero runs, files the same
  deduplicated `Workflow failure: Startup Failure Patrol` issue shape
  the alert workflow's patrol arm files for a failing run, so a dead
  patrol and a failing patrol share one tracker. Pinned by
  `scripts/test_alert_canary_patrol_step_wiring.py` (7 facts, PR
  #917), which arms now that the step exists.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md` flipped
  the patrol-liveness entry from the pending ("the step is not yet
  invoked by any workflow") to the live-coverage wording, the doc
  flip `test_patrol_canary_wiring_doc_drift.py` requires in the same
  change as the wiring act.
- `scripts/test_verify_release_artifacts.sh` gained Case 11: the
  `shasum` fallback arm of `sha256_of()` now has a regression pin.
  The case builds a PATH that carries a real `shasum` and the other
  external commands the script needs but deliberately no
  `sha256sum`, then asserts the full happy path (download, sha256
  match, archive contents check, pass summary) still succeeds
  through the fallback. Red-first verified by breaking the fallback
  (`shasum -a 224`): all three assertions fail; pristine main
  passes. The case skips with a clear message on a machine without
  `shasum` (the same skip shape `test_formula_fuzz.sh` uses for a
  missing `ruby`).
- The kcov shell gate's merged report on main run 49113985314
(97.69% aggregate) lists `verify_release_artifacts.sh` line 81 -
`shasum -a 256 "$1" | awk '{print $1}'` - as zero-execution. Line
by line, 23 of the 24 uncovered lines in that report are kcov
line-attribution artifacts or fixture-copy blind spots with real
behavioral tests behind them; line 81 was the one genuine gap, and
issue #990's artifact list misclassified it. Every CI runner ships
`sha256sum`, so nothing exercised the branch a stock macOS machine
(without coreutils) takes on every invocation: a regression there -
a dropped `-a 256`, a wrong awk field - would land green on every
PR and only surface for a macOS user as a false sha256 mismatch on
a healthy artifact.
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
- All four arms were reported as never-executed by the kcov shell
coverage gate's merged report while the suite passed; each new case
was red-first verified by breaking its arm and confirming the
assertion fails.
- Four shell test files gained one regression case per never-executed
  arm the kcov gate's merged report listed (issue #990, round 2):
  `test_shell_coverage_gate.sh` covers the `--kcov <value>` /
  `--kcov=<value>` parse arms (both spellings consume the flag's
  value; neither falls through to the unknown-argument arm) and the
  no-percent-field merged json exit-5 "could not parse percent_covered"
  path; `test_brew_test_installed.sh` covers the `brew list --formula`
  fallback when `INSTALLED_FORMULAE` is fully unset; `test_unittest_summary.sh`
  covers the `COVERAGE_SOURCE` discovery arm; `test_lib_emit_summary.sh`
  covers the zero-key step-table heading-only append.
- The shell coverage ratchet raised `SHELL_COVERAGE_MIN` 60 -> 80 in
  `.github/workflows/validate-formulae.yml` (issue #990's second
  half): the observed main floor is 82.36% (80.77 on Dec 8, 81.33 on
  Dec 11, 82.36 since), and 80 (not 82) leaves the observed
  run-to-run variance headroom while closing most of the 22-point
  gap. `scripts/shell_coverage_gate.sh`'s header comment, which cites
  the workflow's ratchet value, is updated in the same change.
- The kcov gate's merged report on main showed five executable arms with
zero executions while their suites passed, so a regression in any of
them could not fail a test. One case per arm closes each window with
the file that already covers its siblings. All test-only changes; no
production edits.
- The ratchet raise is the issue's second half: the gate's own header
says "Start at the observed baseline and ratchet up over time", and
the baseline sat 22 points below the observed floor — the gate could
not fail a change that dropped shell coverage by a fifth.
- `scripts/startup_failure_patrol.sh`: gained a `stuck-queued-count`
  mode, the detector for the run-that-never-starts class (a workflow
  run that enters `queued` and never starts: no conclusion, no jobs,
  no events), ported from kubestellar-mcp #1552 and docs #7905. No
  existing detector in this tap can see the class: the alert
  workflow's `workflow_run` arm fires only on completed events, the
  canary's patrol-liveness step counts the patrol's own runs,
  `list-runs` queries runs that concluded `startup_failure`, and the
  weekly-stale modes read the newest run's age - so a stuck run sits
  invisible in the Actions tab forever while a PR-gating workflow
  stuck this way silently blocks its merge with a pending check no
  gate can red. The mode counts runs still `queued` older than
  `STUCK_THRESHOLD_HOURS` (default 6h; this tap's queue latency is
  ~0s) over a server-side `created=*..<before>` window reading the
  Actions API's server-computed `total_count` (`per_page=1`, so a
  queue larger than any client page still counts exactly - the #846
  page-ceiling class closed by construction), prints one
  `run_count=<N>` line with gh's stderr kept out of the count
  (captured to a scratch file, passed back on success, so a gh that
  succeeds while warning cannot read as an unparsable multi-line
  total), and exits 0 whether the count is zero or non-zero (a
  non-zero count is the detected state; the alarm branch belongs to
  the caller) while a failed or unparsable query or a non-numeric
  threshold exits 1 - a dead query can never read as a clean queue.
  This tap holds zero stuck runs today (verified 2026-12-11), so the
  mode is preventive coverage for the burst shape the siblings
  recorded (a 2026-12-07 event left 7 zombies in console, 6 in docs
  and 1 in kubestellar-mcp in one 19:28Z window; console carries 36
  since 2026-03-05, all found by hand, none by a detector).
- `scripts/test_startup_failure_patrol.sh`: ten new red-first
  regression cases (s1-s10) mirroring the mcp sibling's #47-56: the
  argv shape (repo-wide runs endpoint, `status=queued`, server-side
  closed `created=*..` window, `per_page=1`), the single-line stdout
  contract, the non-zero-count-is-not-a-failure exit, the zero-count
  exit, the failed-query fatality with the diagnostic naming repo and
  window, the unparsable-total refusal, the non-numeric-threshold
  refusal, the missing-REPOSITORY refusal, the threshold override
  moving the window, and the warn-on-stderr passthrough with stdout
  exactly the count line. Verified red-first: against the pristine
  script all ten fail (23 assertion failures); with the mode they
  pass. The unknown-mode message's expected-mode list now teaches the
  new mode's name.
- `runbooks/scheduled-workflow-failure.md`: a run-that-never-starts
  record in the detection section - the class, why every existing
  detector is blind to it, the sibling zombie evidence, the mode's
  contract, the by-hand count, the triage steps for a non-zero count
  (find the run, check whether it gates an open PR, cancel it - a
  maintainer step), and the pending wiring state.
- `docs/slo.md`: a run-that-never-starts entry (script half landed,
  wiring pending) naming the class, the mode's contract, the sibling
  zombie populations and the by-hand backstop while the canary step
  that would alarm on a non-zero count stays unwired.
- `scripts/test_stuck_queued_wiring_doc_drift.py` (new): the
  wiring-state doc-drift family's sixth member, holding both docs to
  the pending state in both directions - while `alert-canary.yml`
  invokes no `stuck-queued-count` on a non-comment line, both docs
  must say the mode is not yet invoked by any workflow (anchored to
  this entry's own subject, the #892 rule); once a step invoking the
  mode lands, the not-yet wording, the SLO entry's grep diagnostic
  and the runbook's by-hand-is-the-coverage framing must all be
  dropped in the same PR. Red-first verified both directions:
  stripping either doc's pending wording fails its pin; a simulated
  executed invocation of the mode in the workflow fails four.
- `.github/workflows/alert-canary.yml`: the `Check for stuck queued
  runs` step (the workflow half the folded finding specced for a
  workflows-capable lane): invokes the tested mode on every daily
  canary run with `if: always()`, reads the single `run_count=<N>`
  line with the capture-then-strip shape, exits clean on zero, and on
  a non-zero count dedups onto the stable `Workflow failure: run
  stuck in queued and never started` title through the tested
  `check-existing-issue` mode before reding the job (exit 1) so a
  detected zombie is never silent. In the same change, all three
  `check-existing-issue` reads in the canary (the two liveness steps
  and the weekly-stale step's) flip from the `| sed` pipeline to the
  capture-then-strip shape the alert workflow and the patrol use -
  the issue #974 read flip, closing the swallow under `bash -e` that
  read a dead dedup query as *no open issue* and filed a duplicate
  `workflow-failure` issue.
- The runbook's run-that-never-starts paragraph and dead-dedup
  paragraph, and `docs/slo.md`'s run-that-never-starts and
  Alert-canary dedup-read entries, flip from the pending to the wired
  wording in the same change, as both drift suites'
  (`test_stuck_queued_wiring_doc_drift.py`,
  `test_alert_canary_dedup_read_doc_drift.py`) both-directions pins
  require. Verified on the wired tree: both suites pass in the wired
  state, and the full python suite (743 tests) passes.
- `scripts/check_workflow_mode_env.py` (new): the workflow mode-env
  gate (issue #989's script half). For every step of every workflow
  that invokes a mode of `scripts/workflow_failure_notify.sh` or
  `scripts/startup_failure_patrol.sh`, it extracts the mode's `require`
  env-var list from the script's own dispatch arms (depth-aware: a
  nested `case` with its `;;` on its own line cannot truncate an arm)
  and the step's supplied set (its `env:` block keys, executed `export`
  lines including multi-var `export A B`, and the GitHub Actions
  runner's default env - a frozen tuple of the vars the runner sets on
  every step, so a mode requiring one of them never counts as missing),
  and fails on any required var in none of the three - the same
  line-based, conservative extraction discipline the four sibling
  workflow gates (path filters, job timeouts, action pins, push
  concurrency) enforce for their classes. `GH_TOKEN` never appears in a
  `require` list, so token bindings stay outside this gate (#982's
  class keeps its own per-step pin).
- `scripts/test_check_workflow_mode_env.py` (new): 24 cases. The
  parser's contracts (depth-aware arm-close handling, unknown-arm
  exclusion, multi-var export, comment lines contributing nothing,
  command-substitution invocations counting, repeated-invocation
  dedupe, missing-script skip, runner-default vars always counting as
  supplied), the fix shapes (an added env binding clears its
  violation; an export-before-invocation clears it), and the coverage
  statement on the real tree, both directions: the gate reports zero
  violations on today's tree (with the runner-default set emptied it
  reports exactly the two liveness steps' four
  `GITHUB_SERVER_URL`/`GITHUB_RUN_ID` requires - review's
  false-positive finding on the first cut, both being runner defaults -
  so the zero is the set doing its job, not blindness), and a copy of
  the real tree with the weekly loop's `WEEKLY_FILE` export deleted
  reddens with the #983 shape. 100% line and branch coverage of the
  gate, keeping the ratchet's floor.
- `.coveragerc` + `scripts/coverage_gate.py`: the gate joins the 100%
  coverage ratchet's include list in both places (the parity suite
  enforces their sync), with the membership-reason comment the
  ratchet's convention requires; `scripts/test_coverage_gate.py`'s two
  include-default expectations grow the same entry.
- The gate is **not yet wired into CI**: its one `run:` line belongs in
  `actionlint.yml`'s `workflow-paths` job beside the four siblings,
  which needs a workflows-capable lane or a maintainer (issue #989 is
  parked on the gate accept/decline ruling; the wiring line is specced
  on the issue - the alert-canary.yml liveness steps' unbound
  runner-default requires are no longer a fix item, since the runner
  supplies both vars on every step).
- Two instances of the same gap have fired in this repository, both
found only by a reddened scheduled run after merge: #982 (the
canary-summary step's credential-less re-query) and #983's run record
(the weekly-stale step's never-exported `WEEKLY_FILE`, which reddened
all four iterations of the first scheduled run and made the alert
workflow file the canary's own failure tracker). A third instance
shows the class is not hypothetical but is *not* a run-time incident:
both liveness steps of `alert-canary.yml` invoke
`canary-body`/`patrol-canary-body`, whose `require` lists name
`GITHUB_SERVER_URL` and `GITHUB_RUN_ID` with no binding in the step -
vars the GitHub Actions runner sets on every step, so the alarm branch
renders and files (the review of this PR corrected the first cut's
claim that it would refuse; the runner-default env now counts as
always supplied, so the gate reports neither). The class stands on the
two real incidents: the mode suites pin the script's contract by
exporting the env themselves, and the wiring suites pin named
per-step facts, so nothing compared the mode's declared requires
against what each invoking step supplies until this gate.
- Completed the changelog convention's consumer half (#1003, option A):
  `scripts/assemble_changelog.py` folds `changelog.d/` fragments into
  `CHANGELOG.md`'s `[Unreleased]` section (ported from console's
  #25362 assembler into this repo's Python gate family, 38-test suite,
  100% coverage ratchet membership), a `CHANGELOG.md` skeleton landed,
  the 63 accumulated pre-consumer fragments folded once with
  `--strip-headers` (headers dropped per the #25771-class discipline),
  the `--check` drift gate wired into `validate-formulae.yml`'s
  `unit tests + drift check` job with its paths entries, and the
  fragment rule documented in CONTRIBUTING.md.
- Added the run-time download-digest gate (#1009, option A): the
  actionlint bootstrap in `.github/workflows/actionlint.yml` now fetches
  the actionlint v1.7.7 linux_amd64 tarball directly and verifies its
  sha256 (`023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757`,
  from the release's own checksums file, re-verified against a fresh
  download) instead of running the upstream installer that piped the
  tarball into `tar` with no digest check anywhere on the path - the
  deferred half of #527/#528. The standing check half is
  `scripts/check_workflow_download_digests.py` (29-test suite plus the
  6-test gate-family doc pin, 100%
  coverage ratchet membership): it scans every workflow run block for
  release-asset and installer-script fetches and fails when the step
  performs no same-step digest verification on its executed
  (non-comment) lines — a checker named in a comment clears nothing,
  the comment-evasion shape review caught on the gate's first cut —
  wired into the
  `workflow-paths` job of `actionlint.yml` as a sibling of the six
  earlier gates, with the slo.md bullet, runbook triage step 14, and
  the `test_check_workflow_download_digests_doc_drift.py` gate-family
  pin. The review pass that followed also dropped the step's dead
  installer-script fetch (downloaded, never executed, removed) and
  migrated the mode-env gate's inline step-walk copy onto the shared
  `scripts/lib_workflow_steps.py` walker both gates now import.
- `scripts/workflow_failure_notify.sh`: the `canary-summary` mode's
  run-wide `action` leg (issue #1028, the half #1019's optional final
  paragraph deferred to its own finding) gains the guard set every
  other leg already carries: a shared `CANARY_ACTION_VOCABULARY`
  constant (`none|issue|comment|skipped|unknown` - one member wider
  than the stuck leg's, because `skipped` names the
  alarm-steps-skipped-after-query-error state the mode's contract has
  documented since #839) backing a fail-fast vocabulary guard, plus
  status/action coherence guards in the broken-hand-off class the
  stuck pair checks reject: a `pass` status requires `none` or
  `skipped`, a `stale` status requires a filing action (never `none`:
  a canary that measured a dead alert window and did nothing about it
  is the invisible-action shape), a `query_error` status requires
  `none`/`skipped`/`unknown`. An `unknown` action keeps every status
  (the unbound state is not a measured did-nothing), so the guards
  are safe ahead of the workflow half that will bind the env.
- `scripts/test_workflow_failure_notify_canary_summary.sh`: case 17 -
  the vocabulary refusal (no record emitted), the three coherence
  refusals, the pass-`skipped` measured record, the
  unknown-action-keeps-every-status rule.
- `scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`
  (new, 5 checks): a both-directions wiring-state suite holding the
  workflow half to its recorded unwired state - while no executed
  line of `alert-canary.yml` writes or binds `CANARY_ACTION`, the
  docs must say so; a dead `action=` write nothing reads is refused;
  the `CANARY_ACTION_WIRED` constant must flip in the same change
  that lands the wiring.
- `runbooks/scheduled-workflow-failure.md` and `docs/slo.md`: the
  run-wide leg's how-to-read and pending wording (every wired canary
  run reads `action:"unknown"` until the workflow half lands) plus
  the workflow half's exact spec for a workflows-capable lane.
- `CONTRIBUTING.md`: suite count carried 948 -> 953.
- Why:
- The `CANARY_ACTION` env has been in the mode's contract since #839
landed the record, but the summary step's `env:` map binds none - so
every canary run since then reads `"action":"unknown"` in the one
grep-able outcome line, on pass runs and alarm runs alike, and no
vocabulary guard protected the leg: a typo'd binding would have been
emitted verbatim as a plausible-looking value. Verified live on the
2026-12-14T06:59Z run: every measurement leg measured, both action
legs `unknown`. A triager grepping `action:` cannot distinguish "the
canary filed its alarm" from "the binding is missing". The sibling
repositories each closed this class for their own records (console
#25766, docs #7932, console-kb #4197, kubestellar-mcp #1595,
console-marketplace #1335), and #1020 closed this repository's stuck
arm; the run-wide leg was the one remainder.
- Added `scripts/check_workflow_step_outputs.py`, the workflow
  step-output gate (issue #1034): a workflow step that reads a
  `steps.<id>.outputs.<key>` expression whose key no step of that
  workflow writes to `$GITHUB_OUTPUT` fails the gate, because GitHub
  Actions renders such a read as the empty string with no error and
  an `|| 'default'` fallback silently converts the dead hand-off into
  a plausible-looking value. The live instance: `alert-canary.yml`'s
  summary step has bound `RUN_COUNT` from
  `steps.alert-liveness.outputs.run_count` since the #971 wiring
  (2026-12-11), the alert-liveness step never wrote a `run_count`
  output, and the binding read `unknown` in the step env of every
  canary run since (the Dec-14 06:59 UTC run's env group shows it),
  papered over only by the summary step's own re-query of the Actions
  API. The gate reads the three write shapes the tree carries
  (single-line writes, multi-line `{ ... } >> "$GITHUB_OUTPUT"` tally
  blocks, and the passthrough of a captured mode stdout, credited
  through the mode's emitted-key lines) from executed lines only, and
  reports every read whose id is missing, undeclared, or missing the
  key. Script half only: the CI wiring line (one step in
  `actionlint.yml`'s `workflow-paths` job) and the one-line
  `run_count` write fix live under `.github/workflows/` and are
  specced on issue #1034 for a workflows-capable lane; until then the
  gate's live surface is the new suite's real-repo test (daily
  unittest discovery), which fails on the dead `run_count` read.

- `issue #1034`'s workflow half landed: `actionlint.yml`'s
  `workflow-paths` job now runs
  `python3 scripts/check_workflow_step_outputs.py` as a sibling step
  after the mode-env gate (the script-half PR #1035 specced this
  wiring verbatim; until it landed, the step-output gate's only live
  surface was its real-repo test through the daily
  `validate-formulae` unittest discovery). With the gate live in CI,
  `alert-canary.yml`'s dead `run_count` hand-off had to go in the
  same change: the alert-liveness step now writes
  `run_count=$COUNT` to `$GITHUB_OUTPUT` ahead of its measured-pass
  exit, and the summary step's re-query of the Actions API (the
  second authenticated query per canary run that existed only to
  paper over the unwritten hand-off, with its #982 `GH_TOKEN`
  binding) is gone - the record's `run_count` leg reads the step
  output like every sibling leg. `scripts/test_check_workflow_step_outputs.py`'s
  real-repo tests flipped from pinning the one violation to pinning
  the clean tree (the dead read is reproduced by removing the write
  on a mutated copy), `scripts/test_check_workflow_step_outputs_doc_drift.py`
  forced the `docs/slo.md` bullet and the runbook's triage step 15
  to drop the not-yet-wired wording in this same change, and
  `scripts/test_alert_canary_summary_weekly_step_wiring.py`'s two
  summary-step pins flipped with the re-query's removal (a dead
  `GH_TOKEN` binding with no gh call in the step is the #972/#978
  dead-env class).
- The mode-arm lockstep gate
(`scripts/check_mode_arm_lockstep.py`, issue #1042's script half) is
now wired into `actionlint.yml`'s `workflow-paths` job as the step
"Check dispatch mode arms match the error strings", beside the
mode-env and step-output gates. Until this PR the gate's only live
surface was its real-repo test in the daily `validate-formulae`
unittest discovery, because the script half's lane could not push
workflow files. The same PR flips both operations documents
(`docs/slo.md`'s "Workflow-lint health" bullet and the failure
runbook's "Immediate Triage" step 16) from the pending-wiring
wording to the wired wording, holds both sides through
`scripts/test_check_mode_arm_lockstep_doc_drift.py` (whose
`WiredBranchTests` now exercise both wiring-state branches on
synthetic document texts so the unwired branch cannot rot while the
real tree sits on the wired side), and carries CONTRIBUTING.md's
suite count to 1048.
- Added the script half of the scan-summary record (folded finding, dedupe checklist 1049): `scripts/scan_summary.sh` emits a bounded `SCAN_SUMMARY:` line (status/job/language_count via `scripts/lib_emit_summary.sh`, the shared `'<PREFIX>: {json}'` contract) for the three SLI workflows whose runs previously left no structured per-run record - `codeql.yml`, `scorecard.yml` (Weekly security-scan health) and `stale.yml` (Stale-triage health). The codeql arm derives `language_count` from codeql.yml's own matrix at run time (never a pasted constant, the #810 lesson); the scorecard and stale arms carry no count leg because their jobs call one reusable workflow whose internals are not readable from the caller. `scripts/test_scan_summary.sh` regression-tests all arms (per-job success/failure, matrix derivation, unparseable-matrix and missing-dir fallbacks, unset-env defaults, the non-success exit contract). The wiring half - one `if: always()` step per workflow, exact text in the folded finding - needs a workflows-capable lane; `scripts/test_scan_summary_wiring_doc_drift.py` holds the unwired state in both directions, and the three SLI rows in `docs/slo.md` carry the pending wording the suite pins. The sharpest motivation: `stale.yml`'s reusable `actions/stale` step is `continue-on-error: true`, so a failed stale sweep concludes green with no artifact anywhere - the record's `status` leg is that failure's only grep-able observable.
- The CANARY_SUMMARY record gained a `patrol_liveness_action` leg
  (the #1019/#1028/#1038 family's patrol-liveness member, the console
  #25766 record-contract class): what the canary's patrol-liveness arm
  DID about the dead-patrol window it measured - `none` for a
  measured healthy patrol window it filed nothing about,
  `comment`/`issue` when it commented on or filed the dead-patrol
  tracker - defaulting to the literal `unknown`, never `none`, so an
  absent binding reads as unmeasured rather than a measured
  did-nothing. The run-wide `action` leg cannot carry this: no
  workflow expression derives it from the patrol-liveness step's
  filing branches, so a dead-patrol alarm that comments on its tracker
  records `patrol_liveness_action:"unknown"` one second after doing
  it. The leg carries the same guards its two sibling legs carry: a
  fail-fast vocabulary check
  (`PATROL_LIVENESS_ACTION_VOCABULARY`, the four-member set
  `none|issue|comment|unknown` - no `skipped` member, because unlike
  the run-wide arm the patrol-liveness step has no query-then-skip
  shape) plus status/action coherence keyed on the step's own exit
  gating (a `success` outcome requires `none`, a `failure` outcome
  requires a filing action - never `none`, the invisible-filing shape
  - and an `unknown` outcome requires the literal `unknown`; an
  unknown action keeps every status, so the guards are safe ahead of
  the workflow half that will bind the env). This is the script half:
  `scripts/workflow_failure_notify.sh`'s `canary-summary` mode reads
  the optional `PATROL_LIVENESS_ACTION` env and emits
  `patrol_liveness_action` right after `patrol_liveness`, with case 18
  in `scripts/test_workflow_failure_notify_canary_summary.sh`
  regression-testing both measured arms, the refusal messages, the
  three coherence refusals, the unbound-keeps-unknown default and the
  step-summary table's new column. The workflow half (the
  patrol-liveness step's `patrol_liveness_action=` writes ahead of
  its filings and the summary step's env binding) is specced on the
  tracking issue for a workflows-capable lane, held to the unwired
  state in both directions by the new
  `scripts/test_canary_summary_patrol_action_wiring_doc_drift.py`
  (`PATROL_LIVENESS_ACTION_WIRED` sits at `False` until that lands),
  and `docs/slo.md`'s Alert-canary health entry and the failure
  runbook's canary section describe the leg as record-side only until
  then, each pinned to that state by the same suite.
- `scripts/workflow_failure_notify.sh`: two new modes,
  `alert-failure-count` and `alert-failure-body`, close the alert
  workflow's own job-level `failure` blind spot - the canary's
  liveness count is conclusions-free by design (the alert's runs are
  overwhelmingly `skipped`), which makes it blind to health: an alert
  workflow stuck failing reads `run_count=100` and the canary's
  record prints `status:"pass"` while every failure alert it owes the
  nine watched workflows is offline. This tap lived exactly that
  shape on 2026-09-15/16, when a 12-run failure burst (every run
  dying at the `Open new issue` step, #447's missing-checkout defect)
  left zero trackers because the alert's own filing step is the
  failure path. The count mode reads the Actions API's
  server-computed `total_count` for the alert's in-window `failure`
  and `startup_failure` conclusions (the conclusion selected
  server-side through `status=`, the window through `created=`, so no
  page ceiling can undercount either), prints one
  `failure_count=<N>` line and one `startup_failure_count=<M>` line,
  exits 0 whatever the counts (the alarm branch belongs to the
  caller) and 1 on a dead or unparsable query. The body mode renders
  the RUNNING-but-FAILING alarm - never the never-runs wording, since
  the liveness step counted these runs and a trigger hunt is the
  wrong response. Regression-tested in
  `scripts/test_workflow_failure_notify_alert_failure.sh` (12 cases);
  the mode-arm lockstep gate, the mode-env gate, the
  contributing-count gate and the jscpd ratchet (baseline 0) all stay
  green. `docs/slo.md`'s Alert-workflow health entry and the
  scheduled-workflow-failure runbook's canary section document the
  wired state, held in both directions by the new
  `scripts/test_alert_failure_wiring_doc_drift.py` (the
  wiring-doc-drift family's fifth member). The workflow half landed
  in the same PR: the `Check the alert workflow's runs are succeeding`
  step in `alert-canary.yml` sits beside the liveness step, runs the
  count mode through a capture-then-branch read (a dead query writes
  `alert_failure_status=query_error` before exiting 1), exits 0 on a
  measured clean window with an `alert_failure_action=none` write,
  and on any in-window failure renders the RUNNING-but-FAILING alarm
  through the body mode, deduplicating onto the same
  `Workflow failure: Open Issue on Scheduled Workflow Failure`
  tracker title the liveness alarm files (a failing alert and a dead
  alert share one tracker).
- `scripts/workflow_failure_notify.sh`: the `canary-summary` mode gained
  the `alert_failure_status`, `alert_failure_count`,
  `alert_failure_startup_count` and `alert_failure_action` legs (the
  #1019 family's alert-health member, the record half of the #1063
  health step). The canary's `Check the alert workflow's runs are
  succeeding` step writes its status, both in-window counts and its
  action to `$GITHUB_OUTPUT` on every exit path, but the summary step
  bound nothing from it, so the one grep-able record line carried no leg
  for the alert layer's own health - a canary run that measured a
  failing alert workflow printed no `alert_failure_*` leg while the
  step's own comment promised the outputs reach the summary step. Each
  leg defaults to the literal `unknown` (never a clean-looking value),
  with fail-fast guards: `ALERT_FAILURE_ACTION_VOCABULARY`
  (`none|issue|comment|unknown`), non-negative-integer counts,
  status/count coherence (`clean` requires both counts zero, `failing`
  requires at least one non-zero, `query_error` requires the literal
  `unknown` counts) and status/action coherence (`clean` requires
  `none`, `failing` requires a filing action, `query_error` requires
  the literal `unknown`). A dead health query reds the record's step
  (`alert_failure_status: query_error`), the same polarity the stuck
  and weekly legs carry. Case 19 in
  `scripts/test_workflow_failure_notify_canary_summary.sh`
  regression-tests all of it red-first (39 assertion failures against
  the pre-change script), and
  `scripts/test_canary_summary_alert_failure_wiring_doc_drift.py` holds
  the workflow half (the summary step's four `ALERT_FAILURE_*` env
  bindings) to the unwired state in both directions, with the docs'
  pending wording in `docs/slo.md` and the runbook carried in the same
  change.
- `.github/workflows/alert-canary.yml`: the canary summary step's
  `env:` now binds the four `alert_failure_*` record legs from the
  health step's `$GITHUB_OUTPUT` (issue #1067's workflow half, the
  #1065 two-halves shape): `ALERT_FAILURE_STATUS`,
  `ALERT_FAILURE_COUNT` (the step's bare `failure_count` output),
  `ALERT_FAILURE_STARTUP_COUNT` (its bare `startup_failure_count`)
  and `ALERT_FAILURE_ACTION`, each falling back to the literal
  `unknown` when its step died before any branch ran. The
  `canary-summary` record line - already reading and guarding the
  legs script-side since the #1071 script half - now carries the
  alert layer's own health window on every wired canary run (a
  healthy window reads
  `"alert_failure_status":"clean","alert_failure_count":"0","alert_failure_startup_count":"0","alert_failure_action":"none"`),
  closing the #1019 dead hand-off family's alert-health member: the
  health step's write-ahead outputs finally have their reader.
  `ALERT_FAILURE_LEGS_WIRED` flipped to `True` in
  `scripts/test_canary_summary_alert_failure_wiring_doc_drift.py`
  and the `docs/slo.md` / runbook pending wordings moved to the
  landed tense in the same change.
- Added `docs/postmortems/README.md` index listing the tap's two postmortems (2026-08-31 P2 brew-ci Linux untrusted-tap outage; 2026-01-29 P3 nightly-clobber stable-channel defect) with date, severity, one-line summary, and status
- Linked the postmortems index from the README Operations section so it is one hop from the front door
- `scripts/workflow_failure_notify.sh` gained a tested `file-alarm` mode: the alarm-filing decision (dedup onto the existing tracker, or ensure the `workflow-failure` label and file a new issue) that 7 inline copies of the same `if [ -n "$EXISTING" ]; then gh issue comment ... else gh label create ... gh issue create ... fi` block carry across `alert-canary.yml`, `startup-failure-patrol.yml` and `scheduled-workflow-failure-issue.yml`. The mode prints `action=comment` or `action=issue` (plus `issue_number=` on the comment branch) ahead of the gh call it describes, so the write-ahead discipline issue #1082 found hand-copied per site is now assertable by a regression suite (`scripts/test_workflow_failure_notify_file_alarm.sh`). The workflow call sites are unchanged in this change; re-pointing them is the issue's follow-up half.
- `scripts/test_postmortems_index_drift.py` (new, 9 checks): the
  postmortems index (`docs/postmortems/README.md`) is now held to the
  directory it indexes, in both directions. The suite derives the
  postmortem set from `docs/postmortems/*.md` (excluding the README
  itself) and fails when a postmortem has no table row (naming the
  file), when a row's link target is not a postmortem in the
  directory (naming the row), when a row covers via the index itself
  or duplicates another row, when the index's completeness sentence
  ("All N existing postmortems are `RESOLVED`") disagrees with the
  table's count or its status cells, and when the one-hop surfaces a
  responder follows (the repository README's link, the index's policy
  and template links, each row's date and severity columns) drop or
  degrade.
- `docs/postmortems/README.md`: the completeness sentence now carries
  the explicit count ("All 2 existing postmortems are `RESOLVED`")
  instead of the hand-counted "Both", so the sentence is derivable
  and the new gate can hold it to the table (the same
  hand-copied-literal class the wiring suites' derivation pins
  reject).
- `CONTRIBUTING.md`: suite count carried 1090 -> 1101 (1092 after
  the notify-mode split's two coverage tests landed mid-review; this
  change's nine checks carry it the rest of the way).
- Why: the index presents itself as the complete incident record for
the directory and the repository README links it as "filed postmortems
with date, severity, and one-line summaries", but nothing compared
the table to the directory: no test named the index, and the 31
existing doc-drift suites pin individual postmortems' claims without
deriving the index's rows. A postmortem that landed without its index
row would have shipped silently - the doc-lands-without-index-row
class the console repository caught after seven hand-caught
recurrences (console#25311's `docs-index-drift` suite), ruled on as
accepted class kubestellar-mcp#1400 option A (source-driven drift
gates for hand-maintained markdown inventories), whose cross-repo
scope covers this repository. The severity policy routes every P1/P2
incident, and every incident exceeding the 2-hour rollback budget, to
a postmortem; this gate is what makes that routing visible to the
responder the index is written for. Red-first verified in all eleven
drift directions before landing.
- `scripts/test_workflow_failure_notify_alert_failure.sh` gained Cases
  5b and 5c plus the `make_split_answer_stub_gh` helper: the
  `alert-failure-count` mode's startup-query guards (the failed-query
  arm and the unparsable `total_count` guard, both on the
  `status=startup_failure` query) now have regression pins. The
  kcov-merged report of run 50011579361 read both arms at zero
  executions while their failure-side twins were covered - every
  prior case answered both queries from one stub, so the first
  query's arm always fired first. Red-first verified by mutation:
  deadening either startup arm's exit fails exactly its new case.
- `workflow_failure_notify.sh file-alarm` accepts optional `COMMENT_BODY` and `ISSUE_BODY` per-branch body overrides (with `BODY` still the required shared default), so `scheduled-workflow-failure-issue.yml`'s two-branch body render can delegate its alarm filing to the tested mode without pre-branching the call (issue #1092 slice C's script half; the workflow wiring follows separately).
- `scripts/startup_failure_patrol.sh`: the
  `event-caller-failure-count` mode, the tap port of the five-file
  event-triggered reusable-caller class (console-kb#4311 /
  console#26039): the five workflows that delegate their entire job
  body to a `kubestellar/infra` reusable at a pinned SHA
  (add-help-wanted, assignment-helper, copilot-dco, feedback,
  label-helper - the `EVENT_CALLER_WATCH_TABLE`) sit outside every
  startup-failure detector this repository runs (the alert's
  `workflow_run` arm can never observe a `startup_failure` source,
  list-runs is `pull_request_target`-only by design, the liveness
  table is schedule-only, and the stuck-queued window holds runs
  that never concluded). The class hit this tap on 2026-07-03 (four
  zero-job runs across add-help-wanted and assignment-helper, the
  org-wide permissions-reshape window console records as #20190),
  found only by the Actions-API query this mode automates: it counts
  the watch table's runs concluded `startup_failure` in a 26-hour
  window (`EVENT_CALLER_WINDOW_HOURS`, overridable), with both
  window bounds stated server-side (an open-ended page would serve
  the repository's newest matching runs), the name filter riding
  the `--jq` projection, pagination on each page's raw count, and a
  page-cap-exhausted walk fatal (a truncated window must never read
  as a clean one). Exit contract mirrors `stuck-queued-count`:
  a non-zero count is the detected state and exits 0 (the alarm
  branch belongs to the caller); a dead query, an unparsable
  response, a malformed window, or a capped walk exits 1 with no
  count line. Eleven red-first cases in
  `scripts/test_startup_failure_patrol.sh` (e1-e11) pin the query
  shape, both pagination contracts, every failure arm, and the watch
  table's five-entry membership; the new
  `scripts/test_event_caller_watch_table_doc_drift.py` pins the
  table to the workflow files in both directions (a deleted file
  leaves a stale entry; a sixth event-triggered infra caller lands
  un-enumerated) and the runbook's class section to the wiring
  state. The runbook's 18th numbered triage step records the class,
  its July instance, and the by-hand backstop; the workflow half
  (the patrol/canary step filing on a detected window) needs a
  workflows-capable lane and is specced in that section.
- The `CANARY_SUMMARY` record of `workflow_failure_notify.sh canary-summary` gained three `event_caller_*` legs (`status`, `run_count`, `action`) for the event-caller-failure-count detector window, each defaulting to `unknown` with the same vocabulary and coherence guards the stuck legs carry; the legs land record-side ahead of the workflow half, which is pinned unwired by a new drift suite.
- `.github/workflows/alert-canary.yml`: the canary now carries the
  `Check for event-caller startup failures` step (issue #1110's
  wiring half, the #1108 two-halves shape), reading the tested
  `event-caller-failure-count` mode of
  `scripts/startup_failure_patrol.sh` over its 26-hour default
  window and filing the deduplicated
  `Workflow failure: event-caller startup failure` tracker through
  the tested `file-alarm` mode on a detected window - the five
  event-triggered reusable-caller workflows (add-help-wanted,
  assignment-helper, copilot-dco, feedback, label-helper) that
  delegate their whole job bodies to `kubestellar/infra` reusables
  previously sat outside every automated startup-failure detector,
  with only the runbook's by-hand backstop covering the class (the
  recorded July 2026 four-run instance was found by a chance
  Actions-API query, not a detector). The summary step's `env:`
  binds the three `EVENT_CALLER_*` record legs from the step's
  outputs (`EVENT_CALLER_STATUS`, `EVENT_CALLER_RUN_COUNT`,
  `EVENT_CALLER_ACTION`, each falling back to the literal `unknown`),
  so the one grep-able `CANARY_SUMMARY` line carries the arm's
  measured window on every run; `EVENT_CALLER_LEGS_WIRED` flipped to
  `True` in
  `scripts/test_canary_summary_event_caller_wiring_doc_drift.py` and
  the `docs/slo.md` / runbook manual-only caveats moved to the wired
  tense in the same change, so the drift suite and the docs cannot
  disagree about the state.
- `scripts/alert_issue_summary.sh` + `scripts/test_alert_issue_summary.sh`
  + `scripts/test_alert_issue_summary_wiring_doc_drift.py`: the
  `ALERT_ISSUE_SUMMARY:` record for the alert dispatch workflow itself
  (issue #1113, the console-marketplace #1428 class's tap instance) —
  the last workflow in the alert layer whose runs leave no structured
  per-run outcome. Of the dispatch workflow's 4518 lifetime runs the
  newest 600 are all `skipped` (the `if:` gate correctly rejecting
  green watched completions), and a skipped run produces zero log
  lines, so "the alert saw a green run and correctly did nothing" and
  "the gate drifted so far it admits nothing" read identically from
  the Actions tab; a firing run's only evidence of what it did is the
  `Found existing issue #N` echo, because the tested `file-alarm`
  mode's write-ahead `action=comment|issue` line is captured into a
  shell variable and never republished. The script half emits one
  bounded line (status/job/action/watched_count) whose `action` leg
  names what the filing arm did (`comment`/`issue`, `none` for a
  measured did-nothing, the literal `unknown` when unmeasured — never
  `none`, so the checked-nothing class stays distinguishable) and
  whose `watched_count` is derived at run time from the workflow's
  own watch list (never a pasted constant); the wiring doc-drift
  suite holds the SLO row and the runbook paragraph to the actual
  wiring state in both directions. The workflow half landed in the
  same change as this entry: the filing step (`File or comment on the
  workflow-failure issue`, now `id: file-alarm`) re-publishes the
  `file-alarm` mode's write-ahead `action=` line to its
  `$GITHUB_OUTPUT`, and one `if: always()` `Emit CI-observability
  summary` step at the end of the `open-issue` job binds
  `JOB_STATUS` from `job.status`, `JOB_NAME=alert-issue` and
  `ALERT_ISSUE_ACTION` from that output, so every run of the dispatch
  job — firing, failing or correctly gated out — leaves its record
  line behind.
- Added `scripts/check_canary_summary_legs.py`, the canary-summary leg-set derivation gate (issue #1117, applying the kubestellar/console-kb#4315 ruling): the `CANARY_SUMMARY` record's leg set is now derived across the four hand-maintained sites - the mode's `${LEG:-unknown}` reads, the `emit_ci_summary` key list, the summary step's `env:` map in `alert-canary.yml`, and the per-leg wiring drift suite census - in both directions, with a committed ledger (`scripts/canary-summary-leg-ledger.json`) for deliberate exemptions. Regression-tested by `scripts/test_check_canary_summary_legs.py` (17 cases, 100% branch coverage) and wired into CONTRIBUTING's local-gates list and the actionlint workflow (a `Check canary-summary legs derived across all sites` step in the `workflow-paths` job, beside the mode-env gate).
- `docs/slo.md` and the failure runbook's canary section caught up with the `CANARY_SUMMARY` record's post-#1112 shape: both documents' "all five detector windows" aggregate now says six and enumerates the event-caller window (`event_caller_status`/`event_caller_run_count`/`event_caller_action`), and both "the summary step binds all fifteen detector legs" sentences now say eighteen and name the three `EVENT_CALLER_*` legs #1112 bound. The dead-query and detected-state triage clauses name the event-caller legs beside their stuck and alert-health siblings, and slo.md's stale "four weekly-cron liveness verdicts" phrase names the three tallies the loop actually counts. The counts are derived from the summary step's `env:` map (18 detector legs on main `e17ed05`: 20 bindings minus `REPOSITORY`/`ALERT_FILE`), not hand-maintained prose integers, the same shape as the #1078 recount (issue #1119).
- `scripts/check_formula_currency.py` (issue #1128, script half): the
  missed-update direction of channel integrity now has its detector.
  The tap's monitoring was one-directional - the nightly-clobber
  postmortem's "wrong content lands" direction has its non-fatal WARN
  in `validate_formulae.py`, while "an upstream stable release
  publishes and the formula update never lands" (a failed brew-publish
  leg: expired `HOMEBREW_TAP_TOKEN`, a GoReleaser error, a
  withheld-publish misfire) reddened nothing anywhere. The script
  compares every formula's pinned `version` (read through
  `formula_parser.py`, the single `.rb` parsing owner) against its
  upstream repository's newest stable (non-prerelease, non-nightly)
  releases - one read-only GitHub API query per distinct upstream,
  the `lib_burst_api_walk.py` subprocess touchpoint - and a formula
  more than one stable release behind (the threshold absorbing the
  same-day publish lag) is the stale verdict. Every run emits one
  bounded `FORMULA_CURRENCY_SUMMARY:` line
  (status/formula_count/stale_count/max_behind/stale_list) through
  `lib_emit_summary.py`, with the failed-query-is-fatal polarity
  every detector here carries: a dead query, a truncated stable
  list, a formula from an unmapped upstream or an unmeasurable gap
  exits 1 with `status: query_error` and every count the literal
  `unknown` - never 0. Regression-tested in
  `scripts/test_check_formula_currency.py` (37 cases, red-first on
  the import), 100% branch coverage, on the coverage ratchet;
  `scripts/test_formula_currency_doc_drift.py` (9 cases) pins the new
  **Formula currency** SLI row in `docs/slo.md` to the script and its
  record in both directions. The workflow half (a step in
  `validate-formulae.yml`'s daily schedule, whose `permissions:
  read-all` covers the releases read) needs a workflows-capable lane
  or a maintainer; until it lands, the by-hand form
  `python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap`
  (now in CONTRIBUTING.md's local-gates list) is the
  between-schedules backstop - verified live 2026-12-18:
  `status:"ok"`, all three formulae current.
- Added the `canary-liveness-count` and `canary-liveness-body` modes of `scripts/workflow_failure_notify.sh` (issue #1136): the mirror of the #837 patrol-canary pair with the watched file bound to `alert-canary.yml`, so a canary that stops triggering entirely (Actions-UI disable, a dropped `schedule:` block, GitHub's 60-day inactivity auto-disable) is detectable instead of silently taking all six of its detector windows quiet. Regression-tested in `scripts/test_workflow_failure_notify_canary_liveness.sh`; the workflow half (a `Check alert canary ran in last 24h` step in `startup-failure-patrol.yml`) rides the issue for a workflows-capable lane.
- `scripts/test_canary_liveness_wiring_doc_drift.py` (new, issue #1136's
  orphaned wiring half): pins the canary-liveness coverage claim to
  `startup-failure-patrol.yml`'s actual wiring state, in both directions -
  while the patrol invokes no `canary-liveness-count` mode, `docs/slo.md`
  and the runbook must keep their "workflow half is unwired / not yet
  wired" wording and name the by-hand backstop command; once a step
  invokes the mode, the pending wording must flip to the wired statement
  naming the host step, in the same PR as the step. The suite exists
  because PR #1137's squash merge (COMMIT_MESSAGES setting) carried
  commit `f6b7835`'s `Closes #1136` footer onto `main` and closed the
  issue that held the `Check alert canary ran in last 24h` step's
  exact-replacement spec (2026-12-19 13:30:46Z, one minute after the
  merge), while the step landed nowhere - not on `main`, not on any
  branch - so the tested `canary-liveness-count` /
  `canary-liveness-body` modes are invoked by nothing and the spec no
  longer lives on any open tracker. `scripts/lib_wiring_doc_drift.py`
  gained `read_patrol_wiring_state` (the fifth wiring-state family
  reader; the patrol is the wiring host, not the canary), applying the
  same comment-does-not-wire rule every sibling applies. Red-first
  verified in both directions: the step injected without the doc flip
  fails 2 tests; the docs flipped to the wired voice without the step
  fails 2 tests; the pristine tree passes all 5.
- `.github/workflows/validate-formulae.yml`: the formula currency
  detector's live half is wired (issue #1139, closing the gap PR #1131
  left when it closed spec-holder #1128 with the workflow step
  undelivered - the same orphaning shape #1136 hit one workflow over).
  The `unit tests + drift check` job now runs
  `python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap`
  as the `Check formula currency against upstream releases` step,
  after the release-artifacts verification, so the missed-update
  direction of channel integrity (an upstream stable release
  publishes and the formula commit never lands - the nightly-clobber
  postmortem's other half) is checked on the daily `43 7 * * *`
  schedule and on every push/pull_request path the drift checks
  already ride. The step carries its `GH_TOKEN` env bound to
  `secrets.GITHUB_TOKEN`; the job's `contents: read` permission covers
  the public upstream releases reads, so no permission change rides
  along. `docs/slo.md` flips to the wired voice in the same change
  (the SLI row's source cell and the Formula-currency section's
  unwired paragraph), exactly the flip
  `scripts/test_formula_currency_doc_drift.py`'s wired branch enforces
  (verified: 9/9 on the wired tree).
- Added `stranded-check-count`, a seventh mode of `scripts/startup_failure_patrol.sh`, detecting PR-gating checks stranded by the cross-PR cancellation defect (#1158's `pr-verifier.yml` shared concurrency group): it counts (workflow, head-branch) pairs whose newest `pull_request_target` run concluded `cancelled` while the branch's PR is still open, a state no conclusion- or age-based detector can see. The workflow step that would invoke it (`Check for stranded checks` in `alert-canary.yml`) is parked for a workflows-capable lane or a maintainer; the by-hand form is documented in the failure runbook's 19th triage step.
- `scripts/shell_coverage_gate.sh` now enforces per-file coverage
  floors and table membership beside the aggregate ratchet (the
  console-kb#4149 option-B ruling ported to the tap): every production
  shell script under `scripts/`, `scripts/notify-modes/` and
  `scripts/patrol-modes/` carries a floor in the new
  `scripts/shell_file_floors.txt`, and the gate fails (exit 2, the file
  named) when a file measures below its floor while the aggregate still
  passes, when a production script vanishes from kcov's
  execution-discovered report (the dropped-from-denominator shape), or
  when the table and the scripts tree disagree in either direction. The
  floors were measured from validate-formulae run 50879443604 (main
  `b1408ea`); the gate emits a `SHELL_FILE_FLOORS_SUMMARY:` record and
  takes `--no-file-floors` as a diagnostics-only escape hatch the CI
  invocation never passes. Red-first: a stranded-check-count-shaped
  drop to 84% with the aggregate at 95.33% passed the old gate green
  and now reddens by name. The gate's kcov invocations (both the
  direct per-test form and the exported child wrapper) now exclude
  `\.txt` beside `\.py`: the floor table itself is a data file kcov
  registered at 0% (47 "lines") the moment it landed, dragging the
  merged aggregate from 95.31 to 92.47 on the PR's first CI run while
  measuring nothing — a table row is not executable shell. The gate's
  own floor entry is re-derived from that run (the grown file measures
  97.38-97.91%, so its floor is 97, not main's 98).
- The `CANARY_SUMMARY` record gained the stranded-check window's three legs (`stranded_check_status`/`stranded_check_run_count`/`stranded_check_action`, the #1147 folded finding's record half): the cross-PR cancellation class's detector (the `stranded-check-count` mode, PR #1160) landed with no legs in the canary's one grep-able record line, so a run could never say whether it measured the window at all. Each leg defaults to the literal `unknown` - never a clean-looking value - and carries the family's fail-fast guards (`STRANDED_CHECK_ACTION_VOCABULARY`, non-negative-integer count, status/count coherence where `clean` requires 0 and `stranded` requires non-zero, status/action coherence where `clean` requires `none` and `stranded` requires a filing action); a `query_error` status reds the summary step so an `if: always()` record cannot wash the stranded step's dead query out. Case 21 in `scripts/test_workflow_failure_notify_canary_summary.sh` (absent/clean/stranded/query_error arms, the incoherent and non-integer refusals, the vocabulary guards, the step-summary columns, the fully-bound record), red-first on the pristine tree. The workflow half stays parked (this lane's token cannot push workflow files): the `Check for stranded checks` step and the summary step's `STRANDED_CHECK_*` bindings wait on a workflows-capable lane, held to the unwired state in both directions by the new `scripts/test_canary_summary_stranded_wiring_doc_drift.py` (`STRANDED_CHECK_LEGS_WIRED = False`) with ledgered exemptions in `scripts/canary-summary-leg-ledger.json` for the two sites the record-side-first order leaves open - the same order the stuck, alert-health and event-caller legs took, so the wiring PR inherits a tested contract instead of inventing one.
- `scripts/repin_quickstart_tag.py`: the one-command repair half of the
  quick-start pin drift class (issue #1179). Every console stable
  release makes goreleaserbot repin `Formula/kc-agent.rb` while the
  README quick-start keeps the previous tag, reddening `Validate
  Formulae` on `main` (four cycles: #819, #834, #1001, #1150); the
  script rewrites the README pin(s) to the tag the formula serves,
  refuses on unrecognized shapes, and emits a `REPIN_SUMMARY:` record
  (`--check` reports drift without editing). Covered by
  `scripts/test_repin_quickstart_tag.py` (27 tests, including the
  Dec-20 v0.4.2 -> v0.4.3 cycle shape), and wired into the
  scheduled-workflow-failure runbook (signatures-table row plus
  triage step 20) so the next cycle's responder runs it instead of
  hand-editing.
- CONTRIBUTING.md's local-gates block now reproduces the `Validate Formulae` job's Node regression-suite step (`node --test scripts/test_jscpd_ratchet.mjs`, 29 tests) alongside the Python, shell, and gate commands it already listed, so a contributor reproducing the required check locally no longer misses one of the job's steps.
- The action-vocabulary derivation gate (issue #1192, landed by #1193)
  gained the wiring doc-drift suite every sibling gate in its family
  carries (issue #1194's repo-side half):
  `scripts/test_check_action_vocabulary_derivation_doc_drift.py` pins
  CONTRIBUTING.md's local-gates entry, `docs/slo.md`'s CANARY_SUMMARY
  action-leg entry and the failure runbook's triage step 21 to
  `actionlint.yml`'s actual wiring state in both directions - while no
  executed line runs the gate, all three must keep the
  daily-discovery-only wording; the PR that lands the workflow step
  must flip them in the same change, and this suite goes red until it
  does.
- The action-vocabulary derivation gate (`scripts/check_action_vocabulary_derivation.py`, issue #1192 landed by #1193) gained its CI wiring: a `Check canary-summary action guards derive from their vocabularies` step in `actionlint.yml`'s `workflow-paths` job, beside the canary-summary leg-set gate, so a guard reverted to a hand-copied case spelling reddens the PR's `path filters cover invoked files` check instead of waiting for the daily `validate-formulae` unittest discovery. This is the workflow half of issue #1194 (its repo-side doc-drift suite landed in #1197); the three doc sites that carried the unwired wording - CONTRIBUTING.md's local-gates entry, `docs/slo.md`'s CANARY_SUMMARY action-leg entry and the failure runbook's triage step 21 - flipped to the wired state in the same change, as `scripts/test_check_action_vocabulary_derivation_doc_drift.py` requires.
- The Node arm of `Validate Formulae` (the `test_jscpd_ratchet.mjs` regression step) now runs under Node's built-in test-runner coverage with a 100% line/branch ratchet over `scripts/*.mjs`, closing the wiring half of #1177 that PR #1178's scripts half left unwired; the Python and shell arms already carried their own floors.
- `alert-canary.yml`: the `Check for stranded checks` step (the
  #1147 folded finding's workflow half, the wiring the
  `stranded-check-count` mode landed without): invokes the tested mode
  daily with the same capture-then-branch read the stuck step carries
  (0 on a clean window, 1 on a dead or unparsable query so a dead
  query reds the canary), files the deduplicated
  `Workflow failure: stranded checks from cancelled runs` tracker on
  a detected window through the shared `file-alarm` mode, and writes
  `status`/`count`/`stranded_check_action` outputs the summary step
  binds as the `STRANDED_CHECK_STATUS`/`STRANDED_CHECK_RUN_COUNT`/
  `STRANDED_CHECK_ACTION` legs - so the canary's one grep-able
  `CANARY_SUMMARY` line carries the cross-PR cancellation window it
  has read `unknown` since the legs landed record-side first (PR
  #1173). The same change retires the three legs'
  `canary-summary-leg-ledger.json` exemptions, flips
  `STRANDED_CHECK_LEGS_WIRED` to True in
  `scripts/test_canary_summary_stranded_wiring_doc_drift.py`, rewrites
  the four parked-wording sites (docs/slo.md's two entries, the
  runbook README's canary section, the 19th triage step's paragraph,
  and the mode's own header) to the wired statement, updates the two
  prose integers the derivation gate now derives (six -> seven
  windows, eighteen -> twenty-one legs), widens that gate's claim
  regexes and `WORD_TO_INT` to accept the hyphenated twenty-one, and
  adds the mapped-prefix record-side test that keeps the gate at 100%
  coverage once the real tree's only record-side family retires.
- `scripts/test_startup_failure_patrol.stranded.sh`: the sc22
  regression case for the stranded-check-count mode's unparsable
  open-PR answer arm (`scripts/patrol-modes/stranded-check-count.sh`
  lines 326-327). The arm - a jq answer that is not a non-negative
  integer must exit 1 naming the branch, never emit `run_count=` -
  had zero executions in every recorded kcov run (validate-formulae
  run 51739151571 on main cc8c3f0: `lineNoCov`, hits 0) while every
  other fatal-parse arm in the mode (sc8's unparsable run line,
  sc9's unparsable page_runs marker, sc10's dead resolution query)
  carried its own case. A stub-drifted or corrupt resolution answer
  could have read as "no open PR" and silently dropped a stranded
  candidate from the alarm count. The case pins the exit code, the
  diagnostic naming the bad answer and branch, and the absence of a
  count line. The family part grows past its post-split seed
  ceiling, so its sub-default row in `.github/file-size-ratchet.txt`
  was retired (497 lines sits under the 800-line default ceiling the
  strict walk enforces; keeping the row would demand the
  raise-without-shrink the ratchet forbids).
- The file-size ratchet gate's three responder surfaces (issue
  #1228): the gate landed in #1216 with no runbook triage entry, no
  `docs/slo.md` record and no drift suite - the #935/#936 omission
  class - and fired live on `main` within 12 hours as the #1224 seed
  race. Immediate Triage gains step 22 (the `file-size-ratchet:`
  signature, the seed-race vs regrowth distinction with its
  `git show` verify command, the reseed remedy, and where the gate
  runs), the Known Recurring Failure Signatures table gains the
  2026-12-25 instance row (#1224, runs 51741570990/51749950985:
  #1216's rows seeded at `bf2f607` landed 18 minutes after #1223
  grew both watched files past them), `docs/slo.md` gains the
  Formula-drift-health bullet naming the gate, its manifest and its
  one failure mode, and `scripts/test_check_file_size_ratchet_doc_
  drift.py` (10 tests, red-first 9/10 on pre-fix main) holds all
  three surfaces to the gate's actual wiring in both directions.
- `scripts/check_file_size_ratchet.sh` now emits a bounded
  `FILE_SIZE_RATCHET_SUMMARY:` record (status/rows/failures/strict)
  through `scripts/lib_emit_summary.sh` on every post-argument exit
  path, with its markdown table when `$GITHUB_STEP_SUMMARY` is set.
  The gate was the one ratchet in `unit tests + drift check` whose
  verdict died in the step log: every sibling gate in that job
  already emitted a structured record, and a ratchet-caused battery
  failure read in `RUN_SHELL_TESTS_SUMMARY` as `status:"fail"` with
  `fail:0` - indistinguishable from a shell-suite failure without
  downloading the raw log. The seed-race triage
  (`runbooks/scheduled-workflow-failure/immediate_triage.md` step 22)
  now greps the record for the row/failure counts and whether the
  strict completeness arm ran before opening the `::error::` lines,
  and `docs/slo.md`'s Formula-drift-health bullet records the new
  record in the sibling-gate enumeration. Regression coverage:
  `scripts/test_check_file_size_ratchet.sh` pins the exact record on
  all four exit arms (over-ceiling, within-ceiling, missing-file,
  strict pass/fail, the real tree's live row count, and the
  usage-error exits carrying no record), and
  `scripts/test_check_file_size_ratchet_doc_drift.py` holds both doc
  surfaces to the gate's emission in both directions.
- The hot-file size ratchet's strict walk now scans `docs/` beside `scripts/` and `runbooks/`, and `.github/file-size-ratchet.txt` gains a `docs/slo.md 1550` row: the file was the repository's hottest doc (1550 lines, 100+ commits in its history, 26 landings in the 12 days before the row) while no size bound watched `docs/`, so the next split-regrow cycle there was invisible to CI exactly the way the pre-#1213 patrol suite was. The walk extension and the row seed landed together, the regression suite gains a docs-fixture strict arm (an unlisted over-800 doc fails, a listed one passes), and the doc-drift suite pins both halves in both directions.
- `.github/workflows/alert-canary.yml` (issue #1251's workflow half): the canary gains a `Check for stuck in_progress runs` step, the alarm the tested `stuck-inprogress-count` mode landed without - the finished-jobs residue class (a run whose jobs completed while the run-level record never closed) held no detector, and the script half's lane could not push workflow files, so the mode landed script-first. The step follows the stuck-queued shape exactly: capture-then-branch read (the dead-query arm writes `status=query_error` before its exit 1, so the record never reads the dead state as `unknown`), a clean window exits 0 with `stuck_inprogress_action=none`, a detected window dedups onto the stable `Workflow failure: run stuck in_progress after its jobs completed` title through the tested `file-alarm` mode and exits 1 with the filing action recorded. The `CANARY_SUMMARY` record gains the three `stuck_inprogress_*` legs (the canary-summary mode's vocabulary, status/count and status/action coherence guards, case 22 of its suite), the summary step binds them, and both docs' window/leg integers move to eight/twenty-four; the census gate's family map keys the new `STUCK_INPROGRESS` prefix ahead of `STUCK`. The wiring drift suite, the docstring site, the runbook's 24th triage step and the redirect-stub resolver all flip to the wired state in the same change, and `scripts/test_alarm_pointer_stub_resolution_doc_drift.py` gains the fourth pointer spec row. The canary-liveness body's window enumeration, stale at six since the stranded-check landing, is corrected to the eight windows it renders today. The canary-summary pair's file-size-ratchet rows reseed to the landed sizes (the growth is this landing's own new leg family, the #1224 reseed shape; the only-tightens contract is unaffected). The `docs/slo.md` entry stays line-neutral at its 1550-line ceiling per the #1251 deferral: the record's enumerations and integers moved in place, the class's coverage narrative stays single-sourced in the runbook step.
- Added the `cancelled-failure-count` mode of `scripts/startup_failure_patrol.sh` and its `Check for cancelled-but-failing main runs` step in `alert-canary.yml` (issue #1266): a `main` push whose CI job failed can end its run `cancelled`, and no detector could see that combination - every stable `kubestellar-mcp` release produced one silently. The canary now counts cancelled `main` runs hiding a failing job (the job-level read excludes legitimate merge-train cancels), files a tracker on a detected window, and the `CANARY_SUMMARY` record carries the `cancelled_failure_*` legs. The runbook gained the twin-push triage step (25th) and the Known Recurring Failure Signatures row for the goreleaserbot two-commit push shape. Both coverage docs' record enumerations name the new window (the integer moved to nine with the sweep; the review pass extended the enumeration and both triage-reading polarity lists that follow it, the #1251 sibling's shape), and the same review pass widened the three comment-count surfaces its own ninth window staled (the patrol workflow's canary-liveness step comment to nine, the alarm-pointer suite docstring to the five alarm bodies and four POINTER_SPECS rows, and the canary-summary suite's 21i marker naming the record's unbound ninth) rather than deferring them - the follow-up deferral initially recorded here pointed at issue #1268, which #1272 had already closed completed at this PR's merge-base, so nothing would have tracked the fix.
- `scripts/assemble_changelog.py` (the `Check changelog fragments are
  folded` step of `validate-formulae.yml`, the #1003 fold consumer)
  now emits a bounded `CHANGELOG_FOLD_SUMMARY:` record
  (status/fragments/folded/check) through `scripts/lib_emit_summary.py`
  (the Python owner of the shared `'<PREFIX>: {json}'` wire contract,
  #581) on every post-argument exit path, closing the #828/#1230 class
  one gate later (issue
  [#1277](https://github.com/kubestellar/homebrew-tap/issues/1277)):
  the gate was the one gate in `unit tests + drift check` whose verdict
  left no structured record, so a drift red (a PR landing fragments
  without folding them) read in the job log as ten green sibling
  records and one free-text `changelog drift: N unconsumed
  fragment(s)` stderr line - a responder opening the auto-filed
  `Workflow failure: Validate Formulae` tracker had to download the
  raw log to learn even how many fragments sat unconsumed. The
  `status` vocabulary is six members (`pass`, `drift`, `clean`,
  `fragment_error`, `no_changelog`, `ok`), `fragments` is the
  unconsumed-fragment count the drift verdict names, `folded` is the
  bullet count the fold path reports (`null` on the `--check` arms,
  which write nothing), and `check` is true/false for whether the CI
  `--check` mode ran (the string shape the bash twin's `strict` leg
  carries). The usage-error exit-2 path carries no record, the same
  rule the file-size ratchet holds. Regression coverage:
  `scripts/test_assemble_changelog.py` pins the exact record on every
  exit arm (clean, drift, duplicates-only drift, check-pass, dry-run,
  fold-ok, both refusals, and the usage exit emitting nothing;
  red-first verified: nine record tests fail on the pre-fix tree),
  and the new
  `scripts/test_assemble_changelog_record_doc_drift.py` (14 tests)
  holds both responder surfaces - `docs/slo/slo-structured-records.md`'s
  Formula-drift-health bullet (reseeded past its 210 ceiling with a
  manifest provenance note) and the failure runbook's new "Immediate
  Triage" step 26 - to the emission in both directions, the
  wiring-family shape. CONTRIBUTING's suite count moves 1403 -> 1426
  and the local-gates section documents the record both CLI forms
  print.
- `scripts/patrol-modes/push-dispatch-failure-count.sh`: the push/dispatch startup_failure detector (issue #1294's script half, the event-keyed complement of the event-caller arm). A run whose event is `push` or `workflow_dispatch` that concluded `startup_failure` with zero jobs is invisible to every detector this repository ran: the alert workflow's gate reads `workflow_run.conclusion == 'failure'` (a different conclusion, and the workflow_run arm cannot observe a startup_failure source at all - GitHub does not start the downstream run), the patrol's `list-runs` selects `.event == "pull_request_target"` inside its `--jq` projection, `event-caller-failure-count` keys on the watch table's names, `weekly-stale` reads a failing push run as fresh, the stuck windows scope to `queued`/`in_progress` statuses a completed startup_failure run is outside, and `stranded-check-count` requires an open PR a `main` push never has. The class is proven live on this tap: 14 OpenSSF Scorecard `push`-event `startup_failure` runs on `main` between 2026-06-24 and 2026-06-27 (run ids 28124166120 through 28281451972, each verified zero-job), filed by nothing and ended only by sync PR #137's scorecard.yml permissions reshape. The mode counts the class over the standard 26-hour window (`PUSH_DISPATCH_WINDOW_HOURS`, overridable) with both bounds server-side, the event filter riding the `--jq` projection, pagination on each page's raw count and a page-cap-exhausted walk fatal - the pd1-pd10 section of `scripts/test_startup_failure_patrol.push-dispatch.sh` regression-tests it, and the two arms (this mode and `list-runs`) partition the startup_failure space instead of double-counting it.
- `alert-canary.yml`'s `Check for push/dispatch startup failures` step (issue #1294's workflow half): reads the mode's count with the same capture-then-branch, `file-alarm` dedup and record-legs shape every detector step carries, filing the `Workflow failure: push or dispatched run that never started` tracker on a detected window, and the `CANARY_SUMMARY` record gains the `push_dispatch_status`/`push_dispatch_run_count`/`push_dispatch_action` legs (guarded by `PUSH_DISPATCH_ACTION_VOCABULARY` and the status/count and status/action coherence checks the stuck family established), pinned wired in both directions by `scripts/test_canary_summary_push_dispatch_wiring_doc_drift.py`. The runbook gains a 27th numbered triage step and the SLO doc's coverage-gap and canary-record entries record the tenth detector window.
- `EVENT_CALLER_WATCH_TABLE` widened to eight members: `copilot-automation.yml` joins (its `workflow_dispatch` runs are dropped by the burst projection's event-scoped select and by nothing else), and `scripts/test_event_caller_watch_table_doc_drift.py`'s `_prt_only` boundary now treats a `workflow_dispatch` trigger as breaking prt-only the same way a class event does - the correction the kubestellar-mcp sibling's `prt_only_events` rule documents, closing issue #1294's second (preventive) member.

### Changed
- `runbooks/scheduled-workflow-failure.md`'s Closing the Loop section
  widened the closing-keyword ban from "the fix PR's body or commits"
  to ANY PR kind (fix, record, or docs), and recorded the 2026-12-07
  morning that forced the widening: three premature closes of live
  burst trackers in one morning (#879's `Fixes #867` at 02:07:14Z, a
  direct close of #867 at 06:11:38Z with no all-clear comment, and
  #893's `Closes #890` at 11:23:15Z with 83 in-class runs in the
  window and the newest four minutes old).
- `scripts/check_burst_tracker_closes.py` (new): the close-event
  observer the contract was missing. A closed burst-tracking issue is
  compliant only when its own timeline carries the patrol's
  clean-window all-clear comment; a close without one is reported as
  a contract violation with the evidence, whatever closed it. Pure
  classification runs in CI on fixtures; the live `--audit <owner/name>`
  mode reads the real tracker timelines via read-only `gh api` calls
  and reports (verified live: it flags both #867 and #890).
- `scripts/test_check_burst_tracker_closes.py` (new): 10 assertions
  over the classification logic (red-first verified: neutralizing the
  all-clear check fails 6), including the pins that the audit's title
  key matches the patrol workflow's filing TITLE and that prose
  discussing a clean window does not satisfy the contract.
- `scripts/test_patrol_fix_verification_doc_drift.py`: four new pins
  keep the widened rule, its two new instances, and the audit-script
  pointer from being quietly narrowed away; the rule-1 pin follows
  the widened phrasing.
- The close condition ("the burst clears AND a patrol window reports a
clean pass") had a detector for its second half (the clean-window
step) but nothing observed the close event itself, so the contract was
honor-system. On 2026-12-07 it failed three times in one morning while
the burst was verifiably live; every premature close forces the patrol
to file a fresh tracker rather than comment on the existing one, and
the all-clear the closed issue was waiting for lands on a dead
timeline (#867 closed 06:11:38Z, re-filed as #890 at 08:24:03Z by the
same patrol). The live audit's wiring into the patrol workflow (failing
the job on a live violation) is specified in the runbook for a
workflows-capable lane, the same hand-off shape the parity gate used.
- `scripts/test_clean_window_heading_parity.py` (new): pins the
  clean-window all-clear heading across its two owners, mirroring the
  existing bash/Python parity suites
  (`test_emit_summary_parity.py`,
  `test_verify_release_artifacts_parser_parity.py`). It runs the real
  `startup_failure_patrol.sh clean-window-body` mode and asserts its
  first output line is byte-identical to
  `check_burst_tracker_closes.py`'s `CLEAN_WINDOW_HEADING`, plus a
  source-level pin that the bash renderer still writes the heading
  from a single literal printf line (the greppable landing spot when
  the parity assertion fails).
- The close-event audit added in #897 keys its all-clear detection on a
byte-exact heading that two files must keep in agreement by hand: the
bash mode that renders the evidence comment and the Python constant
that matches it. Neither suite pinned the other side, so a wording
change that updated the renderer and its own shell test in the same PR
left every suite green (36/36 shell, all Python) while the audit
silently reclassified every genuinely-compliant close as a contract
violation - verified red-first by editing both files together before
this test existed. The contract's other half (the tracker title the
audit filters on) already had exactly this cross-module pin
(`test_tracker_title_is_the_stable_filing_key`); the heading was the
one hand-synced string left unpinned.
- `scripts/check_burst_tracker_closes.py`: `classify_close` now
  recognizes the owner-ruling close shape (#906's root-cause close,
  #945's detector-replay close) beside the clean-window all-clear: a
  close whose tracker timeline carries a comment authored by the
  repository owner (the API's `author_association`
  `OWNER`/`MEMBER` field, now passed through with the body and the
  author login in `audit_repository`'s comment shaping) reads as
  compliant with the ruling named in its reason (`OK - owner-ruling
  close: the repository owner's evidence comment (...) is on the
  timeline`). A new exported pure half, `select_ruling_evidence`,
  finds the first OWNER/MEMBER comment; bot and outside comments
  (association `CONTRIBUTOR`/`NONE`, the shape every premature close
  in the class took) return nothing, so the ruling cannot be
  self-granted by the agent lanes that comment on these trackers
  daily. The all-clear heading keeps precedence (a timeline with both
  reads as an all-clear close), the per-close-event walk names the
  ruling on every verdict it satisfies (#906's collateral Dec-8 close
  now also reports OK with the ruling applied), and `--selftest`
  gained the owner-ruling fixture.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `OwnerRulingCloseTests` class (6 pure cases: the compliant verdict
  with the ruling named, the self-grant guard, the all-clear
  precedence, `select_ruling_evidence`'s find and miss, the MEMBER
  association, the per-close-event application on a reopened
  tracker), a new `OwnerRulingAuditWalkTests` class (2 in-process
  live-walk cases: the OK form end to end with the association
  pass-through, and the violation that stays when the owner
  association is stripped), and the selftest fixture verdict pinned.
  Red-first verified: 4 of the 6 pure cases and the live-walk OK case
  fail against the pristine script and shaping.
- `runbooks/scheduled-workflow-failure.md`: both dated records that
  rule the owner closes expected (#906 in the fifth-day record, #945
  in the 2026-12-10 second record) now say the audit has learned to
  read that ruling from the evidence itself, with the OK form, the
  association it keys on and the self-grant guard stated; the
  Closing-the-Loop audit bullet carries the second compliant shape
  beside the all-clear, and the measured summary line is updated
  (`4 tracker(s), 7 close(s), 4 contract violation(s)` on this tap:
  the three owner-ruled close events report OK across two trackers
  (#945's one close, #906's two - the ruling applies to both its
  closes), the four collateral closes stay violations).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: the two
  ruling pins follow the records' past-tense forms, and three new
  tests hold the recognition (the fifth-day sentence, the second
  record's OK form, association key and self-grant guard) so a fresh
  `--audit` run printing OK for #906/#945 has its cause recorded.
- The runbook ruled both owner closes "expected VIOLATION" and left the
reinterpretation to the reader: every fresh `--audit` run (the patrol
workflow runs it daily) re-printed
`#945 closed 2026-12-10T14:35:01Z: VIOLATION` and
`#906 closed 2026-12-09T15:40:13Z: VIOLATION` against a runbook that
says those exact lines are expected - the audit's own output
contradicted its recorded contract on every run, and a responder
reading the audit line first had no way to know the ruling applied
without reading two dated runbook records. The evidence the rulings
rest on is already on each tracker's timeline (#906: the owner's
15:40:09Z `Fixed:` comment; #945: the 14:34:59Z closing comment one
second before the close), and the audit's comment read already
fetches the field that identifies it, so the audit can read the
ruling from the evidence it already has rather than from a
hand-maintained exemption list. The association field is also the
self-grant guard: bots and outside contributors never carry it, so
the recognition cannot weaken the audit for the closes that actually
violated the contract (the four collateral closes on #867/#890 stay
violations). Measured live after the change:
`4 tracker(s), 7 close(s), 4 contract violation(s)` (was 7
violations), with the three owner-ruled close events (two trackers)
carrying the ruling in their reason strings.
- Issue #953 follow-on (the audit half of the replay-close ruling the
runbook's 2026-12-10 second record documents).
- `scripts/check_burst_tracker_closes.py`: the live `--audit` walk now
  walks the `state=open` issue listing beside the `state=closed` one
  (same page walk and loud page-cap refusal per state, deduped by
  tracker number with the closed walk first), reads each tracker's
  close-event history from the events endpoint (paged to its end with
  an `EVENTS_PAGE_CAP` loud refusal - a missed close event is a missed
  verdict, the same truncation polarity the listing walk and the #921
  comment guard carry), and emits **one verdict per close event**
  judged by the existing all-clear rule against the tracker's shared
  comment timeline. A violation on a currently-open tracker notes the
  reopen in its reason. The finally-closed fallback (no close events
  readable) still judges the listing's `closed_at`, so the previous
  three-verdict output on this tap is a subset, not a rewrite: the
  audit now reports six verdicts where it reported three. The summary
  line counts trackers AND closes (`3 tracker(s), 6 close(s), 6
  contract violation(s)`), the `--selftest` smoke test gained the
  reopened-tracker fixture, and `classify_tracker_closes` /
  `select_close_events` are exported pure halves for the suite.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `ClassifyTrackerClosesTests` class (5 cases: one verdict per close
  event, reopened tracker keeps its past closes, compliant reopened
  close notes nothing, the finally-closed fallback, the event
  selection's filter and order) and a new `ReopenedTrackerAuditTests`
  class (6 cases: the reopened tracker in the open listing audited,
  the closed-reopened-closed shape judging all three closes, dedup
  when a tracker appears in both listings, the events walk paging to
  its end, the events cap refusal, the dead events query failing
  loudly), plus the existing live-mode fixtures extended for the open
  listing and events reads. Red-first verified: 23 failures/errors
  against the pristine script.
- `runbooks/scheduled-workflow-failure.md`: the audit-contract bullet
  now states the per-close-event rule, the open-listing walk, the
  events-read cap, and the sibling lineage, with the tap's own
  six-closes-vs-three-judged measurement.
- `scripts/test_patrol_fix_verification_doc_drift.py`: the audit-rule
  pin follows the widened bullet heading, and a new pin holds the
  per-close-event contract and the open-listing walk in the runbook.
- The audit judged one verdict per finally-closed tracker from the
listing's `closed_at`, so both halves of the collateral-close class it
exists to observe were invisible to it: a collateral-closed tracker
that a lane reopens (the established remediation - this tap's own #867
and #906 both lived it) returns to `state=open` and vanishes from the
closed-only walk with its past closes, and a closed-reopened-closed
tracker has only its final close judged. Measured live before the
change: this tap's three burst trackers carry six close events, the
audit reported three. Every sibling repository that runs this audit
fixed the identical gap on live data (console-kb #4131, where the
wired audit step reported `trackers:0` over a tracker with five
recorded collateral closes; kubestellar-mcp #1533; docs #7869 carried
the per-close-event contract from day one), and the tap is the
Python original the whole lineage descends from.
- Issue #937.
- `runbooks/scheduled-workflow-failure.md`: the Immediate Triage
  section gains step 10 for the `workflow push-concurrency gate: FAIL`
  banner (the runbook previously ended the gate family at the
  job-timeout, action-pin and PR-filter-parity steps, so a red
  `path filters cover invoked files` check caused by the concurrency
  gate reached a maintainer with no entry to read). The entry names
  the banner, the `workflow-paths` job of `actionlint` and
  `scripts/check_workflow_concurrency.py`, and teaches the remedy:
  the listed push-triggered workflow needs the same
  `cancel-in-progress: true` group its siblings carry, and a
  `pull_request`-only workflow is out of the gate's scope. The former
  step 10 (PR-filter parity) renumbers to step 11.
- `scripts/lib_gate_doc_drift.py` (new): the shared actionlint-gate
  doc-drift assertion bodies plus the per-gate suite factory
  `make_gate_doc_drift_tests`, extracted from
  `scripts/test_check_workflow_timeouts_doc_drift.py` (the family's
  first member) so the three gate suites carry only their gates'
  constants and the jscpd ratchet (baseline 0) stays green - the same
  extraction `lib_wiring_doc_drift.py` performed for the wiring-state
  suites. On the 100% coverage ratchet via the discovery-imported
  duty source (`.coveragerc` and `scripts/coverage_gate.py`'s
  `--include` default, kept in sync with
  `scripts/test_coverage_gate.py`'s expectations).
- `scripts/test_check_workflow_concurrency_doc_drift.py` (new): pins
  `docs/slo.md`'s push-concurrency bullet and the new runbook step 10
  to the gate's actual wiring - the script and test exist, the
  workflow still runs `python3 scripts/check_workflow_concurrency.py`,
  the banner text is unchanged, and both docs keep naming the banner,
  job and script path, plus the remedy needles.
- `scripts/test_check_workflow_action_pins_doc_drift.py` (new): the
  same six pins for the action-pin gate's bullet and its existing
  runbook step 9, closing the fourth column's other empty cell (the
  runbook entry had landed with the gate but nothing held either
  document to the wiring).
- `scripts/test_check_workflow_timeouts_doc_drift.py`: refactored onto
  the shared factory; its five assertions and failure messages are
  unchanged in substance.
- `docs/slo.md`: each of the three gates' Workflow-lint health bullets
  now names its triage step and its drift suite, so the coverage claim
  in the doc and the test that pins it point at each other.
- Four regression gates run as sibling steps in `actionlint.yml`'s
`workflow-paths` job, and the repository's own convention for each is
three surfaces: the slo.md bullet, a runbook triage entry keyed on the
failure banner, and a drift suite pinning both to the wiring. The
timeout and parity gates have all three; the push-concurrency gate had
only the bullet (its wiring, 366ac8d5, predates the convention's full
shape and skipped the runbook edit its changelog fragment describes as
"the way the timeout and path gates already do"), and the action-pin
gate had the bullet and the runbook entry but no suite. A red check
from the concurrency gate therefore reached a maintainer through a
runbook that had no entry for it, and both gates' doc entries could
silently rot in either direction with no failing test - the exact
silence the timeouts suite exists to break for its sibling. Filed as
#935.
- `CONTRIBUTING.md`'s "Sign-off and review" section gained a
  "PRs from forks: workflows await maintainer approval" subsection:
  GitHub gates fork-PR workflow runs for first-time contributors until
  a maintainer approves them, so those PRs' Checks tab shows
  `Homebrew CI`, `Validate Formulae`, `CodeQL Analysis`, and
  `Copilot DCO` in the `action_required` state instead of running.
  The subsection says what the state means, how a maintainer starts
  the runs (PR page -> Checks -> the awaiting workflow ->
  "Approve and run"), that a new push can re-arm the gate, and that
  the required checks cannot report before the approval - so a fork
  PR's checks sitting unstarted is this gate, not broken CI.
- PR #860 (a fork PR from a first-time contributor) has had all four
`pull_request` workflows sit `action_required` on every head commit
since 2026-12-05 (12 runs across three heads, each push re-arming the
gate), and the contributor asked for the approval click four times in
PR comments. Nothing in the repository told either side what the state
was: `action_required` is GitHub's first-contribution fork gate, not a
CI failure, and the required merge contexts cannot start until it is
approved. The gap is documentation only - no workflow edit is wanted,
matching the runbook's no-workflow-churn rule while the
sibling-correlated `pull_request_target` burst is live.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  `WARNING_ONLY` grace-period switch flipped from `True` to `False`,
  so a scheduled-workflow failure-signal drift (an unwatched
  scheduled workflow, a watched name with no workflow, a drifted
  invariants set or doc enumeration) now fails the suite instead of
  emitting a `::warning::` annotation and staying green. The flip is
  the enforcement step the owner ruling on
  kubestellar/console-marketplace#1200 prescribed ("do it, as a
  warning-only gate first (one release), then enforce"); the grace
  period elapsed with the gate green through the 2026-12-10 07:48 UTC
  scheduled `validate-formulae.yml` run and the 08:31 UTC main-push
  run that followed it. No test bodies change: the switch pin accepts
  either literal, and the derivation cases were written hard-gated on
  the constant.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the two
  record surfaces say the gate is enforcing (and record the
  completed flip with its evidence) rather than "warning-only for
  now", so a reader triaging a future gate failure is not told to
  expect a non-failing warning.
- Closes #932 (the tracked remainder: the enforcement flip).
- `runbooks/scheduled-workflow-failure.md`: the Immediate Triage
  section gains steps 12 and 13 for the two gates that joined the
  `workflow-paths` job of `actionlint` on 2026-12-13 - step 12 for the
  `contributing-count-drift:` banner
  (`scripts/check_contributing_count_drift.py`, wired in #997) and
  step 13 for the `workflow mode-env gate: FAIL` banner
  (`scripts/check_workflow_mode_env.py`, wired in #1008). The runbook
  previously ended the gate family at step 11 (PR-filter parity), so a
  red `path filters cover invoked files` check caused by either new
  banner reached a maintainer with no entry to read. Each entry names
  the banner, the job, the script and the remedy (write the suite's
  number into the local-gates comment for the count-drift gate; bind
  the missing env var on the step for the mode-env gate).
- `scripts/test_check_contributing_count_drift_doc_drift.py` (new):
  six pins holding the gate's slo.md bullet and the new runbook step
  12 to its actual wiring - the script and test module exist,
  `actionlint.yml` still runs the gate, the banner prefix is
  unchanged, and both documents keep naming the banner, job, script
  and test paths, plus the remedy needles.
- `scripts/test_check_workflow_mode_env_doc_drift.py` (new): the same
  six pins for the mode-env gate's slo.md bullet and runbook step 13.
- `docs/slo.md`: two new "Workflow-lint health" bullets naming each
  gate's script, test module, job, banner, class history (#969 and the
  #995 merge race; #982 and #983 plus the runner-default correction),
  wiring PR numbers, triage step number and drift suite path.
- `CONTRIBUTING.md`: the local-gates Python suite count carried to
  876 (the 12 new doc-drift tests, enforced by the count-drift gate
  itself in the same change).
- The repository's own convention for every landed
`workflow-paths` gate is three surfaces (the slo.md bullet, a runbook
triage entry keyed on the banner, and a doc-drift suite pinning both
documents to the wiring), completed for the earlier gates by #813 and
#935/PR #936. The count-drift and mode-env gates' wiring PRs (#997,
#1008) landed the workflow steps with none of the three - the #935
omission class recurring on the next generation of gates. Both gates
are already live on every workflow-file PR and push, and the
count-drift banner already fired on main once (tracker #995), so the
runbook gap was live, not theoretical. Filed as #1010.
- The startup-failure patrol now posts the all-clear on the
  burst-tracking issue when a window comes back clean: a new
  `clean-window-body` mode in `scripts/startup_failure_patrol.sh`
  renders the resolution comment (clean window, close condition,
  patrol-run link), and the workflow gains a
  `Comment resolution on existing issue for a clean window` step gated
  on `run_count == 0` plus an open dedup issue.
- The dedup `Check for existing open issue` step now also runs on a
  clean window (`if: always() && steps.list.outcome == 'success'`),
  since the resolution step needs to know whether a tracking issue is
  still open; a failed query still skips it.
- The `PATROL_SUMMARY` record's `action` vocabulary gains
  `clean_window` (a clean window with an open tracking issue that got
  the resolution comment), keeping `none` for a clean window with no
  open issue.
- `runbooks/scheduled-workflow-failure.md`'s Closing the Loop section
  documents the delivered all-clear, and
  `scripts/test_startup_failure_patrol.sh` pins the new mode's body
  contract, lookback override, missing-env and stdout-only behavior.
- The burst-tracking issue's own close condition ("closes when the burst
clears and a patrol window reports a clean pass") had no detector for
its second half: on a clean window every patrol step was skipped, so
the patrol went silent exactly when the issue was waiting for its
all-clear (#867). The resolution comment closes that loop while keeping
the close itself a human act.
- Refs #867
- `scripts/startup_failure_patrol.sh`: `list-runs` resolves a burst
  cutoff and drops every run created before it, in the
  console-#25668 order (the earliest active enabling policy's
  `created_at` from `repos/<owner>/<repo>/actions/policies`, then the
  `POLICY_CUTOFF` env override, then the recorded activation instant
  `2026-12-09T15:27:20Z`). The policies endpoint answers the 403
  shape the repository token gets live, so the fallback is loud on
  stderr, never silent; a malformed `POLICY_CUTOFF` exits 1 instead
  of widening the window; epoch 0 legitimately disables the cutoff
  for the window-filter tests. A window holding only pre-policy runs
  now reads as a clean window, so the #945-class re-filing (settled
  history counted as current failure) resolves instead of re-filing.
- `scripts/test_startup_failure_patrol.sh`: five new test groups
  (drop-pre-policy/keep-post-policy, all-pre-policy clean window,
  disallowing-policy no-cutoff arm, 403 and recorded-default
  fallbacks, malformed-override refusal); the stub helpers answer the
  policies endpoint with the 403 shape so the window-filter tests
  keep their semantics, and the existing lookback-pinning cases set
  `POLICY_CUTOFF` to the epoch to stay pinned on the lookback.
- `runbooks/scheduled-workflow-failure.md`: a dated record of the
  cutoff's contract (the owner's named detector follow-up, now
  implemented), after the 2026-12-10 second record.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: five new
  drift pins hold the record, the shared activation instant in both
  the runbook and the script's `DEFAULT_POLICY_CUTOFF_ISO`, and the
  SLO doc's companion entry.
- `docs/slo.md`: the burst-class SLI now counts "at least one
  post-policy `startup_failure` before filing".
- The 2026-12-10 patrol slot filed #945 over 22 pre-recovery-tail runs
(the newest the 14:54:44Z Dec-9 run the fifth-day record already
named), all created before this repository's Actions policy 28097
re-allowed `pull_request_target` at ~15:38 UTC on Dec 9: settled
history counted as current failure. The owner closed the tracker as
detector replay and named the follow-up - "ignore runs older than the
policy's activation" - as tracked separately. The canonical
implementation landed in kubestellar/console#25668, whose
sibling-sync list names this repository; kubestellar-mcp#1553 and
console-marketplace#1284 ported it to their shell copies. This is
this repository's port: the same resolution order, the same loud
fallbacks, and the same refusal contract, so the six patrol copies
agree on what counts as a burst.
- `README.md`'s Community bullet list had two adjacent rows for the
  Google Groups mailing lists: `Mailing list` (kubestellar-dev, from
  #841) and `Mailing lists` (kubestellar-dev + kubestellar-users, from
  #929). They are now one row keeping #929's two-list coverage and
  folding #841's "announcements and design proposals" wording in.
- #929 added its bullet without removing the near-duplicate #841 had
already landed, so the list advertised kubestellar-dev twice in
consecutive lines. The one-line follow-up was offered to #929's author
in their PR celebration; a week later it was still unclaimed, so it is
folded into this docs pass per that offer.
- `README.md`'s kubestellar-console Configuration table gained the two
  `.env` variables the pinned `start.sh` reads but the table omitted:
  `FEEDBACK_GITHUB_TOKEN` (including the `GITHUB_TOKEN` alias the script
  accepts and the non-interactive note it prints when the token is unset)
  and `FRONTEND_URL` (with the console binary's actual default,
  `http://localhost:8080`, not a vague "computed").
- The `.env` heredoc example in the same section gained a commented
  `FEEDBACK_GITHUB_TOKEN` line, so the recipe the README hands a
  `curl | bash` reader now covers issue submission without opening the
  script's source.
- The quick-start pins `v0.4.0` and tells the reader to create the `.env`
file `start.sh` loads, but the table above that instruction listed only
`GITHUB_CLIENT_ID`/`GITHUB_CLIENT_SECRET` while the same file's reader
surface at that tag is four variables: the script reads
`FEEDBACK_GITHUB_TOKEN` (persisting it, accepting `GITHUB_TOKEN` as an
alias, prompting interactively, and printing an add-it-to-`.env` note on
a non-tty run) and the console binary it launches reads `FRONTEND_URL`
(`pkg/api/config.go:210`, default `http://localhost:8080` from
`pkg/api/buildinfo.go`). A reader following the README's own `.env`
recipe could not enable the Contribute / Bug Report dialog without
going to the script's source, which is where the script itself points
them. Fourth instance of the entry-point doc inventory class reported
on the open gate proposal kubestellar-mcp#1448; this is the tap-side
doc repair, independent of that proposal's gate ruling.
- `runbooks/scheduled-workflow-failure.md`: a new sixth-firing
  subsection (after the fifth-day record, the same `####` shape the
  four prior firing records use) records the 2026-12-10 patrol slot:
  run 48504581852 (08:26:11Z, `schedule`, `success`), `PATROL_SUMMARY
  {"status":"burst","run_count":"22","lookback_hours":26,
  "action":"issue"}`, 22 in-window in-class runs across 5 branches
  (all pre-recovery tail - the newest is the 14:54:44Z Dec-9 run the
  fifth-day record already names), the dedup step finding no open
  tracker and the `Open new issue` step filing #945 at 08:26:22Z (the
  fifth tracker in the #867 -> #890 -> #906 -> #945 line, the first
  filed for a burst tail rather than a live burst); the post-policy
  inversion through the patrol moment (52 `pull_request_target` runs
  from 15:38:49Z Dec 9 through 08:26:30Z Dec 10: 27 `success`, 25
  `skipped`, zero `startup_failure`, across 10 branches (the first
  post-gate run itself is one of the 52, on `fix/issue-858`),
  re-derivable from the same `created=` range query); the audit-step
  checkout race (the run checked out head `4d108cb` at 08:26:12Z,
  five minutes before #938's widened per-close-event audit merged at
  08:31:43Z, so
  its `Audit closed burst trackers` step printed the pre-widening
  form `3 closed tracker(s), 3 contract violation(s)` while main's
  audit prints `3 tracker(s), 6 close(s), 6 contract violation(s)`;
  the 2026-12-11 08:13 UTC slot is the first patrol run that
  executes the widened audit); and the responder guidance against the
  live tracker (keep #945 open until the 2026-12-11 clean-window
  all-clear, then close on that comment - never a keyword).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: a new
  sixth-firing test group (7 tests) pins the record - the heading,
  the run id and tracker number, the `action":"issue"` summary form,
  the 22-run / 5-branch counts and the newest-run boundary, the
  inversion counts, the audit-race cause and both verdict forms (the
  two forms as whitespace-flexible regexes, the reflow_safe rule),
  and the responder guidance - so the sixth-day firing cannot
  silently drop out of the record chain.
- The fifth-day record's closing act predicted the 2026-12-10 patrol
filing verbatim, and the prediction came true - but the runbook's
record chain ended at the prediction, so the filing that actually
happened (issue #945, its 22-run tail, the inversion that held
through the patrol moment) had no receipt, and a responder reading
the runbook after the fact found a prediction with no record of its
fulfillment. Worse, the Dec-10 run's own audit step printed the
pre-#938 verdict form because its checkout landed five minutes
before #938 merged: the Dec-11 patrol run will print the widened
form (6 closes, not 3), and without the race recorded in the runbook
a log diff between the two days reads as a script regression instead
of a checkout-time race. The scanner lane's sibling-corroboration
comments on #945 carry the org-wide facts, but comments on an issue
are not a runbook record - this repository's incident-record
discipline (the Dec-6 through Dec-9 chain) puts each firing's facts
in the runbook with drift pins, because this repository deliberately
has no live-fetch liveness guard on the tracker contract and the
pins are the only automated red.
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  section gains a dated record of the 2026-12-12 keyword closes - both
  of that morning's auto-filed failure trackers were closed by closing
  keywords in their fix PRs at merge time, with zero runs of either
  workflow at the fix SHA. `Workflow failure: Alert Workflow Canary`
  (#983) closed 2026-12-12T12:40:43Z, two seconds after PR #984
  merged, by the `Closes #983` in its body; `Workflow failure:
  Startup Failure Patrol` (#985) closed 2026-12-12T09:49:31Z, one
  second after PR #986 merged, by the `Closes #985` in its body. The
  record states the two structural facts a responder needs: the patrol
  fix could have been verified the same minute through the
  dispatch-and-verify rule's own command and was not, and the canary
  DOES carry a `workflow_dispatch` trigger (beside its `schedule:`
  entry since #709), so the dispatch rule is followable for a canary
  fix the same minute too - it was simply never taught for the canary,
  and the record now names the canary's dispatch command beside the
  patrol's.
  It also records that neither close has a mechanical observer (the
  close audit judges only the burst-tracker title), and carries the
  responder guidance: if the 2026-12-13 slots (canary 06:30 UTC,
  patrol 08:13 UTC) redden, reopen the corresponding tracker rather
  than letting the next firing fork a fresh issue (the #867 -> #890
  -> #906 shape).
- `scripts/test_patrol_fix_verification_doc_drift.py`: nine new pins
  holding the record to its measured facts (the heading, the
  zero-runs claim, both closes' timestamps and keywords, the skipped
  dispatch, the canary's followable dispatch rule and its command,
  the audit-scope gap, and the reopen guidance), plus one workflow
  pin checking the canary's `workflow_dispatch` trigger exists in
  `alert-canary.yml` itself (the mirror of the patrol's own pin),
  red-first verified: with the runbook record reverted the new
  record pins fail; with it present the suite is 29/29. These
  are the keyword ban's fourth and fifth firings (after #843/#842,
  #879/#867 and #893/#890 on 2026-12-07); without the pins the only
  receipt either close has is the closed issue's own timeline.
- Issue
  [#993](https://github.com/kubestellar/homebrew-tap/issues/993):
  the keyword ban widened to "ANY PR kind" on 2026-12-07 (#897) and
  fired twice more five days later, both times by fix PRs whose own
  bodies named the next scheduled run as the live verification. The
  ban has no mechanical enforcement for non-burst tracker titles, so
  the runbook record plus its pins are the only durable receipt of
  the pattern; the audit-scope extension stays specced on the issue as the
  follow-up half. The finding's original claim that the canary lacks
  a dispatch trigger was corrected against the workflow file itself:
  `alert-canary.yml` has carried `workflow_dispatch:` beside its
  `schedule:` entry since it was created (#709), so no workflow edit
  is needed - only the teaching the record now carries.
- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  second day, and the patrol's second firing (2026-12-07 record)"
  subsection recording the patrol's second live detection: run
  47779961955 (2026-12-07 08:24 UTC, success) found 92 in-window
  runs across 17 branches and, finding no open tracker (the Dec-6
  one, #867, was closed completed at 06:11:38Z), auto-filed #890 as
  a fresh burst tracker.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, issue, run count, branch count) so
  the patrol's firing history cannot silently regress to a
  single-day framing.
- The 2026-12-06 recurrence record ends at the patrol's first firing
(#867). The burst ran on, and the patrol fired again the next day on
a window the record does not mention; a reader re-verifying the
runbook against the Actions API finds 92 in-class runs (51 from Dec
6, 41 from Dec 7 through 07:50:59Z, the four dependabot bumps among
them) the record is silent about, and cannot tell whether the patrol
detected the second day at all. The firing is also the patrol's
first fresh-tracker filing (its first firing commented on the then-
open #867), so the record now shows both halves of the dedup design
working: comment when a tracker is open, file when none is. The
classification is unchanged (external, sibling-correlated; zero
`pull_request_target` successes in this repository since 2026-11-30,
workflow files unchanged since `bf2132a`), so the response ladder's
no-workflow-churn step still applies.
- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  third day, and the patrol's third firing (2026-12-08 record)"
  subsection recording the patrol's third consecutive daily
  detection: run 48018710200 (2026-12-08 08:21 UTC, success) found
  66 in-window runs across 15 branches (42 on 2026-12-07 through
  16:28:58Z, 24 on 2026-12-08 through 04:54:17Z; PR Verifier 20,
  Copilot PR Automation 16, Greetings 15, AI Fix with Copilot 15)
  and, finding no open tracker, auto-filed #906 as a fresh burst
  tracker - and records *why* none was open: record PR #893's
  `Closes #890` keyword had closed the Dec-7 tracker at
  2026-12-07T11:23:15Z while the burst was verifiably live, the
  second premature close the closing-keyword ban predicts, flagged
  as a contract violation by
  `scripts/check_burst_tracker_closes.py --audit`.
- The Closing the Loop widening bullet now carries the receipt for
  its predicted cost: #893's keyword close forced the patrol's next
  firing to file #906 as a third fresh issue instead of continuing
  #890's timeline with a dated comment, so the per-day count record
  is split across three issues (#867, #890, #906).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, issue, run count, branch count, the
  premature-close causal chain, the zero-success streak's dated
  anchor, and the Closing the Loop receipt) so the firing history
  cannot silently regress to a two-day framing.
- The 2026-12-07 record ends at the patrol's second firing (#890).
The burst ran into a third day, the patrol fired again on a window
the record does not mention, and the reason this firing *filed*
rather than commented is itself an operational event worth
recording: the prior tracker had been keyword-closed by the record
PR that documented it, which is exactly the close kind the Closing
the Loop section banned two days earlier. A reader re-verifying the
runbook against the Actions API finds 66 in-class runs and a third
open tracker the record is silent about, and cannot tell whether
the patrol detected the third day or why the count record forked.
The classification was re-derived per the ladder, not inherited
(zero-jobs signature on the newest window run; sibling-correlated
across all five siblings in the same window; at ~18:00Z the burst
still 100% in-class org-wide with every `pull_request_target` run
of the day in all six repositories concluding `startup_failure`),
so the response ladder's no-workflow-churn step still applies.
- `runbooks/scheduled-workflow-failure.md`: the two present-tense
  count-record sentences in the Dec-8 and Dec-9 firing records ("#906
  is the running count record" / "#906 remains the running count
  record") flipped to the finalized form, and a new fifth-day
  subsection records the burst's end by remedy: repository Actions
  policy 28097 re-allowing `pull_request_target` (~15:38Z), the three
  boundary runs (first healthy start 48338942930 at 15:38:49Z, first
  `success` 48351494657 at 16:38:00Z, last in-class run 48329667662
  at 14:54:44Z; 43 in-class runs on Dec 9), the owner's close of #906
  at 15:40:12Z on that evidence, the ruling that the close audit's
  VIOLATION line for #906 is expected (a deliberate non-standard
  close: no clean window was ever observed while the tracker was
  open, because the remedy ended the burst first), and the responder
  guidance that the 2026-12-10 patrol's fifth tracker for the burst's
  tail is expected - keep it open until the 2026-12-11 08:13 UTC
  patrol posts the first clean-window all-clear, then close on that
  comment.
- `docs/slo.md`: the alert-coverage gap entry's patrol narration
  gained the end-of-burst sentence (ended 2026-12-09 by remedy,
  tracker #906 closed 15:40:12Z, record finalized not rotated, first
  clean window 2026-12-11), so the SLO doc's coverage claim is dated
  rather than open-ended.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: a new
  fifth-day test group (9 tests) pins the finalized state - the
  heading, the boundary run ids, the policy id, the close timestamp,
  the finalized clause, the audit ruling, the responder guidance, the
  Dec-9 day count, and the slo.md end-of-burst sentence - and an
  `assertNotIn` pair fails if either stale present-tense phrase
  returns.
- The burst ended on 2026-12-09 by root-cause remedy, and the owner
closed the count-record tracker #906 at 15:40:12Z on that evidence.
The runbook's recorded close contract (the clean-window all-clear
comment) was never satisfied - no clean window was observed while the
tracker was open, because the remedy ended the burst before any
patrol window could come back clean - so the close audit correctly
reports the close as a VIOLATION with no ruling recorded anywhere.
Meanwhile the runbook still described #906 as the live count record
in two places, and the 2026-12-10 08:13 UTC patrol (whose 26-hour
lookback still contains the Dec-9 pre-14:54Z in-class runs) finds no
open tracker and files a fifth one: a responder reading the runbook
first would expect a continuation comment on #906 that can never
arrive. This repository deliberately has no live-fetch liveness guard
on the tracker contract, so the drift pins are the only automated
defense; the suite pinned the pre-finalized state as green, which is
the same silence the pins exist to break. The wording adopts the
finalized form the console-marketplace runbook merged for the same
owner action in the same hour (its PR #1259, tracker #1238), so the
sibling repositories' records read the same class the same way.
- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  fourth day, and the patrol's first comment-continuation
  (2026-12-09 record)" subsection recording the patrol's fourth
  consecutive daily detection: run 48260730204 (2026-12-09 08:25:41
  UTC, schedule, success, `action: comment`) found 64 in-window runs
  across 12 branches (39 on 2026-12-08 through 18:43:34Z, 25 on
  2026-12-09 through 07:42:26Z; PR Verifier 24, Copilot PR Automation
  20, Greetings 10, AI Fix with Copilot 10) and - unlike the three
  filings before it - commented the window on the open Dec-8 tracker
  #906 instead of filing a fifth issue, because the 04:31:44Z bare
  reopen of #909's 19:00:43Z keyword close held.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, comment anchor, run count, branch
  count, the `action: comment` summary, the #909 close / 04:31:44Z
  reopen causal chain, and the zero-success streak's dated anchor) so
  the firing history cannot silently regress to a three-day framing
  and the reopen rule's positive control cannot be dropped.
- The 2026-12-08 record ends at the patrol's third firing, which filed
a fresh tracker because the Dec-7 one had been keyword-closed. The
burst ran into a fourth day and the patrol fired again, but this time
the dedup arm found the reopened #906 open and commented instead -
the first time in this burst the count record continued on one
timeline rather than forking. That difference is operational
evidence, not routine dedup: it is the positive control for the
reopen rule the prior records could only state (reopen a prematurely
closed tracker bare, and the next patrol continues it), it proves the
patrol's comment path works on a live tracker (the clean-window
comment arm of the close condition has never fired on this burst),
and a reader re-verifying the runbook against the Actions API on
2026-12-09 finds 64 in-class runs and a fourth dated comment the
record was silent about. The classification was re-derived per the
ladder, not inherited (zero-jobs signature on the newest window run
48254268894; sibling-correlated across all five siblings through
06:16-09:05Z the same morning; zero `pull_request_target` successes
org-wide since 2026-12-02T06:02:28Z), so the response ladder's
no-workflow-churn step still applies.
- `runbooks/scheduled-workflow-failure.md`: the sixth-day record's
  responder guidance (keep #945 open until the 2026-12-11
  clean-window all-clear) is now quoted inside a blockquote that
  carries its superseded marker, and a new dated subsection after it
  ("#### The owner closed the fifth tracker as detector replay
  (2026-12-10 second record)") records the owner's close of #945 at
  2026-12-10T14:35:01Z: the closing rationale (detector replay, not
  a live incident - the per-repo `pull_request_target` Actions
  policy 28097 already fixed the root cause on 2026-12-09, current
  runs healthy, the patrol's 26-hour lookback still reaches
  pre-policy runs), the org-wide sibling closes in the same minute
  (console#25661, console-marketplace#1276, console-kb#4143,
  docs#7882; kubestellar-mcp#1502 reopened and open), the ruling
  that the close audit's VIOLATION line for this close is expected
  (the #906 precedent for evidence-backed non-standard closes), the
  fact that the promised 2026-12-11 clean-window artifact cannot
  land (the patrol's resolution step comments only on an open
  tracker, and every tracker in the line is closed), the triage rule
  for a future patrol re-file (close as duplicate of the resolved
  root cause per the ruling, not a new burst cycle), and the note
  that the owner's named detector follow-up (ignore runs older than
  the policy's activation; per-repo dedupe) had no open tracker in
  any of the six kubestellar repositories as of 2026-12-10 ~15:00Z.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: a new
  replay-close test group (9 tests) pins the record - the heading,
  the close timestamp, the superseded marker, the policy remedy, the
  sibling-closes line, the expected-audit ruling, the
  unreachable-all-clear statement, the re-file triage rule, and the
  untracked-followup note - so the owner's override of the
  sixth-day guidance cannot silently drop out of the record chain.
- The sixth-day record's responder guidance was committed at
14:24:29Z (`ef8cf64`); the repository owner overruled it eleven
minutes later by closing #945 directly (14:35:01Z, `not planned`,
with a documented rationale), and the record reached `main` only
with PR #950's merge at 14:36:41Z, roughly 100 seconds after the
close. The runbook on main therefore taught a contract the
owner had just overridden: it told a responder to keep a closed
tracker open, warned that any early close was a contract violation
without recording that the owner's own close was exactly that, and
promised a 2026-12-11 clean-window all-clear comment that the
patrol's workflow structurally cannot post on a closed tracker line
(the resolution step is gated on an open dedup issue). A responder
triaging the next patrol re-file (the 26-hour lookback still holds
pre-policy tail runs) would have followed the runbook into waiting
for an artifact that never arrives. This repository's
incident-record discipline puts each state change of the tracker
line in the runbook with drift pins; the owner's ruling is the
latest state change and the pins are the only automated red.
- `.github/workflows/validate-formulae.yml`'s "Enforce shell coverage
  gate" step raises `SHELL_COVERAGE_MIN` 80 -> 95, the re-derivation
  issue #1004's recommendation names now that the gate's denominator
  is clean: with the `\.py` exclusion landed in the same PR, the
  observed main floor is 97.69% (1013/1037 lines, identical on main
  runs 49070714499, 49083646695 and 49088731100 across two different
  head commits), so 95 keeps run-to-run variance headroom below the
  floor while closing most of the ~14-point band the polluted
  denominator left unmeasured (the 80 of issue #990 was calibrated
  against the 82.36%-reading aggregate, which was really ~80% of real
  shell lines). The step's comment records the calibration evidence.
- `scripts/test_shell_coverage_ratchet_wiring.sh` (new): pins that the
  workflow's ratchet value stays at or above the clean calibration,
  red-first verified (it fails against a workflow still carrying
  `SHELL_COVERAGE_MIN: "80"`), the same discipline
  `scripts/test_validate_formulae_kcov_pin.sh` applies to the kcov
  clone's SHA pin.
- `scripts/shell_coverage_gate.sh`'s header comment (the `--help`
  usage text) now states the 95 ratchet and its clean-denominator
  calibration instead of the pre-#1004 80/82.36% numbers.
- The 60 -> 80 ratchet (issue #990) was set while kcov's experimental
Python instrumentation was folding 175 dead `.py` lines into the
merged `percent_covered`: 83.58% reported meant only ~80% of the
actual shell lines were covered. Leaving the gate at 80 after the
denominator is cleaned would keep a ~14-point band in which a real
shell regression lands green, which is the exact regression class the
ratchet exists to catch. Re-deriving in the same PR (rather than a
follow-up) also keeps the value and the denominator semantics in one
reviewable unit: no green run ever exists with a clean denominator
guarded by a polluted-calibration ratchet.
- `.github/workflows/startup-failure-patrol.yml` gained the "Audit
  closed burst trackers" step after the patrol-summary step
  (`if: always() && steps.list.outcome == 'success'`): the live
  `--audit` mode of the tested
  `scripts/check_burst_tracker_closes.py` now runs on every successful
  patrol run, so a collateral close of a burst-tracking issue (keyword,
  Development-side connection, sweep close, or direct close) is
  observed automatically within one patrol run instead of only by a
  lane reading the tracker by hand. Historical violations are reported
  and exit 0; only a failed query reds the job.
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  bullet's "specified to run from the patrol workflow after a
  workflows-capable lane wires it" hand-off wording flips to the wired
  step, keeping the by-hand command as the between-runs path.
- `scripts/test_patrol_fix_verification_doc_drift.py`: three new pins
  keep the wiring (the step name, the script invocation, the
  list-success guard) and the runbook's wired wording from quietly
  regressing.
- The script half's own changelog (changed-burst-tracker-close-audit.md)
left the workflow wiring as "specified in the runbook for a
workflows-capable lane, the same hand-off shape the parity gate used".
The three premature closes of 2026-12-07 and the Dec-8 close that
killed the Dec-7 tracker (#893's `Closes #890` with the burst live,
forcing the patrol to file #906 as a third tracker) all landed between
patrol runs, invisible until a lane read the tracker by hand. The
wiring closes that hand-off: the audit observes every patrol run, and
the runbook records it as landed rather than owed. This change wires
the observer only; it does not respond to the burst itself (external,
sibling-correlated; response step 2 applies).
- `scripts/check_workflow_paths.py --pr-filter-parity` (the mode #866
  shipped fully tested but unwired) now runs as a step of the
  `workflow-paths` job in `actionlint.yml`, as a sibling of the
  path-filter, job-timeout, action-pin and push-concurrency gates. That
  job's own `paths:` filter covers `.github/workflows/**`, so the next
  one-sided edit of a `on.push.paths` list or a `dorny/paths-filter`
  block (the #722/#731/#830 drift shape) fails on the PR that
  introduces it, with a `workflow PR-filter parity gate: FAIL` banner -
  previously the only live catch for a workflow-file-only PR was the
  daily scheduled run or a local invocation.
- `docs/slo.md`'s Workflow-lint health bullet and the failure runbook's
  triage step 10 drop the "not yet invoked by any workflow" /
  "not yet wired" pending clauses and restate the coverage as live,
  the flip-path `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`
  was built to force; both docs keep linking #869, the folded spec
  tracker, as its `test_docs_name_the_tracker` requires in either
  wiring state.
- The gate's only wired invocation (`test_repo_workflows_pass_parity_today`
inside `validate-formulae.yml`'s unit-test arm) is gated by that
workflow's dorny paths-filter, which does not match a workflow-file-only
PR - the exact PR shape that produces the parity drift - so until this
step landed, drift on that shape was invisible at review time. The
wiring was spec'd verbatim in #869 and handed to the workflows-capable
lane (folded into #880's tracker comment) because the quality lane's
token cannot push `.github/workflows/**`.
- Refs #869 (wiring half; the script half landed in #866).
- `scorecard.yml` (the last `push`-triggered workflow without one) now
  declares the same `cancel-in-progress: true` concurrency group its
  siblings already carry, so a burst of pushes to `main` no longer runs
  duplicate OpenSSF Scorecard analyses on heads a later commit
  supersedes.
- `scripts/check_workflow_concurrency.py` and its tests (the script half
  that #870 carried) are on `main`, and the gate is wired into
  `actionlint.yml`'s `workflow-paths` job as a sibling of the
  path-filter, job-timeout and action-pin gates: the next
  push-triggered workflow added without a concurrency group fails the
  `path filters cover invoked files` check with a
  `workflow push-concurrency gate: FAIL` banner.
- The gate joined the 100% coverage ratchet (`.coveragerc` and
  `scripts/coverage_gate.py`'s `--include` default, kept in sync), and
  `docs/slo.md` records the gate, its job and its failure banner.
- Every sibling workflow gained its concurrency group through a one-off
issue (#403, #626), each scoped narrowly enough that `scorecard.yml`
stayed bare - three separate fixes, one surviving gap. The gate makes
the class stick the way the timeout and path gates already do here, so
the gap cannot quietly reopen with the next workflow.
- Refs #869 (workflow half; the script half landed in #870).
- `scripts/check_burst_tracker_closes.py` (1528 lines) is split by
concern per issue #1043: the close-classification rules (the pure,
fixture-testable functions and their contract constants) moved to
`scripts/lib_burst_close_rules.py`, the GitHub API walking, pagination
guards and both repository audits moved to
`scripts/lib_burst_api_walk.py`, and the entry script stays the thin
CLI the patrol workflow invokes (re-exporting both modules' names so
every existing reference keeps resolving). The 2857-line single-file
suite split with it (`scripts/test_burst_close_rules.py`,
`scripts/test_burst_api_walk.py`, `scripts/test_check_burst_tracker_closes.py`,
the last now also pinning the re-export surface with two new tests),
the two new lib modules joined the 100% coverage ratchet, and
CONTRIBUTING.md's suite count carries to 1024. December's cadence of
follow-up fixes to this file (4 of its 12 December commits) each had
to navigate all three concerns at once; the split gives a ruling
change, a walk change and a CLI change separate files to land in.
- Split `runbooks/scheduled-workflow-failure.md` (1515 lines, 18 touching PRs in one week) into a directory: an index page plus one page per section (`immediate_triage.md`, `incident_class_correlated.md`, `closing_the_loop.md`), every heading anchor reachable from the index, the old file left as a redirect stub. The doc-drift suites read the split pages through the new `scripts/lib_runbook_pages.py` so their needles keep matching wherever a section lives (#1047).
- The six doc-drift suites that carried local `_reflow_safe` copies (two of them also local `_invocation_lines`) now import the shared `reflow_safe` / `invocation_lines` helpers from `scripts/lib_wiring_doc_drift.py`, the library extracted for exactly these helpers: `test_patrol_fix_verification_doc_drift.py`, `test_patrol_first_run_recurrence_doc_drift.py`, `test_stuck_alarm_runbook_target_doc_drift.py`, `test_stuck_alarm_stub_resolution_doc_drift.py`, `test_check_workflow_step_outputs_doc_drift.py`, `test_check_workflow_paths_pr_parity_wiring_doc_drift.py`. Every pinned constant keeps its name and value (issue #1085); the standalone-runnable docstring claim the local copies carried is dropped with them, verified falsified by the importing siblings.
- Split `workflow_failure_notify.sh` into a per-mode dispatcher plus `scripts/notify-modes/` (issue #1077, the notify half of the console-marketplace #1379 ruling's split, executed on the tracker's own hard-edit trigger: PR #1087's `file-alarm` landing grew the dispatch to 14 arms and reshaped the unknown-mode error string, the "next hard edit to the dispatch contract" the ruling names): the dispatcher keeps the public contract (`workflow_failure_notify.sh <mode>`, same 14 arms, same error string, same exit polarity) and now holds one delegation line per arm; every mode body moved verbatim (de-indented one level) into its own `scripts/notify-modes/<mode>.sh` with the mode's contract docs, and the shared environment (set flags, repo root, `lib_emit_summary.sh` sourcing, the mode argument, `NOW`, the four action vocabularies, `require()`) lives in `scripts/notify-modes/notify_lib.sh`, the marketplace #1386 `patrol_lib.sh` shape ported. The monolith was 1,374 lines; the dispatcher is 98 and the largest mode file (`canary-summary`) is 434 including its moved docs. All three lockstep sites the #1044 gate pins held through the split (arm set, error string, per-arm suite invocation: `mode-arm lockstep: OK`, all 14 arms invoked, all 40 shell suites pass unchanged - the suites still address the dispatcher by path, so `SUITE_CORPORA` needed no edit). The two gates that parse arm bodies inside the script (`check_workflow_mode_env.py`'s require walk and `check_workflow_step_outputs.py`'s key-emission walk) now follow the dispatcher's `${MODES_DIR}` delegation lines into the per-mode files, failing loudly if a delegated mode file is missing, and their real-tree copy fixtures carry `scripts/notify-modes/` with them; `check_workflow_paths.py` skips referenced directories in its transitive-deps walk instead of crashing on one; the actionlint shellcheck step covers `scripts/notify-modes/*.sh` (sourced files carrying no shebang by design, with file-level `SC1091` disables on the dispatcher's `${MODES_DIR}` delegation lines and the lib's runtime-resolved `lib_emit_summary.sh` source, since shellcheck cannot follow a variable source path); the missing-mode-file arms carry their own branch-coverage tests (a dispatcher delegating to an absent mode file fails loudly, never a vacuous empty-key pass), CONTRIBUTING.md's Python suite count moves with them (1090 to 1092); the jscpd ratchet stays at 0 clones (the verbatim move introduced no duplication).
- The `Check for stuck queued runs` step of `alert-canary.yml` no longer
hand-copies the alarm-filing decision inline: its `if [ -n "$EXISTING" ]`
comment-or-create block is re-pointed at the tested `file-alarm` mode of
`scripts/workflow_failure_notify.sh` (the first of the 7 call sites issue
#1084 tracked). The step keeps its own action-leg key (`stuck_action`,
derived from the mode's `action=` output line), its
`LABEL_DESCRIPTION` override (the one label description that differed
from the shared default) and its exit polarity; the mode now owns the
dedup, the label ensure, the frozen label set and the write-ahead rule
the inline block hand-copied. The dedup-read, wiring and step-output
pinning suites were updated in the same change, and
`docs/slo.md`/`runbooks/scheduled-workflow-failure/README.md` restate
the action leg's landed shape.
- The four remaining inline alarm-filing call sites of
`alert-canary.yml` no longer hand-copy the alarm-filing decision:
the alert-liveness step (`Check alert workflow ran in last 24h`), the
alert-health step (`Check the alert workflow's runs are succeeding`),
the patrol-liveness step (`Check startup-failure patrol ran in last
24h`) and the weekly-stale loop's stale arm each re-point their
`if [ -n "$EXISTING" ]; then gh issue comment ... else gh label create
... gh issue create ... fi` block at the tested `file-alarm` mode of
`scripts/workflow_failure_notify.sh` (issue #1084's workflow half,
sites 2-5 of the 7 it tracks). Each step keeps what is step-specific -
its own action-leg key (`action`, `alert_failure_action`,
`patrol_liveness_action`, derived from the mode's `action=` output
line; the weekly arm keeps only its tallies), its status/count
writes, its exit polarity and its own body render - while the mode
owns the dedup (failed-query-is-fatal), the label ensure, the frozen
label set and the comment/create polarity. With all five
alert-canary sites re-pointed, no `check-existing-issue` invocation
remains in the workflow, so `test_alert_canary_dedup_read_doc_drift.py`
now pins the `file-alarm` read; the runwide-action, patrol-action and
alert-failure step suites gained derivation pins, and
`docs/slo.md`/`runbooks/scheduled-workflow-failure/README.md` restate
the landed shape. CONTRIBUTING.md's suite count moves 1102 -> 1105
(three new derivation/delegation tests).
- `startup-failure-patrol.yml`'s three burst-filing steps (`Comment on
  existing issue`, `Ensure label exists`, `Open new issue`) are merged
  into one `File or comment on the burst-tracking issue` step that
  delegates the dedup-then-file decision to the tested `file-alarm`
  mode of `scripts/workflow_failure_notify.sh` (issue #1092's slice B,
  the #1084 workflow-half family): the mode owns the
  failed-query-is-fatal dedup, the label ensure, the frozen label set
  and the comment/create polarity, while the step keeps its own
  `patrol-body` render and the tracker title the close audit keys on.
  The `check` step stays (the clean-window resolution step and the
  summary's `PATROL_ACTION` derivation read `steps.check.outputs.exists`).
- `scheduled-workflow-failure-issue.yml`'s three filing steps
  (`Comment on existing issue`, `Ensure label exists`, `Open new
  issue`) are merged into one `File or comment on the
  workflow-failure issue` step that delegates the dedup-then-file
  decision to the tested `file-alarm` mode of
  `scripts/workflow_failure_notify.sh` (issue #1092's slice C, the
  last of the 7 tracked call sites): the two branch bodies render
  from their tested `comment-body`/`issue-body` modes and pass as the
  mode's per-branch `COMMENT_BODY`/`ISSUE_BODY` overrides (the
  #1101 extension), `BODY` stays the required shared default, and the
  mode owns the failed-query-is-fatal dedup, the label ensure, the
  frozen label set and the comment/create polarity.
- `scripts/startup_failure_patrol.sh` (issue #1132, the mcp
  kubestellar/kubestellar-mcp#1716 / marketplace
  kubestellar/console-marketplace#1440 sibling fix): the
  `event-caller-failure-count` watch table widens from five to seven
  members, adding `greetings.yml|Greetings` and
  `ai-fix.yml|AI Fix with Copilot`. The pre-widening boundary excluded
  any workflow carrying a `pull_request_target` trigger as
  "burst-covered", but the burst projection's cover is event-scoped -
  `list-runs` selects `.event == "pull_request_target"` inside its
  `--jq` projection - so a dual-trigger caller's `issues`-event runs
  were dropped exactly like a pure event caller's runs. This
  repository's own record shows the blind spot: four Greetings
  `issues`-event `startup_failure` runs (2026-06-30T05:12:25Z through
  2026-07-01T21:59:07Z, run ids 28421904595, 28470488157, 28484478197,
  28550492997, each verified zero-job) sat in the same June-30..July-3
  window the July-3 four-run burst rode, and the five-member table
  counted them as zero. The class rule is now keyed on the event: a
  workflow is excluded only when `pull_request_target` is its sole
  event trigger, so the two dual-trigger callers are in class for
  their `issues` runs and a future dual-trigger infra-delegating
  caller lands enumerated instead of silently excluded. The widened
  table counts a dual-trigger workflow's `pull_request_target` runs
  in both this mode and the burst arm - the double-count both sibling
  merges accepted (the mode's count is the per-class incident signal,
  not a dedup global). `scripts/test_event_caller_watch_table_doc_drift.py`
  narrows its exclusion to the prt-only rule, pins the seven-entry
  count, and adds a both-directions pin holding the two dual-trigger
  members in the table against a re-application of the old
  file-scoped exclusion; `scripts/test_startup_failure_patrol.sh`'s
  e1 projection assert names the two added members and e11 pins
  seven; the runbook's 18th triage step and `docs/slo.md`'s
  alert-coverage-gap entry enumerate the seven-member class and
  record the boundary correction. The workflow-file half landed in
  the same change: all three text sites in `alert-canary.yml` (the
  event-caller step's comment block, the alarm body's member list
  with its `--jq` name array, and the summary step's env comment)
  now enumerate the seven-member class.
- `scripts/startup_failure_patrol.sh` split into a per-mode dispatcher plus
  `scripts/patrol-modes/` (the #1077 notify-modes shape ported): the
  dispatcher keeps the public 6-mode contract with one delegation line per
  arm, every mode body and contract doc moved verbatim into
  `scripts/patrol-modes/<mode>.sh`, and the shared environment
  (vocabularies, watch tables, helpers, env-contract docs) lives in
  `scripts/patrol-modes/patrol_lib.sh`. The mode-env and step-output gates
  now read each dispatcher's own `MODES_DIR` assignment instead of the
  hardcoded notify-modes suffix, so a third split needs no gate edit. The
  watch-table widening that landed on `main` after the branch diverged
  (#1134: greetings and ai-fix added, seven members) is carried into
  `patrol_lib.sh` with the e11 pin following the table, so the split loses
  none of it. The actionlint shellcheck step's second invocation gains the
  same `compgen`-guarded `scripts/patrol-modes/*.sh` glob it already
  carries for `notify-modes` (issue #1132's workflow half, landed with
  this split so the sourced mode files stay shellcheck'd after they leave
  the dispatcher).
- `scripts/test_test_lib.sh`'s SIGPIPE-race regression section no longer
selects its haystack at run time (`ls -S scripts/*.sh | head -1`, i.e.
"whatever the largest test file is today"): the section now generates a
fixed-size synthetic haystack (11,000 rows, ~451KB, needle on row 1),
so its cost is independent of the repository's fastest-growing test
file (the patrol suite, 2.8x in 14 days) and a `grep -q` regression
fails deterministically on every iteration instead of
probabilistically on the size it was last calibrated against. The
hammer loop is also bounded by a 30-second wall-clock budget in
addition to its per-helper iteration count, so a slow host degrades
the achieved iteration count (recorded in the section's failure
message) instead of the `unit tests + drift check` job's own 10-minute
cap. The section's exit contract and the helpers under test are
unchanged (issue #1171).
- `docs/slo.md` (1550 lines, at its file-size-ratchet ceiling with zero
headroom) split into a `docs/slo/` directory the `lib_runbook_pages.py`
way: an index page (`README.md`, carrying the title, the
user-facing-service section, the SLIs table and the Recommendations
section) plus one page per concern group of the SLOs section (core
targets, structured-summary records and gates, patrol and canary
records, alert layer and workflow-lint gates, alert-coverage gaps and
formula currency). `docs/slo.md` remains as a redirect stub. Every
heading anchor and every sentence moved verbatim. New
`scripts/lib_slo_pages.py` (the `lib_runbook_pages.py` shape, with the
shared Path-like mechanics extracted into
`scripts/lib_split_doc_pages.py` so both readers share one
implementation) gives every reader the concatenated one-document view:
the four lib choke points (`lib_wiring_doc_drift.py`,
`lib_gate_doc_drift.py`, `lib_canary_leg_wiring.py`,
`check_canary_summary_legs.py`) and the 22 self-reader suites
(`SLO_DOC` constants and the one direct `open()`) read through it. The
`.github/file-size-ratchet.txt` single `docs/slo.md 1550` row is
retired for the split pages' own rows seeded at their landed sizes with
headroom the ceiling denied the deferred entries (issue #1256, the
#1251 remainder's first child; the deferred bullet itself lands in
#1257).
- The Scheduled Workflow Failure runbook's Known Recurring Failure
  Signatures table now carries a row for the
  `contributing-count-drift:` twin-landing race (two suite-adding PRs
  merged close together, each green at its own head, only the combined
  `main` drifting the CONTRIBUTING.md suite count), which reddened
  `main` on 2026-12-13 and 2026-12-31; the count-drift gate's
  doc-drift suite pins the row's run ids, trackers and table-body
  membership so the responder's first lookup cannot silently lose it,
  and the table-span walk the row-membership checks share moved to
  `scripts/lib_runbook_pages.py`.

### Fixed
- `scripts/patrol-modes/cancelled-failure-count.sh`: the twin-push blind-spot
  detector's run-page query no longer asks the runs endpoint for a
  server-side `conclusion=cancelled` filter alongside its `created` window -
  the endpoint does not apply a `conclusion` filter there (verified live
  2026-12-31: the same 26h window answered `total_count` 268 for
  `conclusion=cancelled`, `conclusion=success` and `conclusion=failure`
  alike, and the returned page carried `success`/`skipped`/`cancelled`
  mixed), so the mode walked EVERY main run in the window as a cancelled
  candidate: it miscounted ordinary failing runs (whose run-level conclusion
  is `failure`, not `cancelled`) as the detected class, and it made one
  jobs query per candidate - 268 queries, 3m34s measured, inside a canary
  job whose five-minute `timeout-minutes` is shared by ten detector steps -
  which a busy week pushes into both the job timeout and the
  `CANCELLED_FAILURE_MAX_PAGES` cap the mode treats as fatal. The `cancelled`
  select now lives in the `--jq` projection
  (`select(.conclusion == "cancelled")`, the same client-side discipline the
  stranded-check mode's own conclusion field uses), the raw page count stays
  the pagination key (a full mixed page is the normal shape), and the
  measured window drops to the true cancelled set: one run in the 26h
  window. cf11 (a faithful mixed-conclusion page must count only its one
  cancelled run) and cf12 (the argv carries the client-side select and no
  server-side conclusion parameter) pin the shape in the cf1-cf12 section of
  `scripts/test_startup_failure_patrol.stuck.sh`; the mode header,
  `scripts/patrol-modes/patrol_lib.sh`'s cap comment (its "single digits per
  day" basis is the cancelled subset, not the raw mixed page the cap
  actually bounds), `docs/slo/slo-coverage-gaps.md` and the runbook's 25th
  triage step describe the client-side select in the same change.
- Repointed all 34 relative links the #1256 `docs/slo.md` -> `docs/slo/` split stranded one directory level short: the moved text kept the one-level-deep `../` prefix the old `docs/slo.md` used (plus three bare `postmortem-template.md`/`severity-levels.md`/`postmortems/<file>` links that had pointed at `docs/` siblings), so every workflow, runbook, script and postmortem link on four of the six pages - including the repo README's own SLO entry point and the runbook's step-3 incident pointer - 404'd on GitHub from the moment the split landed (issue #1269; the runbook split #1047 did not hit the class because its pages were always two levels deep). New `scripts/test_doc_relative_links.py` resolves every relative link in the repository's markdown against the linking file's own directory and fails on any non-existent target, with a fixture arm pinning the depth-short shape, so the next doc move that forgets its link depth reddens `unit tests + drift check` on the PR that lands it instead of shipping silently.
- `CONTRIBUTING.md`'s local-gates list caught up with PR #1140's wiring of
  the formula-currency detector: the comment above the by-hand command
  still said the workflow half - a step in `validate-formulae.yml`'s daily
  schedule - "needs a workflows-capable lane", which stopped being true the
  moment #1140 landed the `Check formula currency against upstream releases`
  step and flipped `docs/slo.md` to the wired voice in the same diff. The
  comment now states the wired reality (the command reproduces the
  `unit tests + drift check` job's step, the same framing every other
  local-gates entry carries); the command itself and its exit contract are
  unchanged, and no drift suite pins CONTRIBUTING's wiring prose (the
  count-drift gate covers suite counts only,
  `scripts/test_formula_currency_doc_drift.py` pins `docs/slo.md` only),
  which is how the stale claim survived #1140's own both-direction checks
  (issue #1141).
- `scripts/test_patrol_canary_wiring_doc_drift.py` and
  `scripts/test_weekly_stale_wiring_doc_drift.py` anchored all four
  pending-wording pins (two per suite) to their own entry's subject on
  BOTH sides of the wiring flip, instead of the generic "not yet
  invoked/wired by any workflow" wording that each suite's regex
  scanned the whole document for.
- The #884 class, one step earlier: the parity suite false-positived on
the daily scheduled `Validate Formulae` run the day its wiring landed
(fixed for parity only by #891), because its wired-branch
`assertNotRegex` matched the CANARY_SUMMARY entry's correct pending
clause five headings away. The patrol-canary and weekly-stale suites
carried the identical un-anchored shape: the day `alert-canary.yml`
gains the patrol-liveness or weekly-liveness step, their wired-branch
assertions would scan the whole of `docs/slo.md` and the runbook and
fail on whichever sibling entry's clause is still genuinely pending.
Today each phrase is unique in its document, so nothing is red now;
the failure fires on the first future entry that reuses the generic
wording, exactly as it did for parity (#892).
- `scripts/check_burst_tracker_closes.py`: the live `--audit` mode now
  reads the closed-issue listing to its end. `audit_repository()`
  previously issued one `repos/{repo}/issues?state=closed&per_page=100`
  call with no page loop, so the audit saw only the newest 100 of the
  listing's ~907 closed items (closed issues AND closed PRs, newest
  first) - every merged PR pushes roughly 8-10 closed items past page
  1, and once a closed tracker leaves the first page its premature
  close produced no verdict while `--audit` still exited clean. The
  read is now a paged walk (`&page=N` until a short page returns),
  with a 50-page cap that raises instead of auditing a truncated
  listing - the same truncation-polarity rule the patrol's list-runs
  mode carries. Each tracker's comment read stays single-page, now
  with a measured-bound note beside it (11/2/5 comments across the
  three then-closed trackers on 2026-12-08).
- `scripts/test_check_burst_tracker_closes.py`: new
  `AuditPaginationTests` class - 4 tests pinning the walk: a tracker
  on page 2 must produce a verdict (red-first against the unpaged
  original: the pristine code returns none), a 202-item listing stops
  after its 1-item page 3, an empty first page is a complete read,
  and a listing still full at the page cap raises "truncated read".
  The existing `AuditRepositoryTests` fixtures moved to the paged path
  shape the walk now requests.
- `runbooks/scheduled-workflow-failure.md`: the audit-script bullet in
  Closing the Loop now records the paged walk, the loud page cap, and
  the single-page comment bound, so the next reader knows the bounds
  were measured, not overlooked.
- This is the tap-side live instance of the accepted console#25472 gate
proposal ("production scripts read GitHub REST list endpoints
page-1-only"), which its instance-3 note named as this follow-up. The
gate itself (`scripts/check-api-list-pagination.py`, console PR
#25538) enforces the class for console's surfaces only. The failure
mode here is silent by construction: a closed tracker beyond page 1 is
simply omitted from the verdict list, `--audit` exits 0, and the
runbook's per-day continuity record (#867 -> #890 -> #906) loses its
close-event receipts as merges accumulate - the defining property of
the accepted class.
- The page-cap test's fixture map was shrunk from 50 pages to 3 (the
  cap is patched down for the test's duration) so the suite's fixture
  payload stays small.
- The page walk was restructured from a `for page in range(...)` loop
  to an explicit `while True` with `break`/`raise` exits. The for-form
  carried a structurally unreachable range-exhaustion edge (at the
  final page the walk always breaks or raises, so the for-statement
  never falls through to its natural end), which left the 100% branch
  ratchet red at 99% with the single dead arc `157->173`. The
  while-form has no dead edge: every arc is either the loop-back or an
  explicit exit, so the ratchet stays honest without any pragma.
- `AuditPaginationTests` now subclasses `AuditRepositoryTests` instead
  of copying its `_patch_gh` fixture-map block, which the jscpd
  duplication ratchet flagged as a new 13-line clone (the suite's
  baseline is 0).
- `scripts/check_burst_tracker_closes.py`: both run reads in the
  `--audit-all-titles` walk (the verifying-runs read and the
  at-or-after count read) now pass `status=completed` beside their
  existing filters, so a run that has not concluded yet - the
  patrol's own in-flight execution carrying the audit, or a queued
  run - is excluded rather than counted as failed verification
  (issue #1015). The exclusion is one-sided: a window holding only
  unfinished work still reads as no verifying run, so the close
  stays a violation until a run actually concludes.
- `runbooks/scheduled-workflow-failure.md`: the all-titles audit
  paragraph gains the completion-filter sentence with the live
  instance (the 2026-12-13 patrol run judged #985 from inside its
  own execution, printed the VIOLATION two seconds before that run
  concluded `success`) and the one-sided polarity rule.
- `scripts/test_check_burst_tracker_closes.py`: two new regression
  tests (122 -> 124 in this suite) holding the fixture URL shapes
  (both reads carry the completion filter, so dropping it from
  either read fails red) and the one-live-instance polarity (a
  window holding only an in-flight run stays a violation and the
  reason line counts no runs it cannot see concluded).
- `scripts/test_patrol_fix_verification_doc_drift.py`: three new
  pins (36 -> 39 in this suite) holding the runbook's completion
  -filter sentence, its one-sided polarity rule, and the #985
  worked instance to the doc, so the sentence cannot be dropped or
  weakened.
- `CONTRIBUTING.md`: local-gates Python count carried 876 -> 879
  for the five new tests.
- Issue
  [#1015](https://github.com/kubestellar/homebrew-tap/issues/1015):
  on the mode's first wired execution (2026-12-13 08:24:21Z, run
  49086796294) the audit judged tracker #985 - whose named workflow
  is the patrol itself - with "1 run(s) ... none concluded success",
  where the 1 run was the enclosing patrol run, still in flight,
  which concluded `success` two seconds later. The verdict flipped
  to OK on the next day's read of the same window with no
  close-event change: a date-dependent verdict on the exact
  compliance path the runbook teaches (the next-cron slot that
  retroactively discharges a keyword close). The fix makes the two
  reads see only finished work, which cannot create a false pass
  and only removes the false failure.
- `alert-canary.yml`'s dedup reads of `check-existing-issue` flipped
  from a `| sed` pipeline to the capture-then-strip shape the patrol
  and the alert workflow already use (issue #974, the workflow half
  the closed record half #975 left specced): all three read sites (the
  alert-liveness step, the patrol-liveness step and the weekly-stale
  step's dedup leg) now capture the mode's output into a variable
  first, so the mode's exit 1 on a dead `gh issue list` query reaches
  the step and reds the canary. Before, under the steps' default
  `bash -e` (no pipefail), `sed`'s exit 0 swallowed the mode's fatal
  exit and a dead dedup query read as *no open issue*, filing a
  duplicate `Workflow failure:` tracker for an alarm an open issue
  already tracked - exactly during the API-incident windows the
  alerting family exists for.
- `runbooks/scheduled-workflow-failure.md`'s dead-dedup-query
  paragraph drops the canary carve-out (the canary is back in the
  failed-query-is-fatal contract the alert workflow and the patrol
  carry) and `docs/slo.md`'s Alert-canary health entry drops its
  pending clause, the same-PR doc flip
  `scripts/test_alert_canary_dedup_read_doc_drift.py` enforces in
  both directions.
- `.github/workflows/alert-canary.yml`: the canary's three detector
  steps (`Check alert workflow ran in last 24h`,
  `Check startup-failure patrol ran in last 24h`,
  `Check weekly workflows are not stale`) now carry `if: always()`,
  the guard the summary step already had. Every alarm branch in these
  steps exits 1 by design after filing or commenting on its tracker,
  and under GitHub Actions' default step behavior a failed step skips
  every later unguarded step - so the day a detector fired, the
  canary would have blinded itself to every later window in the same
  run (the mcp sibling fired exactly this suppression live:
  kubestellar-mcp#1590). With the guard, each step's own exit
  contract is unchanged (a detected window still reds the job and
  still files its tracker); only whether later steps run changes.
- `docs/slo.md`: the canary-record paragraph now records that the
  three detector steps carry the guard and the windows are measured
  independently.
- Issue
  [#987](https://github.com/kubestellar/homebrew-tap/issues/987): the
  suppression chain was armed but unfired in this repository (both
  canary failures so far failed on the last step); the sibling
  repository's identical wiring skipped a seven-workflow measurement
  on the one day a detector fired. The guard keeps the property "a
  detected window never suppresses another detector's measurement"
  true as steps are added, the same property console's patrol and
  docs' canary carry on their equivalent steps.
- `scripts/workflow_failure_notify.sh`'s `canary-run-count` and
  `patrol-canary-run-count` modes read the exact in-window run count
  from the Actions API's server-computed `total_count` field
  (`gh api repos/<repo>/actions/workflows/<file>/runs?created=<ISO>..*&per_page=1`)
  instead of counting the runs `gh run list --limit 100` happens to
  fetch. The failed-query-is-fatal contract, the single
  `run_count=<N>` stdout line, and the stderr passthrough for gh
  warnings are unchanged.
- `scripts/test_workflow_failure_notify_run_count.sh` and
  `scripts/test_workflow_failure_notify_patrol_canary.sh`: the argv
  pins move to the `gh api` shape (workflow-scoped endpoint,
  `created=<ISO>..*` range, `per_page=1`, `.total_count` projection),
  and each gains the red-first Case 1c: a window holding 150 runs must
  print `run_count=150`, which the page-counting mode cannot produce.
  `scripts/test_workflow_failure_notify_canary_summary.sh`'s no-leak
  stub follows the new invocation shape.
- `docs/slo.md` (CANARY_SUMMARY entry) and
  `runbooks/scheduled-workflow-failure.md` (canary section): the count
  is stated as the API's exact window total, with both prior page-
  ceiling states recorded (the pre-#899 any-age page and #899's
  window-bounded page that still reported `min(runs_in_window, 100)`).
- Bounding the fetched page to the window server-side (#899) made the
page a window page, but counting a page can only ever produce a page
count: `--limit 100` plus a jq `length` reports
`min(runs_in_window, 100)`. Verified live on 2026-12-08, the mode
printed exactly `run_count=100` while the same window's Actions-API
`total_count` was 116+ (every completed run of a watched workflow
spawns one alert-workflow run, and the burst class makes watched-workflow
completions frequent). The runbook and the pending CANARY_SUMMARY
record's spec both teach that number as the canary's measured window,
so the count is read from the API's own total, which is exact with no
pagination loop and no client-side window filter to keep in agreement
with the server boundary. The alarm decision (`-gt 0`) was never wrong
under either prior state; only the reported number was.
- `scripts/workflow_failure_notify.sh`'s `canary-run-count` and
  `patrol-canary-run-count` modes pass their lookback window
  server-side (`gh run list --created >=<ISO>`, the Actions runs API's
  `created=` parameter) in addition to the existing client-side jq
  window filter, so the counted 100-run page is bounded to the window
  by the API. Both filters state the same boundary timestamp.
- `scripts/test_workflow_failure_notify_run_count.sh` and
  `scripts/test_workflow_failure_notify_patrol_canary.sh` pin the new
  argv shape: the `--created` flag, its UTC-ISO value shape, and the
  equality of the `--created` boundary with the jq filter's boundary.
- `docs/slo.md` (CANARY_SUMMARY entry) and
  `runbooks/scheduled-workflow-failure.md` (canary section) state the
  count as a window count and teach the page-ceiling reading for older
  run logs.
- The count's page (`--limit 100`) was spent on the newest runs of any
age, with the window applied client-side afterwards — the exact
#846 page-ceiling defect class the patrol's `list-runs` fixed first.
On 2026-12-07 the watched alert workflow produced 182 runs in 24h
(every completed run of a watched workflow spawns one alert-workflow
run), and the canary's `Alert workflow runs since …` echo read `100`:
a page ceiling, indistinguishable from a day with exactly 100 runs.
The `-gt 0` alarm decision was never wrong (a ceiling still exceeds
zero), but the same count is what the future `CANARY_SUMMARY` record
will report and what the runbook teaches as the canary's measured
window, so the class is closed at the query before the record
inherits it.
- `.github/workflows/alert-canary.yml`: the canary's `Check for stuck
  queued runs` step now catches the `stuck-queued-count` mode's fatal
  exit and writes `status=query_error` / `count=unknown` to
  `$GITHUB_OUTPUT` before its own exit 1, instead of capturing the
  mode's output in a plain `COUNT=$(...)` whose propagated exit kills
  the step under the step's default `bash -e` before any output write.
  Before, a dead stuck query left both record legs at their `unknown`
  defaults while `docs/slo.md`'s Alert-canary entry and the failure
  runbook's canary section teach `stuck_status: query_error` as the
  dead-query signal a triager reads in the record - a documented
  value the wiring could never produce. The job still reds on the
  stuck step itself (the failed-query-is-fatal contract is
  unchanged); only the record becomes truthful.
- `scripts/test_canary_summary_legs_wiring_doc_drift.py`: a new pin
  (red-first verified against the plain-capture shape) holds the
  dead-query arm to its ordering - the `query_error` writes must
  precede the arm's exit 1 - so a future re-edit that re-orders or
  drops the arm fails the suite rather than silently restoring the
  unreachable documented state.
- The reviewer's line finding on PR
  [#979](https://github.com/kubestellar/homebrew-tap/pull/979): the
  mode's vocabulary, the summary step's exit-1 arm on
  `STUCK_STATUS: query_error`, the runbook's triage paragraph and
  `docs/slo.md`'s how-to-read paragraph all treat `query_error` as
  observable in the record; the unguarded capture made it dead. The
  wiring fix keeps the docs' claim true instead of rewording two doc
  sites to document the gap, the same one-pass shape the weekly
  step's dead-query arm (its `error >= 1` tally, written before its
  exit) already carries in the same job.
- `alert-canary.yml`'s `Check weekly workflows are not stale` step
  exports `WEEKLY_FILE` before the `weekly-stale` verdict query, not
  only inside the stale-verdict alarm branch (issue #983, run
  48943069796): the step's shell `for` loop set the variable but
  never exported it before invoking
  `scripts/workflow_failure_notify.sh weekly-stale`, whose
  `require WEEKLY_FILE` reads the environment - so on the first
  scheduled run after #972/#977's wiring every one of the four
  iterations refused with `missing required env var WEEKLY_FILE`, the
  `|| { failed=1; continue; }` arm reddened the job without a single
  verdict resolved, and the alert workflow filed
  `Workflow failure: Alert Workflow Canary` (#983) for a canary whose
  alert workflow, patrol and summary record were all green.
- `alert-canary.yml`'s `Emit canary CI-observability summary` step
  binds `GH_TOKEN` in its env block (issue #982): the job's checkout
  sets `persist-credentials: false`, so the step's
  `canary-run-count` re-query was the one credential-less `gh api`
  call in the job - on the same first scheduled run it refused with
  `gh: To use GitHub CLI in a GitHub Actions workflow, set the
  GH_TOKEN environment variable`, and the `|| echo run_count=unknown`
  fallback recorded `run_count=unknown` on a healthy window, where
  every sibling query in the job is authenticated. The binding is the
  one line the three surrounding `gh`-querying steps already carry.
- New suite `scripts/test_alert_canary_summary_weekly_step_wiring.py`
  pins both landed shapes to the workflow tree (6 facts): the summary
  step's `GH_TOKEN` binding and its tested-mode re-query, and the
  weekly step's export-before-query ordering plus its two tested-mode
  delegations, so a future edit that re-breaks either step fails CI
  instead of reddening the daily canary to find out.
- The suite's step slicer moved to the shared
  `scripts/lib_alert_canary_step.py` (the `lib_wiring_doc_drift`
  convention) after CI's jscpd ratchet (baseline 0) caught its inline
  copy of the patrol suite's helper as a fresh clone; the new module
  is enrolled in the 100% coverage ratchet in both places the parity
  suite pins (`.coveragerc` and `coverage_gate.py`), and the
  `test_alert_canary_patrol_step_wiring.py` suite now imports the same
  helper instead of carrying its own copy.
- `CONTRIBUTING.md`: the "unit tests + drift check" comment in the
  Scripts and workflow gates section said the Python suite runs 577
  tests; it runs 676 on main (five test files landed since the count
  was written on 2026-12-08). The count is updated and now states
  its as-of date plus the way to get the live number (the
  `UNITTEST_SUMMARY:` line `scripts/unittest_summary.sh` prints), so
  the next drift is visible to whoever edits it.
- The count was written as part of the local-gates documentation
(#910) and was accurate then, but nothing binds it to the suite, so
every landed test file silently widens the gap - 99 tests of drift
in two days. The neighboring shell-test count ("36 tests") is still
correct, which makes the stale Python count more misleading: a
reader trusting the pair assumes both are current. A contributor
sizing the suite before a change (the exact reader this section
serves) is misinformed about scope.
- `scripts/workflow_failure_notify.sh`'s `check-existing-issue` mode
  makes a failed `gh issue list` query fatal: exit 1 with a diagnostic
  on stderr (`gh issue list failed for repo=… workflow=…`), never an
  `exists=false` line. gh's stderr is captured to a scratch file and
  passed through on success (a successful query that warns on stderr
  can no longer pollute the `issue_number` line), and `GH` is honoured
  so tests can stub the binary — the same `GH` override the
  canary-run-count/patrol-canary-run-count/weekly-stale modes already
  accept.
- `scripts/test_workflow_failure_notify_check_existing.sh`: two new
  cases. Case 6 (dead query) pins exit 1, the diagnostic, and the
  absence of any `exists=`/`issue_number` line on stdout; case 7
  (warned-but-successful query) pins the stream separation — stdout
  stays exactly the two-line `$GITHUB_OUTPUT` contract while the
  warning stays visible on stderr. Red-first verified: case 6's three
  assertions fail against the pristine mode (it printed `exists=false`
  and exited 0).
- `runbooks/scheduled-workflow-failure.md`: a triage paragraph for the
  new failure mode — a red alert/patrol/canary run whose
  `Check for existing open issue` step log says `gh issue list failed`
  is the dead dedup query, nothing was filed by that run, and the
  response is to re-run once the `gh` failure clears and check the
  open tracker before re-filing.
- The dedup mode is shared by three workflows
(`scheduled-workflow-failure-issue.yml`, `startup-failure-patrol.yml`,
`alert-canary.yml`), and it was the one query mode in the script
without a failed-query-is-fatal policy: `canary-run-count`,
`patrol-canary-run-count`, `weekly-stale` and the patrol's `list-runs`
all exit 1 on a dead query, but `check-existing-issue` handed gh's
failure to the empty-`$existing` branch — `exists=false`, exit 0. Every
calling workflow reads that as "no open issue", so a transient `gh`
failure (rate limit, API outage, expired token) makes the alert
workflow and the patrol each file a duplicate tracker for a burst an
open tracker is already tracking, and the canary open a second
workflow-failure issue for an alarm it already filed. Duplicate
trackers have a real cost here: the patrol comments on the issue its
dedup finds, so a duplicate filing splits one burst's timeline across
two issues, and the 2026-12-07 close audit (#897) already had to chase
which tracker carried which evidence. A dead query that reads as "no
open issue" also inverts the runbook's dedup guarantee at exactly the
moment (an API outage) when several watched workflows are likely to
fail together.
- `scripts/check_burst_tracker_closes.py` (`--audit-all-titles`): a
  deliberate close's verification window now opens at the tracker's
  own **filing instant** instead of the close instant. The close
  instant as that bound inverted the contract: a close that follows
  its verifying run - the only compliant ordering - could never see
  that run, because the run happened before the close. Live today,
  tracker #995 (`Workflow failure: Validate Formulae`, filed
  04:14Z, repaired by the #994 merge 05:13Z, verified green on
  `main` at 05:15Z, closed 05:45Z with the run cited in its closing
  comment) read as a ZERO-runs VIOLATION on the mode's first live
  day. With the filing bound the same live read reports it OK and
  the genuine #985 keyword close stays a violation (the record moves
  from 2 violations to 1, the measured delta on the 20-tracker
  walk). Keyword-shaped closes with a readable commit keep the exact
  close-instant window (the same second the keyword applies the
  merge - the #983/#985 catch is unchanged), and
  `classify_tracker_close` gained a `window_started_at_filing` flag
  so each verdict's reason line names the window that judged it
  (`at or after the tracker's filing` vs `at or after the fix
  merge <sha>`); without the flag the wording is byte-identical to
  before.
- `runbooks/scheduled-workflow-failure.md` (Closing the Loop): the
  all-titles audit's fallback sentence now states the filing-instant
  bound, why the close-instant bound inverted the contract, and the
  bound's limit (the filing instant is a proxy for the fix instant,
  so the read stays open-ended from filing - conservative in the
  compliant direction).
- `scripts/test_check_burst_tracker_closes.py`: six new checks
  (116 -> 122) - a `DeliberateCloseWindowTests` class on the pure
  classifier (the #995 verified-then-closed shape is compliant with
  the filing window named; a zero-runs deliberate close names the
  filing window, not the fix-merge line; the
  runs-exist-none-succeeded arm names the filing bound; and a
  backwards-compat pin that the default window keeps the keyword
  reason lines) plus two walk-level fixtures
  (`test_deliberate_close_reads_runs_from_the_filing_instant` pins
  the exact `created=<filing>..*` URLs the walk requests - the fake
  refuses any other path, so the test fails red on the old bound -
  and `test_keyword_close_keeps_reading_runs_from_the_close_instant`
  pins the keyword path's close-instant URL). Red-first verified:
  with the script change stashed, the four filing-window tests fail
  (the two backwards-compat pins pass on both, by design).
- `scripts/test_patrol_fix_verification_doc_drift.py`: one new pin
  (35 -> 36) holding the runbook's filing-instant sentence
  (`FILING_INSTANT_BOUND_RE`), red-first verified against the
  pristine runbook.
- Issue
  [#998](https://github.com/kubestellar/homebrew-tap/issues/998):
  the all-titles audit (issue #993's enforcement half, landed with
  #994) judged every close without a readable commit from the close
  instant, so the compliant ordering - repair, verify on `main`,
  then close - was structurally invisible to it: the verifying run
  always sits before the close. The mode's first live day produced
  the false line against #995 beside the genuine #985 violation with
  the identical shape and prefix, teaching readers to ignore the
  signal, and every future deliberate verified close would have
  added another standing false line to the record's violation
  count. The filing-instant bound is the earliest bound the API
  carries for the fix (a run before the filing cannot be the
  verifying run of the fix that answered the filing), so the window
  [filing, ...) is where a correct verification must have happened;
  measured on the live repository before landing, the single bound
  change moves exactly one verdict (the false #995 flips to OK) and
  leaves the genuine #985 and every other tracker's verdict
  unchanged.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  drift gate's `::warning::` annotation now self-describes the mode
  it fires in. The enforcement flip (#932, merged as #946) left the
  annotation text reading "warning-only per
  kubestellar/console-marketplace#1200" even under `WARNING_ONLY =
  False`, so a triager reading a failed run's log was told the gate
  was warning-only at the exact moment it failed them (the
  reviewer's nit on the flip PR). The mode word is now derived from
  the switch with a pinned canonical ternary ("enforcing" under
  `False`, "warning-only" under `True`), so a future flip in either
  direction carries the annotation's wording with it.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: a new
  suite case (`test_annotation_mode_word_matches_the_switch`) pins
  the derivation: it slices the `_warn_or_fail` function's own
  source out of the file (so the test's needles cannot match
  themselves) and fails if the mode word is hard-coded or the
  canonical ternary is gone.
- Fixes the annotation-only nit from the #946 review; the enforcement
flip itself landed unchanged in #946.
- `docs/slo.md`, `runbooks/scheduled-workflow-failure.md` and the
  drift suite's own docstring: the failure-signal drift gate's record
  no longer promises its verdict fires "in its own PR" unconditionally.
  Both record surfaces gain a PR-surface caveat naming the #939
  finding: the suite runs only in `validate-formulae.yml`'s
  `unit tests + drift check` job, which the dorny `detect-changes`
  filter gates on PRs, and that filter carries no
  `.github/workflows/**` entry - so a workflow-file-only PR (the
  instance-five shape the gate exists to catch) skips the job and
  merges without seeing the verdict; such a change reaches the gate
  only on the daily scheduled run or the post-merge push.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: a new
  both-directions pin (`test_pr_surface_caveat_matches_dorny_state`)
  derives the dorny filter's workflow coverage from
  `validate-formulae.yml` itself (the wiring-state family's
  convention: detection on what the filter lists, not on step names)
  and holds both docs to the matching wording - the caveat present
  while the filter omits `.github/workflows/**`, removed once a
  widening edit (or the #939 wiring) covers workflow-only diffs.
- The gate's PR-time promise was unverifiable where it mattered: an
operator reading `docs/slo.md` or the runbook's "Keeping the coverage
lists honest" note would conclude an unwatched scheduled workflow
warns on its own PR, when a workflow-only diff skips the only job that
runs the suite (verified live on 2026-12-10: the dorny `any` list
matches zero entries for such a diff, and README/docs-only PRs skip
the `unit tests + drift check` job while scripts-touching PRs run
it). A present-tense coverage claim a workflow cannot honour is the
same drift the wiring-state doc-drift suites exist to catch for
canary steps. The #939 wiring half (running the two stdlib-only
scheduled-workflow suites in `actionlint.yml`'s `workflow-paths` job,
which does run on workflow-file PRs) is specced in the issue and
needs a workflows-capable lane; this record half makes the docs tell
the truth about the gap until then, and the new pin makes the
wiring PR remove the caveat in the same change instead of leaving a
stale one behind.
- On this tree nothing user-visible changes: the gate still runs in
`validate-formulae.yml`, now enforcing (the rebase rides #946's
flip and #947's annotation-mode pin; the caveat wording says
"verdict", which is true in either mode). The full suite is green
(677 tests). If the #939 wiring lands without its doc edit, the
new pin fails both docs (the caveat must come out); if the docs are
reworded away from the caveat while the filter still omits
`.github/workflows/**`, the pin fails them the other way. Red-first
verified in both directions: on pristine `main` the new test fails
(neither doc carries the caveat), and against a simulated widened
dorny filter it demands the caveat's removal.
- `scripts/shell_coverage_gate.sh` adds `\.py` to the
  `--exclude-pattern` it passes to kcov in both argv shapes it
  produces (the direct per-test invocation and the exported
  `SHELL_COVERAGE_BASH` child wrapper). `scripts/test_shell_coverage_gate.sh`
  gains case 24, which asserts both argv records carry the `.py`
  exclusion (red-first verified against pristine main: both assertions
  fail there).
- kcov v43 instruments Python experimentally, so with
`--include-path=scripts` it registers every `scripts/*.py` file it
recognizes at 0% in every per-test and child report even though the
shell suite never executes them. `kcov --merge` then folds those dead
lines into the top-level `percent_covered` the gate parses: on run
49088731100's merged report the two registered modules
(`check_workflow_concurrency.py`: 117 lines,
`formula_test_fixtures.py`: 58 lines) dragged the aggregate to
1013/1212 = 83.58% while the shell-only aggregate was
1013/1037 = 97.69%. Both modules already sit on the Python 100%
ratchet (`.coveragerc` via `scripts/coverage_gate.py`), so the shell
gate's denominator carried 175 lines the shell suite can never
execute - and the 80 `SHELL_COVERAGE_MIN` ratchet (issue #990) was
calibrated against that polluted denominator. With the exclusion in
place the number the gate guards means "shell coverage" again, and
the ratchet is re-derived from the clean denominator in the same PR
(see `changed-shell-coverage-ratchet-95-1004.md`: 95 against the
observed 97.69% shell-only floor).
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the two
  PR-filter-parity entries and the push-concurrency entry that cite
  #869 as the wiring's folded spec tracker now state that #869 closed
  as complete, and name #870 (script half) and #883 (the wiring
  itself) as where each half landed. The read of the old wording -
  "wired per the spec folded into #869" - is that #869 is an open
  tracker holding a pending spec, which has been false since
  2026-12-07T02:27:15Z, when the merge of #870 closed it while the
  parity wiring spec folded into it was still two PRs from landing.
- `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`:
  the `test_docs_name_the_tracker` pin's comment and failure message
  now describe #869 as the closed record of the wiring rather than
  "the spec for the pending step", matching the docs it asserts
  against.
- Issue #869 closed on 2026-12-07 at the merge of PR #870 (its
scorecard-concurrency subject) while still carrying three folded
`docs/slo.md`-component findings, one of which (the PR-filter-parity
wiring) landed only at 06:22:14Z the same day in PR #883. The wiring
doc-drift suite keeps both documents honest about the wiring state in
both directions, but its tracker pin only required the string
`issues/869` to appear, not that the issue be open, so the docs could
cite a closed issue as the holder of a pending spec without any gate
noticing. The suite stays green and the docs stayed misleading in the
same breath: the exact drift-shape this repository's drift suites
exist to catch, in the document incident responders read mid-burst.
The rewording makes the citation self-describing (closed record,
landed-in pointers), so a reader no longer needs the issue list to
know whether to expect pending work behind the link.
- `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`
  anchored the wired-branch pins to the parity entry's own subject
  (`actionlint.yml`'s `workflow-paths` job) on both sides of the
  wiring flip, instead of the generic "The mode is not yet invoked by
  any workflow" wording. The unwired branch already had this anchor;
  the wired branch did not.
- The day the parity wiring landed (#883), the daily scheduled
`Validate Formulae` run failed: the wired-branch `assertNotRegex`
matched the CANARY_SUMMARY entry's pending clause in `docs/slo.md`
(line 368), wording that is correct while the `canary-summary` step
of `alert-canary.yml` is still genuinely unwired (#837). The parity
bullet itself had flipped correctly; the suite false-positived on a
sibling entry five headings away. The runbook pin had the same latent
shape against the patrol-canary section's "not yet wired" phrase, so
both pins are now subject-anchored in both directions (#884).
- `.github/workflows/startup-failure-patrol.yml`: the `Audit closed
  burst trackers` step's command moves `--summary` ahead of `--audit`
  (`check_burst_tracker_closes.py --summary --audit "$REPOSITORY"`);
  the parser takes `--audit REPOSITORY` (a flag that consumes a
  value), so the landed `--audit --summary "$REPOSITORY"` order made
  argparse read `--summary` as `--audit`'s argument and reject the
  trailing repository with exit 2 - the first scheduled patrol run
  after wiring PR #972 merged (run 48951952430, 2026-12-12 08:23 UTC)
  failed on exactly that, before any audit verdict was computed.
- `scripts/test_audit_summary_wiring_doc_drift.py` gains the
  argv-order act: a seventh case fails any wiring line whose argv
  argparse would reject (`--summary` between `--audit` and its
  repository value), the fact the wiring-act regex alone cannot see
  because it only checks that the flag appears on the command line.
  Red-first verified: the pre-#985 workflow line passes every other
  case and fails exactly this one.
- `scripts/test_patrol_fix_verification_doc_drift.py`'s close-audit
  pin and the two docs that cite the step's command verbatim
  (`docs/slo.md`, `runbooks/scheduled-workflow-failure.md`) follow
  the fixed order; the runbook's close-audit paragraph now records
  why the order is not cosmetic and that the drift suite holds it.
- The wiring PR's CI never executes the scheduled path it lands, so
only the scheduled run itself proved the argv shape - the third
first-fire failure of #972's class (#982 the canary's missing
`GH_TOKEN`, #983 the un-exported `WEEKLY_FILE`, #985 this order),
each passing every existing suite while reddening (or silently
mis-recording) the first live run. The operations lane reproduced the
failure locally on main (`--audit --summary <repo>` exits 2 with
`argument --audit: expected one argument`; `--summary --audit <repo>`
runs the audit to completion and emits
`AUDIT_SUMMARY: {"status":"pass",...}`), and the fix is the one-word
move that reproduction names. The new drift case holds the class on
this step: a future wiring edit that breaks the argv again fails CI
in the PR, not at the next scheduled fire.
- `scripts/startup_failure_patrol.sh` `list-runs` can no longer
  report a page cap as a window: the 10-page pagination walk now
  reads the Actions API's server-computed `total_count` for the same
  lookback window (the same field `workflow_failure_notify.sh
  canary-run-count` reads) and exits 1 — with a diagnostic naming the
  API's window total, the fetched total and the remedy — when the
  window holds more raw `startup_failure` runs than the cap fetched.
  A capped walk whose API response carried no `total_count` fails the
  same way (unverified, never assumed complete). Before this, a
  window of 1000+ raw runs stopped at the cap with exit 0 and no
  marker anywhere, so the workflow's `run_count`, the burst body's
  counts and the `PATROL_SUMMARY` record all carried the cap as if it
  were the window, dropping the oldest runs that establish burst
  duration.
- The `--jq` projection emits a `# window_total <n>` marker line
  (stripped from stdout like the existing `# page_runs` marker), so
  the cross-check needs no extra API call.
- `scripts/test_startup_failure_patrol.sh` gains five new case
  groups (capped-and-truncated fails with both totals, capped-and-
  complete stays exit 0, capped-without-total_count fails as
  unverified, the markers never reach stdout, and the capped pages'
  argv keeps the `created=`/`status=`/`per_page=` query shape the
  total describes). Red-first verified: 9 assertions fail against
  the pristine script.
- `runbooks/scheduled-workflow-failure.md` documents the new red-run
  mode (`page cap truncated the window`) beside the canary's
  dead-query paragraph, and `docs/slo.md`'s Burst-patrol health entry
  records that a capped window now surfaces as `query_error`/run_count
  `unknown` in the `PATROL_SUMMARY` record rather than as a burst
  with a silently short count.
- The patrol is the only detector for the `pull_request_target`
`startup_failure` burst class, and its window count is the number the
burst-tracking issue, the runbook's incident records and the SLO
records all teach. #846 fixed the one-page ceiling (107-run burst);
#899 and #903 closed the same class for the canary's count; the
10-page cap was the remaining tier, silent by construction: the stop
condition (`page_runs < per_page`) is exactly what does not hold when
the cap ends the walk, and nothing compared the fetched total with
the window the API itself counted. The org-wide burst class scales
with PR traffic (141 raw runs in 48h at the time of the fix), so a
1000+ run window is the big-day case the cap exists for, and it is
the day the patrol's counts matter most.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  #939 PR-surface caveat's derivation gained its second surface.
  `_dorny_covers_workflows` (the dorny `detect-changes` filter read
  #940 landed) decided the caveat alone, but the #939 recommendation
  is to run this suite from `actionlint.yml`'s `workflow-paths` job -
  a wiring shape that filter read cannot see. A landed actionlint
  step would therefore have left both docs' caveat in place forever:
  the pin the #940 record promised "flips honestly" could not flip.
  The covered verdict now reads both surfaces
  (`_pr_verdict_reaches_workflow_only_prs`), the new
  `_actionlint_runs_this_suite` detector keys on an executed workflow
  line invoking this suite (either the `-p` discovery pattern or a
  direct `python3 scripts/test_...py`, comments excluded - the same
  comment-does-not-wire rule `lib_wiring_doc_drift.invocation_lines`
  applies), and four new tests pin the flip in both directions.
- `docs/slo.md`, `runbooks/scheduled-workflow-failure.md`: each
  caveat paragraph now names the actionlint `workflow-paths` job as
  the #939 fix and states that the suite derives the caveat from both
  surfaces, so the wiring PR must drop the caveat in the same change.
- The #940 record landed the caveat pin with a one-surface detector
while the issue's recommended fix lives on the other surface. That
asymmetry mattered the moment a workflows-capable lane picked up the
wiring: the step would have made the caveat false (a workflow-only
PR would then see the verdict) while the pin still demanded it in
both docs - the exact "landed fix described as a gap" mirrored drift
the caveat test's own failure message names. The detector needed to
know the wiring shape it was waiting for, or its promise to flip was
unreachable. This is the pushable half of #939: the workflow step
itself still lives under `.github/workflows/**`, which this lane's
token cannot push, and stays specced in the issue for a
workflows-capable lane or a maintainer.
- On this tree nothing user-visible changes: the caveat stays (both
surfaces unwired, `test_real_actionlint_today_carries_no_wiring_step`
pins that read) and both docs carry it. The suite grows 10 -> 14
tests. Red-first verified: a detector stubbed to always-False fails
the two flip tests; a never-matching regex fails the same two; a
detector that drops the comment filter fails the comment-only test;
and on a tree with the recommended step planted in `actionlint.yml`
the caveat test fails both docs with the drop-the-caveat message,
which is what the wiring PR will see and act on.
- `docs/slo.md`: three passages still described landed wiring as
  pending after PR #972 flipped the drift-pinned clauses. The
  Alert-canary health entry opened "will have the matching
  structured-summary record ... once the workflow step that invokes it
  lands" and carried two more "will carry" / "once the record is
  wired" hedges; the weekly-liveness entry said the canary watches the
  alert workflow "and, once the #837 wiring lands, the patrol"; and the
  canary entry's watchdog sentence was a garbled fragment ("no
  structured record once the patrol's lands") that reads as a
  broken edit of an already-pending sentence. All five sites now state
  the landed state (the step exists in `alert-canary.yml` and the
  patrol-liveness step landed with #837's merge `ad002f0`), and the
  garbled sentence is repaired into a readable past-tense claim.
- The wiring-doc drift suites pin only two exact clauses per entry - the
"not yet invoked by any workflow" sentence and the grep-only-the-test-
suite diagnostic - so a wiring PR that flips those two while leaving
the surrounding future-tense scaffolding (entry-opening "will have ...
once ... lands", "will carry", "once the record is wired", "once the
#837 wiring lands") passes every gate while the entry still teaches
that the record does not exist yet. A reader of `docs/slo.md` today
learns that the canary's own outcome record and the patrol's liveness
coverage are still to come, when both landed on 2026-12-11 (#972
merged 20:13Z, #837's wiring #968 merged 15:15Z). The drift suites
stay green both before and after this change (the flipped clauses they
pin are untouched); this is prose accuracy, not a wiring change.
- `scripts/test_lib.sh`'s `assert_grep`, `assert_contains`, and
  `assert_not_contains` helpers no longer pipe `printf` into
  `grep -q`. Under `set -o pipefail`, `grep -q` exits as soon as it
  matches while the writer is still writing, so the writer can take
  SIGPIPE (exit 141) and the whole pipeline reports failure even with
  the needle present: a false negative at roughly 0.5-1.5% per call on
  the ~30-38KB haystacks the usage-header assertions feed in. The
  helpers now pipe to plain `grep`/`grep -F` with stdout redirected to
  /dev/null, which reads all stdin, cannot race the writer, and keeps
  exit-status semantics identical.
- `scripts/test_test_lib.sh` gained a SIGPIPE-race regression test
  that hammers each helper 2000 times with the repository's largest
  shell script as the haystack. Red-first verified: the `grep -q`
  shape returns 78 wrong verdicts in 6000 iterations; the fixed shape
  returns zero.
- `scripts/check_burst_tracker_closes.py`: the all-titles close
  audit's compliant verdict names the created-vs-close distinction
  (issue #1024, the folded #1004 finding the dedupe checklist
  carried). The Actions API retains no conclusion-at-instant
  history, so the audit reads each window's runs by their CURRENT
  conclusion whenever it runs; until now a keyword close whose
  verifying run was CREATED after the close - the live #1001 shape,
  keyword-closed 2026-12-13T08:44:41Z on merge `ab1f069` while its
  verifying run 49088731100 was created one second later - read
  `OK - a run of the workflow concluded success ... (1 successful
  run(s) read)` forever, indistinguishable from a settled
  verification. The distinction reads from a BOUNDED post-close
  probe: `_post_close_success` asks the named workflow for
  successful runs created in `[close, close + 60 minutes]` (one
  page, one run body, the same server-side completion and success
  filters the open-ended read carries). The probe is bounded
  because the open-ended read cannot answer the question - the API
  returns runs newest-first, so its one run body is today's newest
  success, which postdates every historical close (the pre-probe
  draft stamped the distinction on all 21 of the tap's compliant
  closes, including #483 from 2026-09-17). On a probe hit the
  compliant reason appends `- the run was created <instant>, after
  the close; the close outran its verifying run by <gap>` (the #1001
  line reads `by 0:00:01`; #486 from 2026-09-17, outrun by two
  seconds, is the other live instance). The probe is one-sided like
  the #1015 filter: a settled close reads no post-close success in
  the window and keeps its plain reason, and a slow fix whose first
  green run lands beyond the bound also reads plain, the
  under-reporting direction. The verdict itself does not flip: the
  run did conclude success at or after the fix, the #1015 one-sided
  polarity rule stays intact, and the #983/#985, #998 and #1015
  shapes all keep their current verdicts (the existing suite stays
  green). New helpers `_parse_iso_instant` (a missing or
  unparseable instant reads as no comparison, never a fabricated
  one), `_render_gap` (the compact `0:00:01` form) and
  `_post_close_success`/`_probe_window_end` (the bounded read, its
  URL rendered in the API's native `Z`-suffixed form).
- `runbooks/scheduled-workflow-failure.md`: the all-titles audit
  paragraph gains the read-instant rule - the verdict's read instant
  is the audit's own, not the close's; a verdict on a tracker closed
  within the last patrol cadence is re-read once before acting on it
  (the #1015 flicker); the #1001 close-before-verification instance
  with its timestamps; the bounded probe with its 60-minute window
  and why the open-ended read cannot answer the question; the exact
  appended reason-line wording with the #486 second live instance;
  and the polarity notes that the probe is one-sided and the verdict
  stays compliant while the enforcement gap itself belongs to the
  keyword ban, not the audit.
- `docs/slo.md`: the `AUDIT_SUMMARY` record's entry gains the
  companion sentence (read at audit time, not close time; the #1001
  shape; the reason line names the distinction) beside the
  runbook pointer.
- `scripts/test_check_burst_tracker_closes.py`: sixteen new
  regression tests (124 -> 140 in this suite) - the pure
  classifier's (#1001 shape names the created-after-close fact and
  the gap, the one-second gap renders `0:00:01`, a run created
  before the close keeps the plain reason, a probe hit at the
  window bound still names the gap, a probe result not postdating
  the close is ignored, a run without created_at and a close
  without an instant keep the plain reason, the filing-window
  variant, the compact gap format) and the helper/walk level (the
  parser's defensive arms and cross-zone equality, the probe window
  end, the probe read's pinned URL shape, the empty-window and
  missing-created_at probe reads, the walk-level #1001 fixture
  through `audit_failure_tracker_closes`, and the walk's
  unreadable-close-instant probe skip).
- `scripts/test_patrol_fix_verification_doc_drift.py`: eight new pins
  (39 -> 47 in this suite) holding the runbook's read-instant rule,
  the re-read-once guidance, the #1001 instance, the pinned
  reason-line wording, the probe's 60-minute bound, the probe's
  one-sided polarity, the stays-compliant note, and the
  `docs/slo.md` companion sentence.
- `CONTRIBUTING.md`: local-gates Python count carried 924 -> 948 for
  the twenty-four new tests (the pre-rebase branch read 886 -> 910;
  main's #1026 added its own tests between the branch cut and the
  rebase).
- Issue
  [#1024](https://github.com/kubestellar/homebrew-tap/issues/1024)
  (re-filing the folded #1004 finding): the all-titles audit's
  verdicts are time-of-audit, not time-of-close. Two live shapes
  read the wrong way - #1001, keyword-closed one second before its
  verifying run existed (exactly the #983/#985 mechanical shape the
  #993 keyword ban exists to catch), reads OK forever because the
  historical read pairs `created_at` with the current conclusion;
  and #985's verdict flipped from VIOLATION to OK between the
  2026-12-13 and 2026-12-14 patrol runs with no close-event change
  (the #1015 completion filter removed the false count but cannot
  make the verdict stable, because the conclusion still arrives
  after the read). The fix is the folded finding's
  documentation-first recommendation: keep the verdicts, name the
  distinction in the line, and teach the re-read-once guidance - so
  a responder reading one line can tell a settled verification from
  an outrun one without re-deriving the timeline by hand.
- `.github/workflows/alert-canary.yml`: the CANARY_SUMMARY record's
  run-wide `action` leg is wired at last (issue #1028's workflow half,
  the one #1029's script half guarded but could not land): the
  alert-liveness step writes `action=` to `$GITHUB_OUTPUT` on every
  non-error exit path - `none` on the measured-pass exit,
  `comment`/`issue` before the alarm branch's two filings - and the
  summary step binds `CANARY_ACTION` from it, so a triager grepping
  the record after a stale-window alarm can finally distinguish "the
  canary filed its tracker" from "the binding is missing". A dead
  query still writes no action, keeping the leg at its honest
  `unknown` default. The `CANARY_ACTION_WIRED` constant in
  `scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`
  flipped to `True` in the same change, and the slo.md entry plus the
  failure runbook's canary section dropped their pending wording.
- `scripts/startup_failure_patrol.sh patrol-summary`: the PATROL_SUMMARY
  record's trailing `action` leg is now guarded. The `PATROL_ACTION` env
  was read but never validated, so a typo'd binding emitted verbatim at
  exit 0 as a plausible-looking value, and the crossed status/action
  pairs the workflow's own step gating can never produce (a `burst`
  window reading `"action":"none"` - the invisible-filing shape, a run
  that opened a tracker looking like an idle run in the one grep-able
  line - or a `pass` window with a filing word) emitted the same way.
  The mode now carries the same two guards the canary record's action
  legs gained in #1020 and #1028: a fail-fast vocabulary guard on the
  six-member `PATROL_ACTION_VOCABULARY` the env contract documents
  (`none`/`issue`/`comment`/`clean_window`/`skipped`/`unknown`) and
  status/action pair coherence keyed on the burst arm's step gating
  (`pass` pairs `none`/`clean_window`/`unknown`, `burst` pairs
  `issue`/`comment`/`unknown` - never `none` - and `query_error` pairs
  `unknown`/`skipped`), so an out-of-vocabulary or crossed binding
  exits 1 before any record is emitted. The absent binding stays the
  literal `unknown` on every status (by-hand runs are never refused),
  and every pair the workflow's `PATROL_ACTION` expression can produce
  still emits unchanged. Regression coverage: cases 18a-18c in
  `scripts/test_startup_failure_patrol.sh` plus the doc-drift suite
  `scripts/test_patrol_action_guard_doc_drift.py` holding the two
  record-reading doc paragraphs to the landed state (issue #1031).
- `.github/workflows/alert-canary.yml`: the CANARY_SUMMARY record's
  stuck-arm `stuck_action` leg is wired at last (issue #1038, the
  #1019 remainder whose script half landed as #1020): the stuck step
  writes `stuck_action=` to `$GITHUB_OUTPUT` on every non-error exit
  path - `none` on the measured-clean exit (before `exit 0`),
  `comment` before the alarm branch's comment on the existing
  tracker, `issue` before its new-issue branch, each write ahead of
  the exit or gh call it precedes so it survives into
  `steps.stuck.outputs` - and the summary step's `env:` binds
  `STUCK_ACTION: ${{ steps.stuck.outputs.stuck_action || 'unknown' }}`
  beside the existing `STUCK_*` bindings, so a triager grepping the
  record after a stuck-window alarm can finally distinguish "the
  stuck arm filed its tracker" from "the binding is missing". A dead
  query still writes no action, keeping the leg at its honest
  `unknown` default (the mode's coherence guard requires exactly
  that literal on a `query_error` status). The `STUCK_ACTION_WIRED`
  constant in `scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`
  flipped to `True` in the same change, and the slo.md Alert-canary
  health entry plus the failure runbook's stuck-arm paragraph
  dropped their pending wording to the landed tense.
- `runbooks/scheduled-workflow-failure/closing_the_loop.md`: the
  all-titles close audit's Closing-the-Loop bullet still quoted its
  2026-12-12 landing snapshot ("reads 19 trackers and reports the two
  2026-12-12 keyword closes as the only violations") as if it were
  the current read. The live audit now counts 21 tracker(s), 21
  close(s), 0 contract violation(s) - both keyword closes self-healed
  exactly as the runbook's own retroactive-compliance rule predicted
  (the 2026-12-13 canary and patrol slots ran green). The bullet now
  records the landing-day count as history, the 2026-12-15 read, and
  the snapshot-not-property rule for reading the count.
- `scripts/brew_install_smoke.sh` and `scripts/brew_test_installed.sh`:
  every `brew` call inside the formula loops is now stdin-redirected
  (`</dev/null`). Since PR #681 (2026-10-08) replaced the per-caller
  `for formula in "$FORMULA_DIR"/*.rb` glob with
  `while IFS= read -r name; do ... done < <(list_formula_names ...)`,
  the loop's stdin is the process-substitution pipe carrying the
  formula names - and the real Ruby `brew` child reads stdin on some
  platforms, draining that pipe so `read` hits EOF and the loop exits
  green after the FIRST formula. Every Homebrew CI run since 2026-10-08
  fetched, installed and `brew test`ed exactly one of the three
  formulae (`kc-agent`) on both matrix legs, reported
  `formula_count:1` in `BREW_INSTALL_SMOKE_SUMMARY:` and
  `BREW_TEST_INSTALLED_SUMMARY:`, and left `kubestellar-deploy` and
  `kubestellar-ops` never installed or tested by those steps - while
  `brew audit` kept covering all three (its `brew` call runs inside
  `$(...)`, a detached pipe). `brew_untap_self.sh`'s uninstall loop
  shares the same while-read shape but survived because its `brew
  uninstall` child does not read stdin; the redirect is applied to
  the two affected scripts only. The unit suites could not see the
  regression: their `brew` stubs never read stdin, so both suites
  pinned `formula_count:3` green while CI ran `formula_count:1`. Each
  suite now carries a stdin-draining stub case (a stub whose `brew`
  does `cat > /dev/null` before exiting 0) that fails on the unfixed
  script with the exact live shape (`formula_count:1`) and passes
  once the redirects land.
- `scripts/brew_untap_self.sh`: the `brew uninstall` call inside the
  formula loop is now stdin-redirected (`</dev/null`), closing the last
  instance of the #1048 stdin-drain class shape (#1057). Since PR #681
  (2026-10-08) put `while IFS= read -r name ... done <
  <(list_formula_names ...)` behind the uninstall loop, a brew child
  that reads stdin would drain the loop's pipe and end the loop after
  the FIRST formula, green, with `BREW_UNTAP_SELF_SUMMARY` reporting
  `uninstalled_count:1` while the remaining formulae stay installed -
  which is exactly what makes `brew untap` refuse (#426) and leaves the
  tap directory for setup-homebrew's post-job cleanup to choke on
  (#322). Live ubuntu runners have never shown a draining
  `brew uninstall` (every brew-ci run since PR #681 reports
  `uninstalled_count:3`, which is why the #1048 fix skipped this
  script), but that is a property of the runner's brew, not a contract
  the loop can rely on: `brew install`/`brew test` on the same runners
  drained their loops for 68 days (#1048), and a stdin-draining stub
  brew truncates this loop identically. The suite could not see the
  shape before: its `brew` stubs never read stdin, so
  `test_brew_untap_self.sh` pinned `uninstalled_count:2` green while a
  draining child got 1. It now carries a stdin-draining stub case that
  fails on the unredirected script (`uninstalled_count:1`, one
  uninstall call) and passes with the redirect.
- The three SLI workflows that had no structured per-run record now
  emit one: `codeql.yml`, `scorecard.yml` and `stale.yml` each gained
  an `if: always()` `summary` job that invokes
  `scripts/scan_summary.sh` with the served job's `needs.<job>.result`,
  so every CodeQL, Scorecard and Stale run leaves a grep-able
  `SCAN_SUMMARY:` record behind (status, job, language_count for
  CodeQL). The sharpest half: a failed stale sweep - whose reusable
  `actions/stale` step is `continue-on-error: true`, so the alert
  workflow's conclusion-based arm never fires - stops concluding
  green-with-no-artifact, because the record's `status` leg is that
  failure's only grep-able observable. This is the workflow half of
  the folded finding (dedupe checklist 1049); the script half landed
  in PR #1054. `docs/slo.md`'s three affected SLI rows were updated to
  the live-record wording in the same change, as
  `scripts/test_scan_summary_wiring_doc_drift.py` requires (the drift
  suite enforces the flip in both directions).
- The alert canary's `CANARY_SUMMARY` record now carries what the
  patrol-liveness arm did (`patrol_liveness_action`), completing the
  workflow half of #1061: the `Check startup-failure patrol ran in
  last 24h` step writes `patrol_liveness_action=none|comment|issue`
  to `$GITHUB_OUTPUT` ahead of each exit or filing, and the summary
  step binds `PATROL_LIVENESS_ACTION` from it, so a dead-patrol alarm
  no longer records `unknown` one second after commenting on or
  filing its tracker.
- The stuck-queued alarm body's pointer ("See
runbooks/scheduled-workflow-failure.md, the run-that-never-starts
paragraph.") now resolves on the landing page it names: the split
runbook's redirect stub carries a resolution line naming both the
paragraph and its page (`immediate_triage.md`, the 17th numbered
triage step the #1055 runbook half landed), so a responder following
the alarm body reaches the response in one hop instead of guessing
which of the four split pages holds it. Until this change the stub
mapped only the two historical anchors the pre-split file carried;
the pointer resolved only through the stub's index link, for a reader
who already knew the split's shape. New suite
`scripts/test_stuck_alarm_stub_resolution_doc_drift.py` (3 checks)
pins the resolution in both directions: while the alarm body carries
the pointer the stub must name the paragraph and its page, the named
page must hold the paragraph's class sentence, and a reworded pointer
trips the state-decided test (the same rename-trip the wiring-state
suites carry) so the pin cannot silently go stale behind a workflow
edit. The workflow half (repointing the alarm body directly at the
split page's exact anchor, and updating `ALARM_POINTER_RE` in both
suites in the same PR) remains for a workflows-capable lane.
- `docs/slo.md` and the failure runbook's canary section caught up
  with the CANARY_SUMMARY record's post-#1076 shape: slo.md's "all
  four detector windows" aggregate now says five and enumerates the
  alert-health window, and both documents' "the summary step binds
  all six legs" sentence now says fifteen and names the three action
  legs (`PATROL_LIVENESS_ACTION`/`STUCK_ACTION`/`CANARY_ACTION`)
  and the four `ALERT_FAILURE_*` legs the summary step binds since
  #1066, #1030/#1039 and #1076 landed them. The counts are derived
  from the summary step's `env:` map (15 detector legs on main
  `dbebbf7`), not hand-maintained prose integers, matching the
  kubestellar/console#25685 option-A ruling on this drift class
  (issue #1078).
- `.github/workflows/alert-canary.yml`: the alert canary's health step
  (`Check the alert workflow's runs are succeeding`) now writes its
  measured status (`clean`/`failing`) to `$GITHUB_OUTPUT` on every
  exit path, so the record's `alert_failure_status` leg reads the
  measured state instead of `unknown` on every measured window. The
  leg was written on the dead-query arm only (`query_error`): a
  measured clean window exited 0 writing just its counts and action,
  and a measured failing window wrote its filings - both left the one
  leg that names the alert layer's own health reading `unknown`
  forever, contradicting the `canary-summary` mode's vocabulary
  (`clean|failing|query_error|unknown`), the runbook's triage table
  and #1067's promised verification. The clean branch folds its two
  writes into one `{ ... } >> "$GITHUB_OUTPUT"` block (the SC2129
  shape cf04c69 established for the stuck step's clean branch) and
  the failing branch's status write lands ahead of its filings (the
  same write-ahead rule every action leg carries). The runbook's
  alert-health paragraph names the measured states in the same
  change, so the triage paragraph's `clean`/`failing` entries match
  what the step writes (issue #1082).
- `docs/slo.md` + `CONTRIBUTING.md`: indexed the two live summary
  records that had no documentation surface (issue #1097) -
  `VERIFY_PR_TITLE_SUMMARY` (emitted by `scripts/verify_pr_title.sh`
  on every `pr-verifier.yml` run since #735, 2026-10-13) and
  `BREW_AUDIT_SUMMARY` (emitted by `scripts/brew_audit_all.sh` on
  every `brew-ci.yml` run since #544, 2026-09-23). `docs/slo.md`
  gains one structured-summary entry per record (the brew-audit
  bullet names the `warned_count`/#515 tolerance and the
  `failed_formula` triage legs; the PR-gate bullet names the
  reject-path record as the failed title check's only fixed-shape
  observable), `CONTRIBUTING.md`'s local-gates section gains the
  title check's reproduction command and the record it prints, and
  the new both-directions suite
  `scripts/test_summary_record_doc_index_drift.py` derives each
  record's wired state from the tree (`run:`-line invocation of its
  script in its workflow, scoped past the paths-filter mentions that
  would mask an unwiring) and holds every doc surface to it.
- `runbooks/scheduled-workflow-failure/README.md`'s dead-dedup-query
  triage paragraph no longer binds the `Check for existing open issue`
  step name to the canary: `alert-canary.yml` carries no step of that
  name and never did, and since the #1091/#1095 re-points its dedup
  runs inside the tested `file-alarm` mode each detector step invokes,
  so the `gh issue list failed` diagnostic lands in the invoking
  detector step's log. The paragraph's canary arm now names the
  detector-step reality and the `CANARY_SUMMARY` record's `query_error`
  legs (the #978 contract the canary section already teaches), while
  the alert workflow and the patrol keep the named step (both still
  carry it). Two new tests in
  `scripts/test_alert_canary_dedup_read_doc_drift.py` hold the
  paragraph to the canary's actual step inventory in both directions:
  while the workflow holds no step of that name, the paragraph must
  not present it as the canary's, and the paragraph must keep naming
  where a red canary run's dedup diagnostic actually lives (a future
  canary step that takes the name, or a paragraph that stops naming
  steps for the canary, re-trips the pin and forces the doc along in
  the same PR) - the #1055 pointer class on the dead-dedup contract's
  runbook half, folded into the dedupe tracker (#1096) as the
  alert-canary component finding.
- `alert-canary.yml`'s weekly-stale loop now carries the `file-alarm`
  mode's exit status into the error tally (`|| { failed=1; weekly_error=...
  }`, issue #1100): the step runs `set -uo pipefail` without `-e`, so the
  bare invocation discarded a dead dedup query's exit 1 - a detected stale
  weekly workflow filed no tracker and landed in no tally, and the run
  exited green. The arm is the same read the verdict query one branch up
  takes, so a dead filing reds the step, reds the summary record's
  `WEEKLY_ERROR` guard, and the canary's own detector chain files the
  canary tracker.
- `scripts/test_alert_canary_summary_weekly_step_wiring.py` fact 5 pins
  the arm (red-first: verified failing against the bare invocation), so
  the discarded-exit shape cannot return unnoticed.
- The four wired CI summary scripts (`scan_summary.sh`, `actionlint_summary.sh`, `fuzz_summary.sh`, `brew_ci_summary.sh`) exited 1 for every `JOB_STATUS` except `success`, so the `if: always()` summary steps and jobs went red on each run the push-burst concurrency gate cancels (five main-push runs on 2026-12-17 alone) and on skipped runs. Their exit tails now use the `alert_issue_summary.sh` vocabulary case: `success`, `cancelled` and `skipped` exit 0 (a cancelled run is the concurrency gate superseding the head, not a failure), everything else still exits 1. The record still emits with the status verbatim, so `SCAN_SUMMARY: {"status":"cancelled",...}` remains the observable. Regression arms added to all four suites (issue #1114).
- `scripts/lib_burst_api_walk.py`: the all-titles close audit
  (`check_burst_tracker_closes.py --audit-all-titles`, the patrol's
  "Audit closed burst trackers" step) read the repository's workflow
  listing once per tracker - 21 identical API reads for the 21
  `Workflow failure:` trackers on 2026-12-18, ~60s of the patrol
  step's serial latency against its 5-minute job timeout, growing
  ~12s with every auto-filed tracker. The listing is now read once
  for the whole walk (lazily, on the first closed tracker, so an
  all-open walk still performs no workflow reads) and every tracker
  resolves against the cached listing; the full-page
  truncation-polarity refusal still fires on the single read. The
  step's 157 API calls drop to 137 and the verdict lines, summary
  records and exit codes are byte-identical (issue #1121).
- The `ALERT_ISSUE_SUMMARY` record now lands on correctly-gated-out (skipped) alert dispatch runs too: the emit step moved from inside the gated `open-issue` job to a `needs`-based `if: always()` sibling job, because a step-level `if: always()` cannot cross a job-level gate and every green watched completion skipped the whole job (#1124).
- `scripts/test_coverage_gate.py`: `MainGuardTests` now scrubs the
  gate's env-var knobs (`COVERAGE_MIN`,
  `COVERAGE_GATE_REPORT_ONLY`) around every test, the same
  per-test hygiene `ParseArgsTests` has carried since #747 fixed the
  intra-suite leak. Without it, the gate's own documented
  invocation - `COVERAGE_MIN=100 python3
  scripts/coverage_gate.py` (its docstring) - failed its own suite:
  `main()` runs the unittest discovery as a subprocess that
  inherits the environment, so the ambient var reddened the class's
  three default-threshold assertions with `threshold: 100` where 95
  was expected (`FAILED (failures=3)`, reproduced three-for-three on
  main `8953a0c`). CI was unaffected only because
  `validate-formulae.yml` scopes `COVERAGE_MIN` to the gate step,
  after the unittest step. A subprocess-shaped regression arm
  re-creates the ambient shape (the child runs the three
  default-threshold tests with `COVERAGE_MIN=100` in its inherited
  environment) and fails without the scrub, so the isolation cannot
  silently regress; the class also covers
  `COVERAGE_GATE_REPORT_ONLY`, whose truthy default makes
  `main([])` skip `_run_tests_under_coverage` entirely (issue
  #1126, the ambient-environment complement of #747).
- `.github/workflows/startup-failure-patrol.yml`: the canary-liveness
  detector's workflow half is wired (issue #1142, closing the gap PR
  #1137 left when the squash-carried `Closes #1136` keyword closed the
  spec holder one minute after the script half landed - the same
  orphaning shape #1139 caught for formula currency). The patrol now
  runs `Check alert canary ran in last 24h` after its summary step,
  before `Audit closed burst trackers`: it reads the canary's 24h run
  count through the tested `canary-liveness-count` mode
  (failed-query-is-fatal, so a dead query reds the patrol instead of
  reading as a quiet canary) and, on a zero count, files through the
  tested `file-alarm` mode with the `canary-liveness-body` render,
  deduping onto the same `Workflow failure: Alert Workflow Canary`
  title the #926 watch files so a dead canary and a red canary share
  one tracker. The mutual-watch pair is loop-free by construction
  (an Actions-API query triggers no `workflow_run` event). A canary
  that stops triggering entirely no longer silences all six detector
  windows at once with only the by-hand form to catch it.
  `docs/slo.md` and
  `runbooks/scheduled-workflow-failure/README.md` flip to the wired
  voice in the same change, exactly the flip
  `scripts/test_canary_liveness_wiring_doc_drift.py`'s wired branch
  enforces (verified: 5/5 on the wired tree, and both half-landing
  directions fail 2 tests each).
- `scripts/check_canary_summary_legs.py`: the gate now pins the two
  prose integers the CANARY_SUMMARY docs state ("carries all six
  detector windows", "binds all eighteen detector legs" in
  `docs/slo.md` and the scheduled-workflow-failure runbook) to the
  counts the summary step's `env:` map derives (distinct feeding step
  ids for the windows; env keys minus the `REPOSITORY`/`ALERT_FILE`
  plumbing pair for the bound legs), failing in both directions
  (issue #1144, the #1117 gate's fifth derivation site). The class
  fired three times (#978, #1078, #1119), each a full issue-plus-PR
  cycle to re-count what the tree already knows; the definitions live
  as named constants (`ENV_PLUMBING`, the window/leg claim anchors)
  so a maintainer changes what counts once, and
  `scripts/test_check_canary_summary_legs.py` grew nine red-first
  cases (26 total) covering the stale over-claim, the over-claim
  after a binding's removal, the rewritten-away claim sentence, an
  unmapped integer word, duplicate claims, a new window landing, a
  renamed runbook page, and the reflow property itself.
- Three detector scripts still narrated their workflow wiring as an open TODO after that wiring landed: `scan_summary.sh`'s header said the summary steps "need a workflows-capable lane ... until it lands" though PR #1060 landed them in all three SLI workflows, `check_formula_currency.py`'s docstring said its validate-formulae step was pending though PR #1140 landed it (and mislabeled `scan_summary.sh`'s half as unwired), and `event-caller-failure-count.sh`'s mode docs said the canary step needed a lane though issue #1108's wiring landed it. The three headers now state the wired hosts, and a new wiring-doc drift suite (`scripts/test_script_docstring_wiring_doc_drift.py`, 2 cases) pins each script's own header to the workflow's invocation state in both directions, so a future wiring PR that flips the docs but skips the script header reddens CI instead of passing silently.
- `pr-verifier.yml`'s concurrency group now keys on the PR number instead
  of `github.ref`: for a `pull_request_target` event `github.ref` is the
  base branch ref, so every PR shared one group and
  `cancel-in-progress: true` cancelled an earlier PR's `Verify PR Title`
  run whenever a second PR opened mid-run (seven cross-PR cancellations
  since the group landed in #646, each dependabot multi-PR burst
  cancelling its other members before any step ran). Different PRs now
  run concurrently while a newer event on the same PR still supersedes
  that PR's older run (#645's original intent, per-PR). A new
  `scripts/test_pr_target_concurrency_group.py` suite pins the rule for
  every `pull_request_target` workflow that declares a group.
- All six patrol/notify `_HOURS` window variables (`EVENT_CALLER_WINDOW_HOURS`,
  `STUCK_THRESHOLD_HOURS`, `LOOKBACK_HOURS`, the canary modes' `WINDOW_HOURS`,
  `alert-failure-count`'s `WINDOW_HOURS`, `weekly-stale`'s `PERIOD_HOURS` and
  `GRACE_HOURS`) now refuse zero and leading-zero values in the same breath as
  non-numeric ones, and every value that reaches `$(( ))` arithmetic carries a
  `10#` base-10 belt (issue #1164, the #1160 stranded-mode guard ported to its
  six sibling sites). Before, four of the six sites printed a clean-window
  count (exit 0) over a window they never measured: a zero window measured
  nothing, and the live Actions API answers `total_count 0` for the malformed
  `created=..*` range an empty lower bound produces, so a malformed window
  read as a healthy canary instead of a refusal.
- `scripts/shell_coverage_gate.sh`'s exit-3 diagnostic and header no
  longer teach `sudo apt-get install -y kcov` as the kcov install
  remedy: Ubuntu dropped kcov from the archive after jammy (22.04), so
  the command fails with "Unable to locate package" on every image this
  repository's CI can run (its own workflow builds the pinned kcov v43
  commit for that reason, issue #694). The stderr remedy now points at
  `brew install kcov` and the pinned-commit build, and the header
  states the apt gap instead of contradicting the workflow's install
  step (issue #1170).
- `alert-canary.yml`'s alert-liveness step wrote its `run_count` output
on the measured-pass branch only, so the stale window (the canary's
alarm condition: zero alert-workflow runs in 24h) read
`run_count:"unknown"` in the `CANARY_SUMMARY` record where the
canary-summary mode's own documented contract reads `0 for a stale
window` - the #1082 branch-coverage class on the #1034 leg. The alarm
branch now writes its measured zero ahead of the filing (the same
write-ahead every sibling count leg carries), and the summary step's
`RUN_COUNT` binding drops its outcome gate to the plain
`steps.alert-liveness.outputs.run_count || 'unknown'` sibling shape,
so a triager can distinguish "measured zero runs" from "query died"
through the count leg (issue #1172). The dead-query arm keeps
`unknown` (the dead query kills the step under `bash -e` before any
write), and two new pins in
`scripts/test_check_workflow_step_outputs.py` hold the write's
branch coverage and the ungated binding in both directions.
- `scripts/test_jscpd_ratchet.mjs` now pins `lib_emit_summary.mjs`'s
  escape, type-guard and table arms directly from the Node side
  (issue #1177): `jsonValue`'s `TypeError` guard for booleans,
  `undefined`, containers and symbols (the Python owner's `ValueError`
  twin was unit-tested while the Node one was reachable only through
  the uninstrumented parity subprocess), `jsonEscape`'s short-escape,
  `\u00XX` and DEL arms, `formatSummaryLine`'s wire bytes and empty
  prefix/key guards, `statusCell`'s `success` disjunct, the
  step-summary table's null cell, and `jscpd-ratchet.mjs`'s
  spawn-error arm (a runner without `npx` on PATH emits the error
  record with `clones` null instead of a guessed pass). Measured with
  Node's built-in coverage flags, both `.mjs` files now read 100%
  line / 100% branch / 100% function coverage, up from
  `lib_emit_summary.mjs`'s 97.54% / 78.95% with lines 59, 64 and
  126-128 never executed; every new assertion was verified to fail
  against a mutated owner.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure/README.md`:
  the CANARY_SUMMARY coverage sentences said "all six detector
  windows" while their own enumerations listed seven - PR #1173
  (merge d1db116) landed the stranded-check legs record-side first,
  updated both enumerations to name them, and left the aggregate
  window integer in front untouched, the #1078/#1119 recount class
  fired by the record-side half of a landing. Both sentences now say
  "all six detector windows the summary step wires, plus the
  stranded-check window's record-side legs" (issue #1184): the
  integer keeps counting the wired windows the derivation gate
  derives (the stranded-check binding is parked with a ledgered
  exemption), and the clause names the record-side family the integer
  cannot count.
- `scripts/check_canary_summary_legs.py`: the gate gained the sixth
  site (issue #1184): the docs' "plus ... record-side legs" clause is
  pinned to the record-side window families the derivation holds
  (legs the mode reads, the summary step's env map binds none of, and
  the ledger exempts from the workflow-env site), in both directions
  - a family the derivation holds but no clause names fails, and a
  clause naming a family the derivation no longer holds fails with
  it. The window-name resolution carries a documented prefix map
  (`RECORD_SIDE_WINDOW_NAMES`, the `LEG_KEY_RENAMES` shape: WEEKLY is
  the weekly-stale window, a spelling the census token cannot derive)
  with a hyphenated-family-token fallback. Red-first on the pristine
  tree: the unfixed docs fail the new site on both documents; the
  fixed tree passes.
- `scripts/test_check_canary_summary_legs.py`: 6 new cases for the
  sixth site (the wired baseline, the stale clause after a landing,
  the missing clause on a record-side landing, the naming-family
  pass, the wrong-family double failure, the duplicate-clause and
  reflow arms, and the fallback path), plus the pre-existing
  ledgered-exemption case now carries the clause its ledgered family
  requires - the pre-#1184 shape of that case (exemption alone, docs
  untouched) is the exact drift PR #1173 shipped. CONTRIBUTING.md's
  local-gates comment follows the suite count (1288 at #1185's
  landing, 1290 after #1190's two membership-mechanism tests) and
  names the sixth site.
- The 100% coverage ratchet's mandatory-membership gate can no longer
  miss a hand-run repair tool: `scripts/repin_quickstart_tag.py`
  (#1181, the quick-start repin a responder runs from the runbook when
  goreleaserbot's formula bump reddens main) landed fully exercised by
  its own suite yet on neither ratchet list, invisible to both of the
  #816 gate's duty sources at once - no workflow invokes it (it is
  hand-run by design) and its suite imports it under a non-`lib_`
  name the #880 discovery scan skipped. The module joins the ratchet
  in both places (`.coveragerc` and `coverage_gate.py`'s `--include`
  default, measured 100% line and branch: 77 stmts / 24 branches),
  and the membership gate's discovery source is widened to collect
  every non-test `scripts/*.py` module a discovered suite imports,
  prefix or not, with a red-first mechanism test for the non-`lib_`
  shape (#1188).
- The `canary-summary` mode's six action-leg guards now derive from
  the `*_ACTION_VOCABULARY` constants their refusal messages name
  (issue #1192): each guard calls the shared `in_action_vocabulary`
  helper with its constant, an exact-string membership walk over the
  pipe-separated members, so the constant is the guard's source and
  not just its message text. Until this fix the guards hand-copied
  the spellings into `case` arms, and the widening direction (a
  typo'd member admitted to a spelling, verified red-first on main)
  was invisible to every gate. A new derivation gate,
  `scripts/check_action_vocabulary_derivation.py` (with its suite
  `scripts/test_check_action_vocabulary_derivation.py`, run in the
  daily `validate-formulae` unittest discovery), fails when a guard
  reverts to a hand-copied spelling, a constant loses its guard, or
  a call names the wrong leg's constant. No behavior change: every
  accepted and refused value, and every refusal message byte, is
  unchanged (the full canary-summary behavior suite passes
  unmodified).
- Fixed `scripts/alert_issue_summary.sh`'s `ALERT_ISSUE_ACTION` guard hand-copying its vocabulary twice with no constant to derive from (issue #1202, the #1192 derivation-gap class in the alert-issue family): the case arm and the refusal message were two independent copies of `comment|issue|none|unknown` that could silently drift apart, and a widened or narrowed spelling was invisible to every gate. The guard now derives from a script-local `ALERT_ISSUE_ACTION_VOCABULARY` constant through an exact-string membership walk (the same shape as `notify_lib.sh`'s `in_action_vocabulary`), and the refusal message interpolates the constant. `scripts/check_action_vocabulary_derivation.py`'s census now covers this site as a second lib/site pair, with red-first regression cases in `scripts/test_check_action_vocabulary_derivation.py` (pre-fix hand-copied guard, diverged message hand-copy, orphaned constant, lost whole-member comparison, missing file), and the behavior suite's refusal grep pins the full member list instead of the prefix alone.
- `runbooks/scheduled-workflow-failure.md`: the split runbook's
  redirect stub now resolves the event-caller class section and the
  stranded-check class section, the two canary alarm-body pointers
  that dangled since their landings (#1112 and #1210) - a responder
  following either alarm body's "See
  runbooks/scheduled-workflow-failure.md, the <subject> class
  section." pointer landed on a page that named neither their
  section nor the page holding it, the exact #1055 finding the
  stuck alarm's pointer carried before its fix. Both sections
  already existed (the 18th and 19th numbered triage steps of
  `immediate_triage.md`); only the stub's one-hop resolution was
  missing. `scripts/test_alarm_pointer_stub_resolution_doc_drift.py`
  pins both pointers to their stub resolution lines and their target
  sections in both directions (a reworded or dropped pointer trips
  the state-decided test; a stub line that outlives its section's
  move fails the resolved-page check), so the third alarm of the
  family cannot ship the same dangling pointer again (issue #1211).
- `docs/slo.md`: the seven event-triggered reusable-caller gap entry's
  heading still read "(script half landed, unwired)" after the #1110
  wiring landed; it now reads "(script half landed, now wired)",
  matching the weekly-stale sibling entry's wording for the same state
  (the body already said "The workflow half has landed too").
- `scripts/test_slo_gap_heading_wiring_doc_drift.py` (new suite,
  issue #1217's holding half): pins the state phrase in
  `docs/slo.md`'s coverage-gap entry headings to the workflow wiring
  state the entry's own body records. The seven event-triggered
  reusable-caller entry's heading read "(script half landed,
  unwired)" for two days after the #1110 wiring landed because the
  #1134 widening edited the entry's body but not its heading
  parenthetical, and no suite noticed: the event-caller wiring suites
  pin the BODY's pending caveat, not the HEADING's state phrase. The
  new suite reads the same wiring act those suites read (a
  non-comment `alert-canary.yml` line invoking
  `event-caller-failure-count`), extracts the entry from its heading
  subject to the next top-level bullet, and holds the heading to
  exactly one state phrase in both directions: wired workflow means
  "(script half landed, now wired)" (and the body must still carry
  "The workflow half has landed too", the ground the heading
  summarizes), a lost invocation means the heading must flip back in
  the same change. Red-first both directions: on pre-fix main the
  heading pin fails; mutation probes (invocation commented out with
  the fixed heading, body sentence reworded) each redden exactly
  their pin. CONTRIBUTING.md's suite count moves 1324 -> 1327, held
  by the count-drift gate.
- `runbooks/formula-rollback.md`: Option B's local-verification step
  still taught `brew fetch --formula Formula/<name>.rb` /
  `brew install --formula Formula/<name>.rb`, a path form Homebrew's
  `Formulary` has refused since its "Require explicit private package
  source loading" change of 2026-11-09 (a `.rb` path prints "Loading
  formulae from paths or URLs is not supported; use a formula name."
  and loads nothing). The step now registers the edited checkout as
  the local tap (`brew tap kubestellar/tap "$(pwd)"`, the two-argument
  form) and verifies through the tap-qualified name every other
  command in the runbook already uses.
- The same class, code side (issue #1218): `scripts/verify_release_health.sh`
  fetched each formula with `brew fetch --formula <path>.rb`, hitting the
  same Formulary refusal on every real Homebrew while its stubbed test
  suite stayed green (the stub accepted path arguments; issue #1218's
  code-side note recorded that CI could not see this). The script now
  registers the checkout it runs from as the local tap itself (the
  two-argument `brew tap` form, tolerated only when a tap of that name is
  already registered, exit 2 otherwise, before any formula is judged) and
  fetches through the tap-qualified name. Both companion suites'
  `brew` stubs now refuse `.rb` path arguments the way a current
  Homebrew does, so a revert to the path form reddens the fetch cases
  themselves; a new doc-drift suite
  (`scripts/test_formula_rollback_brew_name_form_doc_drift.py`, 6 tests)
  holds the runbook's verify step to the tap-name form, the
  restriction note, and the registration prerequisite, in both
  directions.
- fixed(ci): the `canary-summary` record's run-wide window
  (`status`/`run_count`, the alert-liveness window) now carries the
  same three guard classes every other window in the record already
  had (issue #1220): a fail-fast `CANARY_STATUS` vocabulary guard
  (pass|stale|query_error, refused BEFORE the record is emitted -
  a bogus status used to emit a record carrying it and only then
  exit 1), a `RUN_COUNT` non-negative-integer-or-`unknown` guard
  (the tallies' contract), and status/count coherence (a `pass`
  status requires a non-zero count, `stale` exactly 0, `query_error`
  the literal `unknown`). The wired workflow produces only coherent
  pairs on every path, so nothing changes for CI runs; what the
  guards refuse is a future wiring edit or by-hand invocation that
  crosses the legs - the `check_canary_summary_legs` gate holds only
  that the env keys are bound, not that the mode validates what it
  reads. Fourteen new both-direction cases in
  `scripts/test_workflow_failure_notify_canary_summary.sh` pin the
  refused shapes and the wired pairs, red-first verified against
  the pre-fix mode.
- `.github/file-size-ratchet.txt`: reseeded the two canary-summary rows
  (838 -> 926 and 1261 -> 1370) to un-redden `unit tests + drift
  check` on `main` (issue #1224). The ratchet gate landed in #1216
  seeded from main `bf2f607`, but #1223 had merged 18 minutes earlier
  and already grown `scripts/notify-modes/canary-summary.sh` and
  `scripts/test_workflow_failure_notify_canary_summary.sh` past those
  ceilings, so every battery run on `main` after the gate landed
  failed on a size `main` never had - a seed race between two
  same-day landings, not a regrowth the gate caught. The reseed
  records the landed sizes; the only-tightens contract is unchanged
  (a future PR still must shrink a file before lowering its row, and
  nothing may grow past these numbers). No source file changed: the
  over-ceiling growth was #1223's own reviewed and merged work.
- The `list-runs` fixture time bomb (issue #1232): the 07:47 UTC
  2026-12-26 scheduled run of `Validate Formulae` reddened the
  battery on `test_startup_failure_patrol.list-runs.sh` with zero
  patrol commits in the window - the lookback-drop case's "fresh"
  fixtures (pinned at 2026-12-05T02:01:12Z) crossed the case's own
  500h window boundary because the walk's clock was the raw wall
  clock, and the case's own comment had named the expiry date
  ("runs up to 2026-12-26") instead of removing the wall-clock
  dependency. PR #1234 anchored the mode's window bound on the
  shared `now` clock (the documented `NOW` env override, the same
  bound discipline `event-caller-failure-count` and
  `stranded-check-count` carry) and pinned `NOW` on the expired
  case; this change completes the fix on every surface the class
  touches: `NOW` is pinned on every remaining dated-fixture walk
  in `scripts/test_startup_failure_patrol.list-runs.sh` (the
  huge-lookback cases still carried a 2029 fuse), an anchoring
  regression case (a pinned past clock with a narrow window) fails
  a quiet revert to the wall clock on the first post-revert run
  instead of on the next fuse, the fixture-time-bomb signature is
  recorded as Immediate Triage step 23 and a Known Recurring
  Failure Signatures row (the run-id-first triage every other gate
  class carries), the burst-patrol SLO record carries the
  anchoring contract, and `scripts/test_list_runs_window_clock_doc_drift.py`
  (15 tests) holds the mode, the suite and all three doc surfaces
  to the anchored state in both directions.
- `scripts/test_startup_failure_patrol.event-caller.sh` and
  `scripts/test_startup_failure_patrol.stranded.sh`: the e10a and
  sc10a regression cases for the patrol modes' warn-passthrough
  arms, the three guard lines issue #1162 measured unexecuted that
  sc22's landing did not cover (the event-caller walk's
  stderr-passthrough at `event-caller-failure-count.sh`, and the
  stranded mode's two: the walk query's and the open-PR resolution
  query's). Each case drives a stub `gh` that exits 0 while writing
  `gh: warning: rate limit approaching` to stderr and pins the
  #1538 contract: the warning passes through to the operator (the
  stranded case pins exactly one warning per query kind, so either
  arm's deletion fails it), stdout stays exactly the count line, and
  the warning is not read as an unparsable page. The newest merged
  kcov report on main `e016b0c` still recorded all three lines
  `lineNoCov` hits 0; the stuck mode's twin arm has carried test s10
  since the #1538 review. The ready branch
  `quality/stranded-event-caller-untested-arms-1162` carried these
  cases against the pre-split monolith the #1213 split deleted, so
  they are re-authored against the split family parts here (its
  sc10b twin was superseded by the landed sc22).
- `scripts/test_patrol_warn_arm_doc_drift.py` (new, 11 tests): holds
  the cases, the mode files' scratch-file and passthrough shapes,
  the runbook's two triage steps and `docs/slo.md`'s two mode
  records to the tested state in both directions, so the arms cannot
  silently lose their execution again.
- `runbooks/formula-rollback.md`: the User Self-Service Recovery
  Option 1 taught `brew install <raw-githubusercontent URL>`, the URL
  form Homebrew's Formulary has refused since the "Require explicit
  private package source loading" change of 2026-11-09 (the same
  restriction that closed the path form Option B's fix addressed) - a
  user following the shared recovery procedure mid-incident hit
  "Loading formulae from paths or URLs is not supported; use a formula
  name." from the very first command. The option now pins the local
  tap clone to the known-good commit with git and installs through
  the tap-qualified name, the form every other brew command in the
  runbook already uses, with a note returning the clone to main after
  the fix is live. The install line carries the
  HOMEBREW_NO_AUTO_UPDATE=1 prefix because brew auto-updates every
  installed tap before install, and that update rebases a clone
  pinned to a past commit back to origin/main - which would load the
  broken formula the recovery is escaping; the prefix keeps the
  install on the pinned checkout.
- The hot-file size ratchet's strict walk now reaches `scripts/` sub-directories at any depth: the ported comment promised a recursive reach while the find line carried `-maxdepth 1`, so an over-800-line file under `scripts/lib/` or a nested mode directory was invisible to the completeness arm - the un-watch-by-deletion hole one directory deeper (the kubestellar-mcp #1796 patrol-split shape). The separate notify-modes/patrol-modes find line is folded into the one recursive walk, and the regression suite gains four strict arms pinning both new shapes in the unlisted-fail and listed-pass directions.
- `docs/slo/slo-coverage-gaps.md`: the finished-jobs residue class's own SLO entry, deferred by PR #1252 while `docs/slo.md` sat at its 1550-line file-size-ratchet ceiling (the #1256 split removed the ceiling). The entry names the class (a run whose jobs ran and completed while the run-level record never closed - `status=in_progress`, `conclusion=null`, forever), why every conclusion-based detector is blind by construction and why the weekly-stale liveness read counts the stuck run's own timestamps as freshness, the org proof (console's Label Helper run 30165202220, stuck in_progress since 2026-07-25 with its one job green seven seconds in, invisible to console's status-filter-less patrol for five months - console #26612), the tested `stuck-inprogress-count` mode (si1-si10 of `scripts/test_startup_failure_patrol.stuck.sh`), the wired `Check for stuck in_progress runs` step, the three `stuck_inprogress_*` record legs and the by-hand backstop command. `scripts/test_stuck_inprogress_wiring_doc_drift.py` gains the slo.md pin its own docstring promised (the pending wording anchored to this entry's own subject, both directions, plus the wired-branch host-step pin sliced to the entry), its module docstring's deferral paragraph flips to the delivered state, and the coverage-gaps page's ratchet row reseeds to the landed size (the #1224 reseed shape for a landing's own reviewed growth).
- Reordered `brew-ci.yml`'s ubuntu leg so the CI-observability summary step runs before the untap teardown; `BREW_CI_SUMMARY`'s `installed_count` had read 0 on every ubuntu run for 102 days because the teardown uninstalled all formulae first (issue #1263). The order is pinned by a new wiring drift test.
- Fixed the three comment/docstring prose counts that lagged the canary's derived detector-window and pointer-family integers (issue #1268, the #1184 drift class in the inverse direction): the patrol workflow's `Check alert canary ran in last 24h` step comment and the canary-liveness wiring suite's header both said "all six of its detector windows" while the canary's summary step wires eight (alert-liveness, alert-failure, patrol-liveness, weekly-stale, stuck-queued, event-caller, stranded-check, stuck-inprogress); the alarm-pointer suite's docstring said "three tracker alarms" / "two dangling members" while the workflow files four pointer-bearing alarms and the spec table carries three rows; and `canary-liveness-count.sh`'s header carried the same stale six-window enumeration. Each site now names the derived count and the full enumeration the canary-liveness-body alarm already carries.
- The alert canary's `Check weekly workflows are not stale` step now also
  watches the three daily-cron workflows (`brew-ci.yml`,
  `validate-formulae.yml`, `stale.yml`) at a 24h period plus 36h grace, so
  a daily workflow that stops triggering entirely (Actions-UI disable, a
  dropped `schedule:` trigger, GitHub's 60-day inactivity auto-disable) can
  no longer go dark with every alert green. `brew-ci.yml` and
  `validate-formulae.yml` carry the tap's artifact-drift detection, which
  previously sat outside every liveness read in the repository (issue
  #1273). The period and grace are passed per file through the tested
  `weekly-stale` mode's existing `PERIOD_HOURS`/`GRACE_HOURS` env; no
  script change was needed.
- Cached the pinned-SHA kcov build in `validate-formulae.yml`'s
  `unit tests + drift check` job (issue #1274): the ~34s
  apt+clone+cmake rebuild of kcov v43 from commit
  `a39874f938ce13f7a65f253120d1ec946b349ffe` ran on every one of the
  ~100 monthly runs of this required job even though the build is
  deterministic for a given pin. `actions/cache` (v4.3.0, pinned by
  SHA like every action here) now restores the tarred binary keyed on
  the pin itself, so a re-pin changes the key and rebuilds - the
  immutable-digest pin discipline
  `scripts/test_validate_formulae_kcov_pin.sh` enforces is untouched,
  and the hit is observed as the restored tarball in the workspace
  rather than a `cache-hit` output read (the step-output gate cannot
  see an action's own outputs).
- Joined the Known Recurring Failure Signatures table's list-runs
  fixture-time-bomb row to the table body: the row landed (PR #1236)
  after a blank line, so GitHub rendered it as a raw paragraph of
  pipe-delimited text instead of a table row, hiding the
  discriminator, root cause and remedy a triaging responder is sent
  to read. A new contiguity arm in
  `scripts/test_list_runs_window_clock_doc_drift.py` holds the
  boundary-run row inside the contiguous table body, so a future row
  appended after a blank line fails the suite instead of rendering
  as prose.
- README "Checking which build you have" now shows the real captured output of each version command at the current formula-pinned releases instead of a placeholder SHA on a three-releases-stale version: `kc-agent --version` at v0.4.3 (commit `05b540f`, built 2026-12-20) and the three-line `kubestellar-ops version` shape at v0.9.29 (issue #1291). The example block is labelled "example output" so a reader comparing their own binary's report can trust the shape and the slot values both.
- `scripts/test_run_shell_tests.sh` now pins `SHELL_TEST_QUIET=0` on every runner invocation that asserts on `PASS` output lines (the all-pass, self-skip and lib-skip cases) and carries a ninth case that re-runs the whole self-test under an inherited `SHELL_TEST_QUIET=1`, after the runner's own documented quiet mode was shown to fail its regression suite on a pristine tree: a caller that exports the variable (a quieter local run) leaks it into the self-test, the three PASS-line assertions read missing, and `bash scripts/run_shell_tests.sh` reports `49 passed, 1 failed` on a tree that is green the moment the variable is unset (issue #1299). The sentinel-capped self-run holds the contract from the outside: the suite's exit code under the leaked environment is the proof.
- `validate-formulae.yml`'s kcov build-cache step now pins
  `actions/cache` at `55cc8345863c7cc4c66a329aec7e433d2d1c52a9`
  (v6.1.0), retiring `0057852bfaa89a56745cba8c7296529d2fc39830`
  (v4.3.0) - the repository's last `node20`-targeting action pin. The
  re-pin removes the "Node.js 20 is deprecated" warning GitHub's
  runners logged on every run of this required job (~100 runs/month)
  since the 2025-09-19 Node 20 runner deprecation (#1297). The step's
  contract (`path` + `key`) is unchanged across v5/v6 and no step
  reads the action's outputs, so the restore/upload hit path is
  identical; the cache key still names the pinned kcov SHA the
  install step builds, so a cache miss just rebuilds kcov once.
- Corrected the Scheduled Workflow Failure runbook's Immediate Triage step 8
  example budget for `validate-formulae.yml`'s main job (10 -> 20, the value
  commit 2a60f87 set), and pinned all three of step 8's example budgets to the
  workflow tree in both directions in the job-timeout doc-drift suite, so a
  future budget change without a runbook edit fails the suite instead of
  shipping a stale number (issue #1301).
- `scripts/brew_audit_all.sh`: the audit loop's `brew audit --strict` call is stdin-redirected (`</dev/null`), the identical one-line guard #1052/#1058 applied to the three sibling brew loops. The audit loop was skipped on the claim that its call runs inside `$(...)`, "a detached pipe" - but command substitution inherits the while-read's stdin, so a `brew audit` child that reads stdin truncates the loop green after the first formula (`BREW_AUDIT_SUMMARY` `formula_count:1` of 3, reproduced with the suites' own draining stub; issue #1303). The stale "detached pipe" claim in `brew_install_smoke.sh`'s header comment is corrected, and the `make_stdin_draining_stub_brew` helper the three sibling suites each defined locally is moved into `test_lib.sh` so the new `test_brew_audit_all.sh` Case 6 shares one copy instead of a fourth (jscpd ratchet holds at 0 clones).

### Security
- Pinned github/codeql-action to v4.39.7 (commit 536ab0c) in codeql.yml, one release ahead of the v4.39.6 dependabot left, carrying the GHSA-r4rr-x8p7-qv2x fix for registry and external repository tokens exposed through later job steps, debug artifacts, or the Actions cache.
- Percent-encode the `head` parameter of the stranded-check mode's open-PR resolution query (issue #1166): the branch name is an outside PR author's chosen git ref, and git ref rules allow `&`/`=`/`?`, so a branch like `evil&state=closed` previously reached `gh api` raw, flipped the resolution to `state=closed` (GitHub honors the first duplicate query parameter, verified live) and made the mode print a false `run_count=0` for the exact class it exists to detect. The value now rides the URL percent-encoded (the console-kb sibling's `encodeURIComponent` contract), with sc20/sc21 red-first suite cases pinning the encoded form and the honest-branch answer.

