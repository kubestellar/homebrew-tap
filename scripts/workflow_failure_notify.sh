#!/usr/bin/env bash
# workflow_failure_notify.sh — render the markdown bodies used by
# .github/workflows/scheduled-workflow-failure-issue.yml's "Comment on
# existing issue" and "Open new issue" steps (applied in #441).
#
# Its inline printf/heredoc body-building logic had zero test coverage,
# unlike every other CI-log script in this repo (fuzz_summary.sh,
# brew_ci_summary.sh, verify_release_health.sh all have companion
# test_*.sh files). This script extracts that formatting so it can be
# regression-tested here and reused verbatim by the applied workflow.
#
# Stdout-only: no exporter, metrics backend, or off-box data flow.
#
# Usage:
#   workflow_failure_notify.sh comment-body
#   workflow_failure_notify.sh issue-body
#   workflow_failure_notify.sh failed-jobs
#   workflow_failure_notify.sh check-existing-issue
#   workflow_failure_notify.sh canary-run-count
#   workflow_failure_notify.sh canary-body
#   workflow_failure_notify.sh alert-failure-count
#   workflow_failure_notify.sh alert-failure-body
#   workflow_failure_notify.sh canary-summary
#   workflow_failure_notify.sh patrol-canary-run-count
#   workflow_failure_notify.sh patrol-canary-body
#   workflow_failure_notify.sh weekly-stale
#   workflow_failure_notify.sh weekly-stale-body
#   workflow_failure_notify.sh file-alarm
#
# Required env vars (mirroring the workflow_run event context):
#   WORKFLOW_NAME   - e.g. "Fuzzing"
#   RUN_ID          - e.g. "123456789"
#   RUN_URL         - e.g. "https://github.com/.../actions/runs/123456789"
# issue-body also uses:
#   WORKFLOW_FILE   - e.g. ".github/workflows/fuzz.yml"
# Optional for comment-body / issue-body:
#   FAILED_JOBS     - comma-joined failed job names; omitted row if unset/empty.
#   NOW             - override the timestamp line (used by tests); defaults
#                     to the current UTC time.
#
# failed-jobs mode uses (called by the single `Fetch failed jobs` step in
# .github/workflows/scheduled-workflow-failure-issue.yml, which previously
# inlined the same `gh run view … --jq …` snippet twice):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   RUN_ID          - e.g. "123456789"
# failed-jobs prints the comma-joined names of jobs whose conclusion is
# "failure" for that run, or the empty string if `gh run view` errors
# (matching the `2>/dev/null || echo ""` swallow-on-error contract the
# workflow already relies on so the follow-up step is not blocked).
#
# check-existing-issue mode uses (called by the `Check for existing open
# issue` step in .github/workflows/scheduled-workflow-failure-issue.yml,
# by the same-titled step of startup-failure-patrol.yml, and inline by
# alert-canary.yml — which previously inlined the same
# `gh issue list … --jq …` dedup snippet untested):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   WORKFLOW_NAME   - e.g. "Fuzzing"
#   GH              - override the gh binary (used by tests)
# check-existing-issue prints two lines, mirroring the step's
# $GITHUB_OUTPUT contract:
#   exists=true|false
#   issue_number=<N>        (second line only when exists=true)
# It searches open issues labeled "workflow-failure" whose title is
# exactly "Workflow failure: <WORKFLOW_NAME>" (the `--search` full-text
# query narrows the candidate set; the `select(.title == …)` jq filter
# then enforces an exact match so a workflow name that is a substring of
# another, e.g. "CodeQL" vs. "CodeQL Analysis", cannot dedup onto the
# wrong issue). A failed `gh issue list` query is FATAL: exit 1 with a
# diagnostic on stderr, never an `exists=false` line — the exact
# failed-query-is-fatal policy canary-run-count established for its own
# query. Before this, a dead dedup query (auth hiccup, rate limit, API
# outage) read as "no open issue" in all three calling workflows: the
# alert workflow and the patrol each filed a duplicate tracker for a
# burst already being tracked, and the canary opened a second
# workflow-failure issue for an alarm already filed — the silent branch
# was the empty-`$existing` path, which the plain unredirected command
# substitution handed to on any gh failure.
#
# canary-run-count mode uses (called by the same
# .github/workflows/alert-canary.yml step as canary-body, after its own
# `gh run list` query, so the query lives in one tested place instead of
# inline in the workflow — the same extraction this script already did
# for the alert workflow's dedup/failed-jobs snippets):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE      - e.g. "scheduled-workflow-failure-issue.yml"
#   GH              - override the gh binary (used by tests)
#   WINDOW_HOURS    - lookback window in hours (default 24; used by tests)
# canary-run-count prints a single line `run_count=<N>` (N >= 0) on a
# successful query, mirroring the `issue_number=<N>` line contract
# check-existing-issue already established, so the workflow can consume
# it with the same `sed -n 's/^run_count=//p'` shape. The count is the
# Actions API's server-computed `total_count` for the lookback window:
# the query hits `repos/<repo>/actions/workflows/<file>/runs` with the
# window passed server-side as the `created=<ISO>..*` range parameter
# (the same mechanism startup_failure_patrol.sh list-runs uses for its
# lookback, #846) and `per_page=1`, so the count is exact no matter how
# many runs the window holds — counting a fetched page instead (gh run
# list --limit 100, the pre-#899 shape, or #899's window-bounded page)
# can only produce `min(runs_in_window, 100)`, which read as exactly
# `100` while this repository's 24h window held 116+ runs. gh's stderr
# is kept off stdout (warnings pass through to this script's own stderr,
# where the workflow's log still shows them) so a successful-but-warned
# query cannot pollute the count line. A failed `gh api` query is
# fatal: exit 1 with a diagnostic on stderr, so a dead canary fails its
# job instead of falling into the COUNT-empty false alarm branch (see
# the inline-`gh` contract note in the case arm).
#
# canary-body mode uses (called by the "Check alert workflow ran in last
# 24h" step in .github/workflows/alert-canary.yml; alert-canary.yml is itself the canary for
# scheduled-workflow-failure-issue.yml, i.e. the one place a silent
# formatting regression would have no other alerting layer to catch it):
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   GITHUB_SERVER_URL - e.g. "https://github.com"
#   GITHUB_RUN_ID     - e.g. "123456789"
# canary-body prints the single-line issue/comment body used when the
# alert workflow itself hasn't run in 24h. The dedup check ahead of it
# reuses the existing check-existing-issue mode verbatim (same
# "Workflow failure: <WORKFLOW_NAME>" title contract), with
# WORKFLOW_NAME="Open Issue on Scheduled Workflow Failure" — no new mode
# needed for that half.
#
# alert-failure-count mode uses (to be called from a health step of
# .github/workflows/alert-canary.yml beside the liveness step, the
# workflow half of the alert-health finding; the same two-half shape
# canary-summary and the patrol-canary modes took):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
# Optional:
#   GH                - override the gh binary (used by tests)
#   WINDOW_HOURS      - lookback window in hours (default 24, matching
#                       canary-run-count's own window)
# alert-failure-count prints one `failure_count=<N>` line and one
# `startup_failure_count=<M>` line - the counts of the alert
# workflow's in-window runs that concluded `failure` and
# `startup_failure` respectively, each through the Actions API's
# server-computed `total_count` with the window passed server-side as
# the `created=` range parameter and the conclusion as the `status=`
# filter (the same exact-count mechanism canary-run-count reads, so
# no page ceiling can undercount either). It exits 0 whatever the
# counts (a non-zero count is the DETECTED state; the alarm branch
# belongs to the calling step, the same polarity the liveness count
# carries) and 1 on a failed or unparsable query, so a dead query can
# never read as a healthy window. An empty window (both counts 0) is
# also exit 0 here: zero runs at all is the LIVENESS step's alarm,
# not this mode's - a health alarm on an empty window would
# double-file the liveness step's tracker with different wording.
#
# alert-failure-body mode uses (called by the same health step's
# alarm branch):
#   ALERT_FILE          - e.g. "scheduled-workflow-failure-issue.yml"
#   REPOSITORY          - e.g. "kubestellar/homebrew-tap"
#   GITHUB_SERVER_URL   - e.g. "https://github.com"
#   GITHUB_RUN_ID       - the canary's own run id
#   FAILURE_COUNT       - the count mode's failure_count value
#   STARTUP_FAILURE_COUNT - the count mode's startup_failure_count value
# alert-failure-body prints the single-line issue/comment body used
# when the alert workflow's own runs are failing (running but
# concluding failure) - the job-level failure-mode wording, never the
# never-runs modes canary-body names, because the liveness step
# counted these runs and a trigger hunt is provably the wrong
# response. The dedup check ahead of it reuses the existing
# check-existing-issue mode verbatim with WORKFLOW_NAME="Open Issue
# on Scheduled Workflow Failure", the same title the canary's
# liveness alarm files, so a failing alert and a dead alert share one
# tracker instead of opening a second one.
#
# canary-summary mode uses (to be called from an `if: always()` step of
# .github/workflows/alert-canary.yml once the workflow half lands, the
# same two-half shape the patrol's PATROL_SUMMARY record took — #839
# script half / #855 wiring):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
#   CANARY_STATUS     - the canary's outcome vocabulary, mirroring
#                       PATROL_STATUS: "pass" (query succeeded, the
#                       alert workflow ran in the window), "stale" (query
#                       succeeded, zero runs — the canary's alarm
#                       condition, the detected state this record
#                       exists to make grep-able), or "query_error" (the
#                       canary-run-count query failed; run_count is
#                       unknown, never zero)
#   RUN_COUNT         - the canary-run-count step's count (0 for a stale
#                       window; for query_error pass the literal
#                       "unknown" so the record cannot be mistaken for
#                       a clean zero)
# Optional:
#   WINDOW_HOURS      - the window the count was measured over (default
#                       24, matching canary-run-count's own default)
#   CANARY_ACTION     - what the canary did about the window ("none"
#                       for a pass, "comment" or "issue" when it filed
#                       or commented on the workflow-failure alarm,
#                       "skipped" when the alarm steps were skipped
#                       after a query error); defaults to "unknown".
#                       Guarded by CANARY_ACTION_VOCABULARY (a
#                       fail-fast vocabulary check, the same contract
#                       the STUCK_ACTION leg carries) and by
#                       status/action coherence guards: a "pass"
#                       status requires "none" or "skipped", a "stale"
#                       status requires a filing action ("issue"/
#                       "comment"), a "query_error" status requires
#                       "none"/"skipped"/"unknown". An "unknown" action
#                       keeps every status (the unbound state is not a
#                       measured did-nothing, the same one-sided rule
#                       the stuck coherence guards carry), so the
#                       guards are safe ahead of the workflow half
#                       that will bind the env (#1028)
#
# canary-summary also carries the canary's three OTHER detector windows
# (issue #978, the console 25736 record-contract class: one canary run
# measures four windows; a record that describes only the first makes a
# detected window on any other leg read as a clean canary in the one
# grep-able line). Each leg is optional and defaults to the literal
# "unknown" — never "success"/"fresh"/"0"/"clean" — so an unbound leg
# (a by-hand run, a sibling port, a future workflow edit that drops the
# binding) can never read as a measured clean window. The PATROL_LIVENESS
# binding already sat in alert-canary.yml's summary step before this
# change; the mode never read it (the dead hand-off #978 documents), and
# nothing failed — the absent-measurement default is the rule that makes
# such a gap visible in the record instead of invisible everywhere:
#   PATROL_LIVENESS   - the patrol-liveness step's outcome
#                       ("success"/"failure"/"skipped"/"cancelled"), or
#                       the literal "unknown" when not bound. A
#                       "failure" is that step's detected state (the
#                       alarm it filed), not a canary-record error.
#   PATROL_LIVENESS_ACTION - what the patrol-liveness arm DID about
#                       its window ("none" for a measured healthy
#                       patrol window it filed nothing about, "comment"
#                       or "issue" when it commented on or filed the
#                       dead-patrol tracker), or the literal "unknown"
#                       when not bound - never "none": the absent
#                       binding is not a measured did-nothing (the
#                       same polarity every action leg carries). The
#                       run-wide CANARY_ACTION cannot carry this: no
#                       workflow expression derives it from the
#                       patrol-liveness step's filing branches, so a
#                       dead-patrol alarm that comments on its tracker
#                       records patrol_liveness_action "unknown" today.
#                       Guarded by PATROL_LIVENESS_ACTION_VOCABULARY
#                       (a fail-fast vocabulary check, the same
#                       contract STUCK_ACTION carries) and by
#                       status/action coherence guards: a "success"
#                       outcome requires "none" (the step's exit-0
#                       path filed nothing), a "failure" outcome
#                       requires a filing action ("issue"/"comment"),
#                       and an "unknown" outcome requires the literal
#                       "unknown" (a query that died before any branch
#                       ran). An "unknown" action keeps every status
#                       (the unbound state is not a measured
#                       did-nothing), so the guards are safe ahead of
#                       the workflow half that will bind the env.
#   WEEKLY_FRESH      - the weekly-liveness step's fresh-verdict tally
#                       (0-4), or "unknown" when not bound
#   WEEKLY_STALE      - the weekly-liveness step's stale-verdict tally
#                       (the detected state, still exit 0 for the record
#                       — the alarm belongs to the step that filed it),
#                       or "unknown" when not bound
#   WEEKLY_ERROR      - the weekly-liveness step's dead-query tally; a
#                       non-zero value reds this mode (a dead query must
#                       not read as a clean weekly window), "unknown"
#                       when not bound
#   ALERT_FAILURE_STATUS - the alert-health step's status vocabulary
#                       ("clean"/"failing"/"query_error", the #1063
#                       health step's step-output contract), or
#                       "unknown" when not bound
#   ALERT_FAILURE_COUNT - the alert-health step's in-window `failure`
#                       count (the detected state when non-zero, still
#                       exit 0 for the record - the alarm belongs to
#                       the step that filed it), or "unknown"
#   ALERT_FAILURE_STARTUP_COUNT - the alert-health step's in-window
#                       `startup_failure` count, or "unknown"
#   ALERT_FAILURE_ACTION - what the alert-health arm DID about its
#                       window ("none" for a measured clean window it
#                       filed nothing about, "comment" or "issue" when
#                       it commented on or filed the failing-alert
#                       tracker), or "unknown" when not bound - never
#                       "none": the absent binding is not a measured
#                       did-nothing (the same polarity every action
#                       leg carries). The run-wide CANARY_ACTION cannot
#                       carry this: no workflow expression derives it
#                       from the alert-health step's filing branches.
#                       Guarded by ALERT_FAILURE_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "failing" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a query
#                       that died before any branch ran). An "unknown"
#                       action keeps every status, so the guards are
#                       safe ahead of the workflow half that will bind
#                       the env.
#   STUCK_STATUS      - the stuck-queued step's status vocabulary
#                       ("clean"/"stuck"/"query_error", the console
#                       #25737 shape), or "unknown" when not bound
#   STUCK_RUN_COUNT   - the stuck-queued step's count, or "unknown"
#   STUCK_ACTION      - what the stuck arm DID about its window
#                       ("none" for a measured clean window it filed
#                       nothing about, "comment" or "issue" when it
#                       commented on or filed the stuck tracker), or
#                       "unknown" when not bound - never "none": the
#                       absent binding is not a measured did-nothing
#                       (the same polarity every measurement leg
#                       carries). The run-wide CANARY_ACTION below
#                       cannot carry this: no workflow expression
#                       derives it from the stuck step's filing
#                       branches, so a stuck run that comments on its
#                       tracker records action "unknown" today (the
#                       console #25766 class, this repository's 6th
#                       sibling instance)
# canary-summary prints a single `CANARY_SUMMARY:
# {status,run_count,window_hours,action}` line via
# scripts/lib_emit_summary.sh (the shared bash owner of the
# `'<PREFIX>: {json}'` CI summary wire contract), plus the generic
# $GITHUB_STEP_SUMMARY table when that variable is set — the
# every-sibling-emits-one convention fuzz_summary.sh, brew_ci_summary.sh,
# unittest_summary.sh, jscpd-ratchet.mjs and startup_failure_patrol.sh's
# patrol-summary established (#544, #730, #726, #735, #811, #829, #839).
# The canary is the alerting layer's own watchdog — the one workflow in
# this repository whose scheduled green run otherwise leaves nothing
# grep-able behind (its job log today shows only the run-count echo and
# the Actions step name), so a clean window, a detected stale alert
# workflow, and a dead query are indistinguishable from the log alone.
#
# Exit status: 0 on success (including failed-jobs' swallow-on-error
# case), 1 on missing mode or missing required env var. canary-summary
# exits 0 when CANARY_STATUS is "pass" or "stale" and 1 on
# "query_error" or any other value, so a step wired with `if: always()`
# still surfaces the query failure through the job conclusion — the
# same contract patrol-summary established for the patrol's own record.
#
# patrol-canary-run-count and patrol-canary-body modes use (to be called
# from a second liveness step of .github/workflows/alert-canary.yml once
# the workflow half of #837 lands — the same two-half shape
# canary-summary took: script + tests first, wiring after):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   PATROL_FILE       - e.g. "startup-failure-patrol.yml"
#   GITHUB_SERVER_URL - patrol-canary-body only
#   GITHUB_RUN_ID     - patrol-canary-body only (the canary's own run)
#   GH                - override the gh binary (used by tests)
#   WINDOW_HOURS      - patrol-canary-run-count only, lookback window in
#                       hours (default 24; used by tests)
# patrol-canary-run-count is canary-run-count with the watched file
# bound to the patrol: the startup-failure patrol is the ONLY detector
# for the pull_request_target startup_failure burst class
# (scripts/startup_failure_patrol.sh header), and a patrol that never
# runs at all is invisible to every existing layer — the alert
# workflow's workflow_run arm fires only when a patrol run completes,
# and the canary today checks only scheduled-workflow-failure-issue.yml
# (#837). The mode carries the same single `run_count=<N>` line
# contract, the same exact server-computed `total_count` window count,
# and the same failed-query-is-fatal policy as canary-run-count
# (exit 1, diagnostic on stderr, never a zero or empty count), so the
# future workflow step can be a mirror of the existing one.
# patrol-canary-body is canary-body with the failure-mode wording the
# patrol needs ("never runs" is the detected state, not "fails to
# start") and the same single-line shape the existing step's
# gh issue create/comment --body usage requires. The dedup check ahead
# of it reuses check-existing-issue verbatim with
# WORKFLOW_NAME="Startup Failure Patrol" — the same title the alert
# workflow's patrol arm already files for a failing patrol run, so a
# dead-patrol alarm dedups onto the same open issue rather than opening
# a second one.
#
# weekly-stale and weekly-stale-body modes use (to be called from a
# weekly-liveness step of .github/workflows/alert-canary.yml once that
# wiring lands — the same script-first, wiring-after two-half shape
# patrol-canary took): four workflows in this repository run on a
# weekly cron (codeql.yml Mon 04:00, scorecard.yml Mon 06:00, fuzz.yml
# Mon 08:00, actionlint.yml Mon 12:00), and the scheduled-workflow
# failure alert fires only on workflow_run *completed* events, so a
# weekly workflow that stops triggering entirely (disabled in the
# Actions UI, `schedule:` dropped in a refactor, or GitHub's 60-day
# scheduled-workflow inactivity auto-disable) produces zero events and
# zero signal anywhere — the alert workflow cannot see a run that never
# happened, and the canary's existing 24h liveness check watches only
# the alert workflow itself. A weekly period also means the loss is
# invisible for up to a week before a human could even suspect it, and
# the SLO table's "fraction of scheduled runs that succeed" is vacuous
# with no runs in the denominator.
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   WEEKLY_FILE       - e.g. "codeql.yml" (the watched weekly workflow)
#   GH                - override the gh binary (used by tests)
#   PERIOD_HOURS      - the workflow's expected cron period in hours
#                       (default 168, one week; used by tests)
#   GRACE_HOURS       - slack on top of the period before a workflow
#                       counts as stale (default 60; a missed cron slot
#                       plus GitHub's schedule jitter should not file an
#                       issue, but two missed slots must)
# weekly-stale queries the newest run of WEEKLY_FILE of ANY event (a
# push/PR run refreshes the workflow's health signal the same way a
# scheduled run does; what the check catches is a workflow with no runs
# of any kind for period+grace, which is exactly the disabled/dead
# state) and prints a single verdict line:
#   verdict=fresh  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
#   verdict=stale  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
# A failed `gh run list` query is fatal (exit 1, diagnostic on stderr,
# never a verdict line) — the same failed-query-is-fatal policy
# canary-run-count established, so a dead query reds the future canary
# step instead of reading as a fresh workflow. A workflow with NO runs
# at all also prints verdict=stale with age_hours=unknown (never
# fresh); the workflow file may have been renamed or the query scope
# may be wrong, both of which an operator must look at, not swallow.
# weekly-stale-body prints the single-line alarm body for the stale
# case, carrying the weekly-cadence context (period + grace, the
# newest run's age, the workflows URL, the runbook link, and the canary
# run URL). The dedup half ahead of it reuses check-existing-issue
# verbatim with WORKFLOW_NAME="Open Issue on Scheduled Workflow
# Failure" — the same title the canary's existing alarm path files, so
# a weekly-staleness alarm dedups onto the same open issue rather than
# opening a second one, and an operator reading that issue sees both
# alarm classes in one thread.
#
# file-alarm mode uses (issue #1084's script half: the alarm-filing
# decision shared by the 7 inline `if [ -n "$EXISTING" ]; then gh
# issue comment ... else gh label create ... gh issue create ... fi`
# blocks across alert-canary.yml, startup-failure-patrol.yml and
# scheduled-workflow-failure-issue.yml):
#   REPOSITORY       - e.g. "kubestellar/homebrew-tap"
#   WORKFLOW_NAME    - the detector's workflow name (the dedup search
#                      key, same as check-existing-issue)
#   TITLE            - the full tracker title, e.g. "Workflow failure:
#                      Fuzzing" (the dedup matches the exact title)
#   BODY             - the alarm body (rendered by the caller's own
#                      body mode; file-alarm does not render bodies)
# Optional:
#   GH               - override the gh binary (used by tests)
#   LABEL_DESCRIPTION - override the label's description (the one
#                      inline copy that differed, the stuck arm's)
# file-alarm performs the dedup (this script's own
# check-existing-issue query, failed-query-is-fatal), then either
# comments on the existing tracker or ensures the workflow-failure
# label and files a new issue, printing `action=comment` or
# `action=issue` on stdout AHEAD of the gh call it describes (the
# #1028 write-ahead rule, now assertable by a suite), plus
# `issue_number=<N>` on the comment branch (the caller's own body
# mode may reuse it). It exits 0 after a successful filing either way
# — the alarm polarity (exit 1 after filing) belongs to the calling
# step, exactly as it does for the inline blocks it replaces; a dead
# dedup query exits 1 with NO action line, the failed-query-is-fatal
# policy #972/#974 established for the dedup half.

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

repo_root_notify="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_emit_summary.sh
. "$repo_root_notify/scripts/lib_emit_summary.sh"

mode="${1:-}"
now="${NOW:-$(date -u '+%Y-%m-%d %H:%M UTC')}"

# The stuck arm's action vocabulary (canary-summary's STUCK_ACTION leg,
# the mcp #1595 / mp #1350 / console #25766 / docs #7932 / kb #4197
# sibling shape): the arm's two measured actions plus the absent
# binding. "none" is a MEASURED clean window the arm filed nothing
# about; "unknown" is the absent binding; never the other way round.
# One shared constant so the mode's case spelling and the tests cannot
# drift apart (the same rule BURST_TRACKER_TITLE follows in the patrol
# script). No "cancel_clean" member: this repository's stuck arm has no
# self-heal sweep (the cancel is a maintainer step the runbook names),
# so there is no cleared-exit action the arm could record.
STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'

# The run-wide action vocabulary (canary-summary's CANARY_ACTION leg, the
# #1019 remainder): the canary's own measured actions about the
# alert-liveness window plus the two not-measured states. "none" is a
# MEASURED pass the canary filed nothing about; "skipped" is the
# alarm-steps-skipped-after-query-error state the mode's contract
# documents; "unknown" is the absent binding. One member wider than
# STUCK_ACTION_VOCABULARY because the run-wide arm has no clean/stuck
# pair to key on - a query_error status still leaves "skipped" as a
# meaningful action reading (the alarm branches were skipped, not run).
# One shared constant so the mode's case spelling and the tests cannot
# drift apart (the same rule STUCK_ACTION_VOCABULARY follows).
CANARY_ACTION_VOCABULARY='none|issue|comment|skipped|unknown'

# The patrol-liveness arm's action vocabulary (canary-summary's
# PATROL_LIVENESS_ACTION leg, the #1019 family's patrol-liveness
# member): the arm's two measured actions plus the absent binding.
# "none" is a MEASURED healthy patrol window the arm filed nothing
# about (the step's exit 0 path); "unknown" is the absent binding;
# never the other way round. No "skipped" member: unlike the run-wide
# arm the patrol-liveness step has no query-then-skip shape (the count
# query's fatal exit reds the step before any branch runs, so there is
# no skipped-alarm state to record). One shared constant so the mode's
# case spelling and the tests cannot drift apart (the same rule
# STUCK_ACTION_VOCABULARY follows).
PATROL_LIVENESS_ACTION_VOCABULARY='none|issue|comment|unknown'

# The alert-health arm's action vocabulary (canary-summary's
# ALERT_FAILURE_ACTION leg, the #1019 family's alert-health member,
# the record half of the #1063 health step's outputs): the arm's two
# measured actions plus the absent binding. "none" is a MEASURED
# clean alert-health window the arm filed nothing about (the step's
# exit 0 path); "unknown" is the absent binding; never the other way
# round. No "skipped" member: the alert-health step has no
# query-then-skip shape (the count query's capture-then-branch read
# writes the status before its fatal exit, so there is no
# skipped-alarm state to record). One shared constant so the mode's
# case spelling and the tests cannot drift apart (the same rule
# STUCK_ACTION_VOCABULARY follows).
ALERT_FAILURE_ACTION_VOCABULARY='none|issue|comment|unknown'

require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "workflow_failure_notify.sh: missing required env var $var_name" >&2
    exit 1
  fi
}

case "$mode" in
  comment-body)
    require WORKFLOW_NAME
    require RUN_ID
    require RUN_URL
    # WORKFLOW_NAME and FAILED_JOBS are escaped (#847): both can carry
    # markdown metacharacters (a workflow `name:` key and an Actions job
    # name permit backticks, pipes, brackets, & and angle brackets), and
    # this body feeds the same auto-filed workflow-failure issues the
    # patrol's #836 fix protects. RUN_ID/RUN_URL come from the API and
    # are inert.
    printf '**Still failing** — `%s` failed again.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf -- '- **Run:** [#%s](%s)\n' "$RUN_ID" "$RUN_URL"
    printf -- '- **Time:** %s\n' "$now"
    if [ -n "${FAILED_JOBS:-}" ]; then
      printf -- '- **Failed jobs:** `%s`\n' "$(md_escape_field "$FAILED_JOBS")"
    fi
    ;;
  issue-body)
    require WORKFLOW_NAME
    require RUN_ID
    require RUN_URL
    require WORKFLOW_FILE
    # Same escaping rule as comment-body (#847); WORKFLOW_FILE comes
    # from the Actions API's run path and is repo-maintained like the
    # other two fields.
    printf '## Workflow Failure\n\n'
    printf 'The **%s** workflow failed.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf '| Detail | Value |\n'
    printf '|--------|-------|\n'
    printf '| **Workflow** | `%s` |\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf '| **Run** | [#%s](%s) |\n' "$RUN_ID" "$RUN_URL"
    printf '| **File** | `%s` |\n' "$(md_escape_field "$WORKFLOW_FILE")"
    printf '| **Time** | %s |\n' "$now"
    if [ -n "${FAILED_JOBS:-}" ]; then
      printf '| **Failed jobs** | `%s` |\n' "$(md_escape_field "$FAILED_JOBS")"
    fi
    printf '\n### Next Steps\n'
    printf '1. Check the [failed run](%s) for error details\n' "$RUN_URL"
    printf '2. Follow the [Scheduled Workflow Failure runbook](https://github.com/kubestellar/homebrew-tap/blob/main/runbooks/scheduled-workflow-failure.md)\n'
    printf '3. Fix the underlying issue\n'
    printf '4. **Do not close** this issue until the workflow passes on `main`\n\n'
    printf -- '---\n'
    printf '*This issue was automatically created by the scheduled workflow failure monitor.*\n'
    ;;
  failed-jobs)
    require REPOSITORY
    require RUN_ID
    # Preserve the contract of the snippet formerly inlined (twice,
    # byte-identically) in scheduled-workflow-failure-issue.yml's
    # `Fetch failed jobs for comment` / `Fetch failed job details` steps:
    # swallow any `gh run view` failure to an empty string so the calling
    # workflow step keeps its exit-0 contract and downstream steps still run.
    #
    # Unlike the snippet it replaced, a `gh` failure is still logged (to
    # this script's own stderr, which the calling workflow step does not
    # redirect) instead of being fully discarded via `2>/dev/null`. Before
    # this, a `gh run view` failure here (auth hiccup, rate limit, API
    # outage) left no trace at all: the comment/issue body would just
    # silently omit the "Failed jobs" row with nothing in the CI log
    # explaining why.
    if ! jobs_output=$(gh run view "$RUN_ID" \
      --repo "$REPOSITORY" \
      --json jobs \
      --jq '[.jobs[] | select(.conclusion == "failure") | .name] | join(", ")' \
      2>&1); then
      echo "workflow_failure_notify.sh: failed-jobs: gh run view failed for repo=$REPOSITORY run=$RUN_ID: ${jobs_output}" >&2
      echo ""
    else
      printf '%s\n' "$jobs_output"
    fi
    ;;
  check-existing-issue)
    require REPOSITORY
    require WORKFLOW_NAME
    # A dead dedup query must read as a dead dedup query, never as
    # "no open issue": the plain command substitution below handed gh's
    # failure (auth hiccup, rate limit, API outage) to the empty-
    # $existing branch — exists=false, exit 0 — in every calling
    # workflow, so the alert workflow and the patrol each filed a
    # duplicate burst tracker for a burst one open tracker was already
    # tracking, and the canary opened a second workflow-failure issue
    # for an alarm it had already filed. The capture-into-variable
    # shape (stderr merged into the captured text on failure, like
    # list-runs, but kept separate on success via a scratch file, like
    # canary-run-count: a successful query that warns on stderr must
    # not pollute the issue_number line) makes the failure fatal here,
    # the same failed-query-is-fatal policy canary-run-count,
    # patrol-canary-run-count, weekly-stale and list-runs already
    # enforce for their queries.
    gh_bin="${GH:-gh}"
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    search_title="Workflow failure: ${WORKFLOW_NAME}"
    export SEARCH_TITLE="$search_title"
    if ! existing="$("$gh_bin" issue list \
      --repo "$REPOSITORY" \
      --state open \
      --label "workflow-failure" \
      --search "in:title \"${search_title}\"" \
      --json number,title \
      --jq '.[] | select(.title == env.SEARCH_TITLE) | .number' \
      2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: check-existing-issue: gh issue list failed for repo=${REPOSITORY} workflow=${WORKFLOW_NAME}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    # gh warned but succeeded: keep the warning visible in the calling
    # workflow's log (stderr passes through untouched by command
    # substitution) while stdout keeps the two-line $GITHUB_OUTPUT
    # contract — a successful-but-warned query cannot corrupt the
    # issue_number line the workflow strips with sed.
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    if [ -n "$existing" ]; then
      printf 'exists=true\n'
      printf 'issue_number=%s\n' "$existing"
    else
      printf 'exists=false\n'
    fi
    ;;
  canary-run-count)
    require REPOSITORY
    require ALERT_FILE
    gh_bin="${GH:-gh}"
    window_hours="${WINDOW_HOURS:-24}"
    # Same capture-into-variable contract as startup_failure_patrol.sh's
    # list-runs (and the opposite swallow policy from failed-jobs above):
    # a failed query is FATAL here, because the workflow's inline
    # `[ "$COUNT" -gt 0 ]` guard treats an empty COUNT as "no runs" and
    # falls into the false-alarm branch (files a workflow-failure issue
    # for a healthy alert workflow) rather than failing the canary job.
    # With the query delegated here, the workflow can key its exit path
    # on this mode's own exit status instead of on an empty variable.
    #
    # Unlike list-runs, gh's stderr is redirected to a scratch file
    # instead of into runs_json: this mode must print a single
    # `run_count=<N>` line on stdout even when gh exits 0 but warns on
    # stderr (rate-limit notices, deprecation warnings). Merging stderr
    # into the captured stdout made runs_json multi-line, so printf
    # emitted `run_count=gh: warning ...` plus a second count line; the
    # workflow's `COUNT=${COUNT#run_count=}` strip then left a
    # multi-line value for the `-gt 0` guard, which bash rejects with
    # "integer expression expected" — landing in the false-alarm branch
    # (a workflow-failure issue for a healthy alert workflow) with the
    # step's exit status lost. Keeping the streams separate also means
    # the diagnostic below shows exactly gh's error text, not the count
    # plus the warning interleaved. The scratch file is removed by the
    # EXIT trap, so no cleanup on the success path is needed.
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    # The count is the Actions API's own server-computed `total_count`
    # for the window, not a count of the runs gh happens to fetch: the
    # endpoint is queried directly (`gh api` on
    # actions/workflows/<file>/runs) with the lookback passed
    # server-side as the `created=<since>..*` range parameter (the same
    # mechanism startup_failure_patrol.sh list-runs uses for its
    # lookback, #846) and `per_page=1`, so one run body crosses the wire
    # while `.total_count` carries the exact in-window total. The first
    # fix for the #846 page-ceiling class here (#899) kept `gh run list
    # --limit 100` and only bounded the page to the window server-side,
    # which made the count `min(runs_in_window, 100)`: on 2026-12-08 the
    # watched workflow's 24h window held 116+ runs and the mode still
    # printed exactly `100` (verified live against this repository),
    # while the runbook and the pending CANARY_SUMMARY record's spec
    # taught that number as the measured window. Counting the fetched
    # page can only ever produce a page count; `total_count` is the
    # window count with no pagination loop and no client-side clock-skew
    # filter to keep in agreement with the server boundary (the window
    # is stated once, in the `created=` parameter).
    since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
    if ! runs_json="$("$gh_bin" api \
      "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&per_page=1" \
      --jq '.total_count' 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: canary-run-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    # gh warned but succeeded: keep the warning visible in the canary
    # job's log (stderr passes through untouched by command
    # substitution) while the stdout contract stays one clean line.
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    printf 'run_count=%s\n' "$runs_json"
    ;;
  canary-body)
    require ALERT_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    printf 'No run of `%s` in the last 24h. It may be disabled (60 days of inactivity), have a broken `workflow_run.workflows` list, or be failing before it starts. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$ALERT_FILE" "$REPOSITORY" "$ALERT_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  alert-failure-count)
    # The HEALTH question the canary's liveness count cannot ask (the
    # alert workflow's own job-level failure mode): canary-run-count
    # is conclusions-free BY DESIGN - the alert's runs are
    # overwhelmingly `skipped` (the if: gate rejects the vast majority
    # of watched completions), so any-conclusion-counts is the only
    # correct liveness query - but that same property is blind to
    # health: an alert workflow stuck failing reads run_count=100 and
    # the canary's record prints status:"pass" while every protection
    # it owes the nine watched workflows is offline. This mode asks
    # the complementary question through the same Actions API: of the
    # alert's runs in the same window, how many concluded `failure`
    # (and `startup_failure`, the mode a workflow_run arm can never
    # fire for). This repository's own history is the evidence the
    # class is live, not theoretical: a 12-run failure burst on
    # 2026-09-15/16 (runs 34932285931..35148794218, all failing at
    # the `Open new issue` step, #447's missing-checkout defect) left
    # ZERO trackers - the alert failed at exactly the step that files
    # the tracker, so nothing was filed, and no detector existed.
    # Verified live 2026-12-16: the alert holds 13 historical
    # failures and 0 in any recent window - the mode lands while the
    # window is clean, before the next instance.
    require REPOSITORY
    require ALERT_FILE
    gh_bin="${GH:-gh}"
    window_hours="${WINDOW_HOURS:-24}"
    # A non-numeric WINDOW_HOURS makes `date -u -d` fail silently, the
    # API answers the empty window with total_count 0, and the mode
    # reports a healthy alert it never checked - the exact false
    # all-clear the failed-query-is-fatal contract exists to prevent
    # (the STUCK_THRESHOLD_HOURS guard, applied here the same way).
    case "$window_hours" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: alert-failure-count: WINDOW_HOURS must be a positive integer (got '${window_hours}')" >&2
        exit 1
        ;;
    esac
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    # Same server-side window, same endpoint, same stderr-separation
    # contract as canary-run-count (the comment block in that arm
    # applies verbatim here); the only differences are the `status=`
    # filter, which the Actions API applies server-side so the count
    # is exact no matter how many green/skipped runs share the window,
    # and the two printed lines. `status=failure` cannot include
    # `startup_failure` (a separate API status value), so a second
    # query covers it; each query keeps its own failed-query-is-fatal
    # policy, and per_page=1 keeps each to one run body while
    # `.total_count` carries the exact count.
    since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
    if ! failure_count="$("$gh_bin" api \
      "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&status=failure&per_page=1" \
      --jq '.total_count' 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: alert-failure-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE} status=failure window=created=${since_iso}..*: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    if ! startup_failure_count="$("$gh_bin" api \
      "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&status=startup_failure&per_page=1" \
      --jq '.total_count' 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: alert-failure-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE} status=startup_failure window=created=${since_iso}..*: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    # An unparsable response must not print as a count: total_count is
    # a JSON number, so anything non-numeric is a corrupt or
    # stub-drifted response and fails loudly rather than reading as a
    # healthy alert (the stuck-queued-count rule).
    case "$failure_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: alert-failure-count: unparsable total_count for repo=${REPOSITORY} workflow=${ALERT_FILE} status=failure (got '${failure_count}')" >&2
        exit 1
        ;;
    esac
    case "$startup_failure_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: alert-failure-count: unparsable total_count for repo=${REPOSITORY} workflow=${ALERT_FILE} status=startup_failure (got '${startup_failure_count}')" >&2
        exit 1
        ;;
    esac
    # Exit 0 whatever the counts: a non-zero failure count is the
    # DETECTED state, and the alarm branch belongs to the calling
    # step (the same polarity the liveness count carries - the mode
    # measures, the step decides). A dead query already exited 1
    # above, so an unmeasured window can never read as a healthy one.
    printf 'failure_count=%s\n' "$failure_count"
    printf 'startup_failure_count=%s\n' "$startup_failure_count"
    ;;
  alert-failure-body)
    # The alarm body for the health mode (the mirror of canary-body's
    # never-runs alarm): the wording a RUNNING-but-FAILING alert
    # needs, never the never-runs modes canary-body names - pointing
    # an operator at a disabled workflow or a broken trigger list
    # when the liveness step counted these runs sends them hunting
    # for a trigger that is provably alive. The job-level failure
    # modes are the ones this repository has lived: a step failing
    # after the gate selected a failing source run (#447's missing
    # checkout, the 12-run Sept 15/16 burst), the dedup query's
    # by-design exit 1, and the `gh issue create` call itself.
    require ALERT_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    require FAILURE_COUNT
    require STARTUP_FAILURE_COUNT
    # SC2153: FAILURE_COUNT/STARTUP_FAILURE_COUNT are the step-supplied
    # env vars the health step exports from the count mode's output
    # lines, not the script-local lowercase failure_count/
    # startup_failure_count.
    # shellcheck disable=SC2153
    printf 'The alert workflow `%s` is RUNNING but FAILING: %s run(s) concluded `failure` and %s `startup_failure` in its own window. The canary counted these runs (the trigger is alive), so do not hunt a disabled workflow or a broken trigger list: the alert ran, its gate selected a failing source run, and its own steps died - check the newest failed run at https://github.com/%s/actions/workflows/%s for the failing step (this repository has lived the missing-checkout shape, #447). Every watched workflow is unalerted while the alert itself fails. See runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$ALERT_FILE" "$FAILURE_COUNT" "$STARTUP_FAILURE_COUNT" "$REPOSITORY" "$ALERT_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  patrol-canary-run-count)
    # Mirror of canary-run-count with the watched file bound to the
    # patrol (#837): every comment there about the false-alarm branch
    # and the single-line contract applies verbatim here — including
    # the exact `total_count` window count canary-run-count reads (see
    # the comment block in that arm for the page-ceiling defect class
    # it closes for good; the patrol itself is a once-a-day workflow,
    # but the mirror must not re-open the class for any watched file
    # whose run rate grows past any page).
    require REPOSITORY
    require PATROL_FILE
    gh_bin="${GH:-gh}"
    window_hours="${WINDOW_HOURS:-24}"
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
    if ! runs_json="$("$gh_bin" api \
      "repos/${REPOSITORY}/actions/workflows/${PATROL_FILE}/runs?created=${since_iso}..*&per_page=1" \
      --jq '.total_count' 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: patrol-canary-run-count: gh api failed for repo=${REPOSITORY} workflow=${PATROL_FILE}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    printf 'run_count=%s\n' "$runs_json"
    ;;
  patrol-canary-body)
    require PATROL_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    printf 'No run of `%s` in the last 24h, so the `pull_request_target` `startup_failure` burst class is unwatched — the patrol is the only detector for it. It may be disabled (60 days of inactivity), have a broken schedule trigger, or never have been dispatched. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$PATROL_FILE" "$REPOSITORY" "$PATROL_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  weekly-stale)
    # Weekly-workflow liveness (the four weekly-cron workflows the
    # workflow_run alert cannot see a non-arrival of): same
    # single-verdict-line and failed-query-is-fatal contracts as
    # canary-run-count/patrol-canary-run-count. Every comment in those
    # arms about the false-alarm branch and the single-line contract
    # applies verbatim here.
    require REPOSITORY
    require WEEKLY_FILE
    gh_bin="${GH:-gh}"
    period_hours="${PERIOD_HOURS:-168}"
    grace_hours="${GRACE_HOURS:-60}"
    limit_hours=$((period_hours + grace_hours))
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    # newest run of ANY event: a push/PR run proves the workflow itself
    # is alive (trigger list resolves, actions execute); what this check
    # catches is the no-runs-at-all state (disabled, renamed away, or
    # the query scoped to a file that no longer exists).
    if ! newest="$("$gh_bin" run list \
      --repo "$REPOSITORY" \
      --workflow "$WEEKLY_FILE" \
      --limit 1 \
      --json createdAt 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: weekly-stale: gh run list failed for repo=${REPOSITORY} workflow=${WEEKLY_FILE}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    created_at="$(printf '%s' "$newest" | sed -n 's/.*"createdAt":"\([^"]*\)".*/\1/p')"
    if [ -z "$created_at" ]; then
      # No run of any event exists: the workflow may have been renamed,
      # disabled with its run history hidden, or the file scope is
      # wrong. All of those need an operator's eyes; never report the
      # absence of evidence as a fresh workflow.
      printf 'verdict=stale  age_hours=unknown  limit_hours=%s  created_at=none\n' "$limit_hours"
      exit 0
    fi
    # Age in whole hours, computed without external date-math tools: the
    # runner's GNU date handles the epoch conversion. createdAt arrives
    # as ISO-8601 UTC with a Z suffix and fractional seconds.
    now_epoch="$(date -u +%s)"
    created_epoch="$(date -u -d "$created_at" +%s 2>/dev/null || echo "")"
    if [ -z "$created_epoch" ]; then
      echo "workflow_failure_notify.sh: weekly-stale: could not parse createdAt=${created_at} for workflow=${WEEKLY_FILE}" >&2
      exit 1
    fi
    age_hours=$(( (now_epoch - created_epoch) / 3600 ))
    if [ "$age_hours" -le "$limit_hours" ]; then
      verdict="fresh"
    else
      verdict="stale"
    fi
    printf 'verdict=%s  age_hours=%s  limit_hours=%s  created_at=%s\n' \
      "$verdict" "$age_hours" "$limit_hours" "$created_at"
    ;;
  weekly-stale-body)
    require WEEKLY_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    require AGE_HOURS
    require LIMIT_HOURS
    # SC2153: AGE_HOURS/LIMIT_HOURS are the step-supplied env vars the
    # workflow passes verbatim from the weekly-stale verdict line, not
    # the script-local lowercase age_hours/limit_hours.
    # shellcheck disable=SC2153
    printf 'No run of `%s` newer than its weekly cadence allows (newest run is %s hours old, limit %s; the scheduled-workflow failure alert fires only on runs that complete, so a workflow that stops triggering produces no events and no signal). It may be disabled (Actions UI, or the 60-day scheduled-workflow inactivity auto-disable), have lost its `schedule:` trigger in a refactor, or been renamed. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$WEEKLY_FILE" "$AGE_HOURS" "$LIMIT_HOURS" "$REPOSITORY" "$WEEKLY_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  file-alarm)
    # The alarm-filing decision half of the detector contract (issue
    # #1084's script half): every detector workflow's alarm branch
    # carries the same `if [ -n "$EXISTING" ]; then gh issue comment
    # ... else gh label create ... gh issue create ... fi` block, 7
    # near-identical inline copies across alert-canary.yml (5),
    # startup-failure-patrol.yml (1) and scheduled-workflow-failure-
    # issue.yml (1), while every other half of the same contract
    # (query, body render, dedup, record) is a tested mode of this
    # script. The write-ahead discipline those blocks hand-copy (the
    # action line must precede the gh call it describes, #1028's rule)
    # is exactly where #1082 fired: the alert-failure step's inline
    # block wrote alert_failure_status on one arm only. This mode puts
    # the shared decision in one place a suite can pin.
    require REPOSITORY
    require WORKFLOW_NAME
    require TITLE
    require BODY
    gh_bin="${GH:-gh}"
    # The dedup half is this script's own check-existing-issue mode
    # (its failed-query-is-fatal policy and its
    # successful-but-warned-query stream separation are the contracts
    # #972/#974 landed; re-invoking the mode keeps one query block,
    # one stderr policy and one dedup suite). Under this script's
    # `set -uo pipefail` the command substitution propagates the
    # mode's exit 1 on a dead query, so a dead dedup query fails this
    # mode with no action line — never falls into the create branch
    # the way the inline blocks' plain capture-then-test shape
    # allowed before that fix.
    existing_output="$(REPOSITORY="$REPOSITORY" WORKFLOW_NAME="$WORKFLOW_NAME" "$repo_root_notify/scripts/workflow_failure_notify.sh" check-existing-issue)" || exit 1
    existing="$(printf '%s\n' "$existing_output" | sed -n 's/^issue_number=//p')"
    if [ -n "$existing" ]; then
      # Write-ahead (#1028's rule, now testable): the action line
      # names what this branch is about to do, so the caller's
      # $GITHUB_OUTPUT write ordering survives into its record even
      # if the gh call below fails (#1019's lesson).
      printf 'action=comment\n'
      printf 'issue_number=%s\n' "$existing"
      "$gh_bin" issue comment "$existing" \
        --repo "$REPOSITORY" \
        --body "$BODY"
    else
      printf 'action=issue\n'
      # The label-ensure half: idempotent (|| true), the shared
      # description and color every inline copy carried. The
      # LABEL_DESCRIPTION override exists for the one arm whose inline
      # copy differed (the stuck arm's "a workflow-failure class the
      # alert gates cannot see"), so re-pointing that site needs no
      # vocabulary change here.
      "$gh_bin" label create workflow-failure \
        --repo "$REPOSITORY" \
        --description "${LABEL_DESCRIPTION:-Automated: scheduled or main-branch workflow failed}" \
        --color d93f0b 2>/dev/null || true
      "$gh_bin" issue create \
        --repo "$REPOSITORY" \
        --title "$TITLE" \
        --label "workflow-failure,kind/bug,lifecycle/frozen" \
        --body "$BODY"
    fi
    ;;
  canary-summary)
    require REPOSITORY
    require ALERT_FILE
    require CANARY_STATUS
    require RUN_COUNT
    # The three other detector windows' legs (#978), each defaulting to
    # the literal "unknown" — never a clean-looking value — when its
    # env is not bound, so an absent measurement cannot read as a
    # measured clean window (the absent-measurement polarity the
    # console #25737 stuck legs landed). The tallies keep :str so
    # "unknown" never parses as a number, matching run_count above.
    patrol_liveness="${PATROL_LIVENESS:-unknown}"
    # The patrol-liveness arm's action leg (the #1019 family's
    # patrol-liveness member): the record must say what the arm DID,
    # not only what it measured. The absent binding is the literal
    # "unknown" - never "none" - the same polarity the stuck arm's
    # action leg carries: a dropped binding must surface as unknown,
    # not read as a measured did-nothing.
    patrol_liveness_action="${PATROL_LIVENESS_ACTION:-unknown}"
    weekly_fresh="${WEEKLY_FRESH:-unknown}"
    weekly_stale="${WEEKLY_STALE:-unknown}"
    weekly_error="${WEEKLY_ERROR:-unknown}"
    # The alert-health window's legs (the #1019 family's alert-health
    # member): the #1063 health step already writes its status, counts
    # and action to $GITHUB_OUTPUT on every exit path, but the summary
    # step binds nothing from it and this mode read no such env - so a
    # canary run that measured a failing alert workflow records no leg
    # for the one window that is the alert layer's own health. Each leg
    # defaults to the literal "unknown" - never a clean-looking value -
    # so an absent binding (today's every-run state until the workflow
    # half lands) can never read as a measured clean window.
    alert_failure_status="${ALERT_FAILURE_STATUS:-unknown}"
    alert_failure_count="${ALERT_FAILURE_COUNT:-unknown}"
    alert_failure_startup_count="${ALERT_FAILURE_STARTUP_COUNT:-unknown}"
    # The alert-health arm's action leg: the record must say what the
    # arm DID, not only what it measured. The absent binding is the
    # literal "unknown" - never "none" - the same polarity every
    # action leg carries.
    alert_failure_action="${ALERT_FAILURE_ACTION:-unknown}"
    stuck_status="${STUCK_STATUS:-unknown}"
    stuck_run_count="${STUCK_RUN_COUNT:-unknown}"
    # The stuck arm's action leg (the console #25766 class): the record
    # must say what the arm DID, not only what it measured. The absent
    # binding is the literal "unknown" - never "none" - the same
    # polarity the measurement legs carry: a dropped binding must
    # surface as unknown, not read as a measured did-nothing.
    stuck_action="${STUCK_ACTION:-unknown}"
    # Vocabulary guards, each mirroring the CANARY_STATUS guard below:
    # an out-of-vocabulary value is a caller bug, and the record must
    # not silently carry it as though it were measured. The guard fires
    # BEFORE the record is emitted so a bad binding cannot produce a
    # plausible-looking line (the require-style fail-fast contract).
    case "$patrol_liveness" in
      success|failure|skipped|cancelled|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: PATROL_LIVENESS '$patrol_liveness' is not in the step-outcome vocabulary (success|failure|skipped|cancelled) or 'unknown'" >&2
        exit 1
        ;;
    esac
    # The patrol-liveness action leg's own vocabulary guard, the same
    # fail-fast contract the stuck and run-wide action legs carry: a
    # typo'd binding exits 1 without printing a record that reads as a
    # run that happened. The case spelling mirrors
    # PATROL_LIVENESS_ACTION_VOCABULARY's members exactly.
    case "$patrol_liveness_action" in
      none|issue|comment|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: PATROL_LIVENESS_ACTION must be one of ${PATROL_LIVENESS_ACTION_VOCABULARY} (got '${patrol_liveness_action}')" >&2
        exit 1
        ;;
    esac
    # The patrol-liveness status/action pair coherence (the same
    # broken-hand-off class the stuck pair checks reject): a measured
    # patrol_liveness pins what the arm's action leg may say, because
    # the workflow will write the action on the exit path its
    # measurement selected - a success outcome only reaches the arm
    # that filed nothing (the step's exit-0 path, so none), a failure
    # outcome always reaches a filing arm (never none: the arm that
    # measured a dead patrol and did nothing about it is the
    # invisible-action shape this leg exists to prevent), and an
    # unknown outcome never reached a filing branch (the step died
    # before any branch ran, so only unknown can describe it). An
    # unknown action keeps every status (the unbound-measurement case
    # the fallback arm delivers), the same one-sided rule the stuck
    # pair checks carry. The skipped/cancelled outcomes keep any
    # action: the step's `if:` gate decided them before any branch ran
    # (a skipped step filed nothing and wrote no action, so its honest
    # leg reads unknown through the absent binding; a cancelled step
    # is the same unmeasured state), which the one-sided rule already
    # covers without pinning a pair no workflow path can produce.
    if [ "$patrol_liveness" = "success" ]; then
      case "$patrol_liveness_action" in
        unknown|none) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a success PATROL_LIVENESS requires PATROL_LIVENESS_ACTION none (got '${patrol_liveness_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$patrol_liveness" = "failure" ]; then
      case "$patrol_liveness_action" in
        unknown|issue|comment) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a failure PATROL_LIVENESS requires a filing PATROL_LIVENESS_ACTION, not none (got '${patrol_liveness_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$patrol_liveness" = "unknown" ] && [ "$patrol_liveness_action" != "unknown" ]; then
      echo "workflow_failure_notify.sh: canary-summary: an unknown PATROL_LIVENESS requires the PATROL_LIVENESS_ACTION literal unknown (got '${patrol_liveness_action}')" >&2
      exit 1
    fi
    for tally_var in WEEKLY_FRESH WEEKLY_STALE WEEKLY_ERROR; do
      tally_value="${!tally_var:-unknown}"
      if [ "$tally_value" != "unknown" ]; then
        case "$tally_value" in
          ''|*[!0-9]*)
            echo "workflow_failure_notify.sh: canary-summary: $tally_var must be a non-negative integer or 'unknown', got '$tally_value'" >&2
            exit 1
            ;;
        esac
      fi
    done
    # The alert-health counts keep the weekly tallies' contract: a
    # measured count is a non-negative integer, an absent one is the
    # literal "unknown", and nothing else may parse as a count (a
    # non-integer binding is a caller bug, refused before any record
    # is emitted).
    for alert_count_var in ALERT_FAILURE_COUNT ALERT_FAILURE_STARTUP_COUNT; do
      alert_count_value="${!alert_count_var:-unknown}"
      if [ "$alert_count_value" != "unknown" ]; then
        case "$alert_count_value" in
          ''|*[!0-9]*)
            echo "workflow_failure_notify.sh: canary-summary: $alert_count_var must be a non-negative integer or 'unknown', got '$alert_count_value'" >&2
            exit 1
            ;;
        esac
      fi
    done
    case "$alert_failure_status" in
      clean|failing|query_error|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS '$alert_failure_status' is not in the alert-health vocabulary (clean|failing|query_error) or 'unknown'" >&2
        exit 1
        ;;
    esac
    # The alert-health action leg's own vocabulary guard, the same
    # fail-fast contract every action leg carries: a typo'd binding
    # exits 1 without printing a record that reads as a run that
    # happened. The case spelling mirrors
    # ALERT_FAILURE_ACTION_VOCABULARY's members exactly.
    case "$alert_failure_action" in
      none|issue|comment|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_ACTION must be one of ${ALERT_FAILURE_ACTION_VOCABULARY} (got '${alert_failure_action}')" >&2
        exit 1
        ;;
    esac
    # The alert-health status/count coherence, the same broken-hand-off
    # class the stuck pair checks reject: a measured clean window has
    # both counts at zero, and a measured failing window has at least
    # one non-zero, because the health step derives its status from the
    # same two counts. A query_error status carries the literal
    # "unknown" counts (the query died before any count existed).
    if [ "$alert_failure_status" = "clean" ]; then
      if [ "$alert_failure_count" != "0" ] || [ "$alert_failure_startup_count" != "0" ]; then
        echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'clean' with ALERT_FAILURE_COUNT '$alert_failure_count'/ALERT_FAILURE_STARTUP_COUNT '$alert_failure_startup_count' (expected 0/0) would emit an incoherent record" >&2
        exit 1
      fi
    fi
    if [ "$alert_failure_status" = "failing" ] && [ "$alert_failure_count" = "0" ] && [ "$alert_failure_startup_count" = "0" ]; then
      echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'failing' with both counts '0' would emit an incoherent record" >&2
      exit 1
    fi
    if [ "$alert_failure_status" = "query_error" ]; then
      if [ "$alert_failure_count" != "unknown" ] || [ "$alert_failure_startup_count" != "unknown" ]; then
        echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'query_error' with counts '$alert_failure_count'/'$alert_failure_startup_count' (expected unknown/unknown) would emit an incoherent record" >&2
        exit 1
      fi
    fi
    # The alert-health status/action pair coherence (the same
    # broken-hand-off class the stuck pair checks reject): a measured
    # alert_failure_status pins what the arm's action leg may say,
    # because the health step writes the action on the exit path its
    # measurement selected - a clean window only reaches the arm that
    # filed nothing (none), a failing window always reaches a filing
    # arm (never none: the arm that measured a failing alert workflow
    # and did nothing about it is the invisible-action shape this leg
    # exists to prevent), and a query_error status never reached a
    # filing branch (the arm died before acting, so only unknown can
    # describe it). An unknown status keeps any action (the
    # unbound-measurement case), the same one-sided rule every pair
    # check carries.
    if [ "$alert_failure_status" = "clean" ]; then
      case "$alert_failure_action" in
        unknown|none) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a clean ALERT_FAILURE_STATUS requires ALERT_FAILURE_ACTION none (got '${alert_failure_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$alert_failure_status" = "failing" ]; then
      case "$alert_failure_action" in
        unknown|issue|comment) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a failing ALERT_FAILURE_STATUS requires a filing ALERT_FAILURE_ACTION, not none (got '${alert_failure_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$alert_failure_status" = "query_error" ] && [ "$alert_failure_action" != "unknown" ]; then
      echo "workflow_failure_notify.sh: canary-summary: a query_error ALERT_FAILURE_STATUS requires the ALERT_FAILURE_ACTION literal unknown (got '${alert_failure_action}')" >&2
      exit 1
    fi
    case "$stuck_status" in
      clean|stuck|query_error|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS '$stuck_status' is not in the stuck vocabulary (clean|stuck|query_error) or 'unknown'" >&2
        exit 1
        ;;
    esac
    # The stuck action leg's own vocabulary guard, the same fail-fast
    # contract: a typo'd binding exits 1 without printing a record that
    # reads as a run that happened. The case spelling mirrors
    # STUCK_ACTION_VOCABULARY's members exactly.
    case "$stuck_action" in
      none|issue|comment|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: STUCK_ACTION must be one of ${STUCK_ACTION_VOCABULARY} (got '${stuck_action}')" >&2
        exit 1
        ;;
    esac
    if [ "$stuck_status" = "clean" ] && [ "$stuck_run_count" != "0" ]; then
      echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS 'clean' with STUCK_RUN_COUNT '$stuck_run_count' (expected 0) would emit an incoherent record" >&2
      exit 1
    fi
    if [ "$stuck_status" = "stuck" ] && [ "$stuck_run_count" = "0" ]; then
      echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS 'stuck' with STUCK_RUN_COUNT '0' would emit an incoherent record" >&2
      exit 1
    fi
    # The status/action pair coherence (the same broken-hand-off class
    # the status/count cross-checks above reject): a measured
    # stuck_status pins what the arm's action leg may say, because the
    # workflow writes stuck_action on the exit path its measurement
    # selected - a clean window only reaches the arm that filed nothing
    # (none), a stuck window always reaches a filing arm (never none:
    # the arm that measured a stuck window and did nothing about it is
    # the invisible-action shape this leg exists to prevent), and a
    # query_error status never reached a filing branch (the arm died
    # before acting, so only unknown can describe it). An unknown
    # status keeps any action (the unbound-measurement case the
    # fallback arms deliver), the same one-sided rule the count checks
    # carry.
    if [ "$stuck_status" = "clean" ]; then
      case "$stuck_action" in
        unknown|none) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a clean STUCK_STATUS requires STUCK_ACTION none (got '${stuck_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$stuck_status" = "stuck" ]; then
      case "$stuck_action" in
        unknown|issue|comment) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a stuck STUCK_STATUS requires a filing STUCK_ACTION, not none (got '${stuck_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$stuck_status" = "query_error" ] && [ "$stuck_action" != "unknown" ]; then
      echo "workflow_failure_notify.sh: canary-summary: a query_error STUCK_STATUS requires the STUCK_ACTION literal unknown (got '${stuck_action}')" >&2
      exit 1
    fi
    # The run-wide action leg's own vocabulary guard (issue #1028, the
    # #1019 remainder): the same fail-fast contract the stuck_action
    # guard carries - a typo'd binding exits 1 without printing a
    # record that reads as a run that happened. The case spelling
    # mirrors CANARY_ACTION_VOCABULARY's members exactly. The leg has
    # one member more than the stuck vocabulary: "skipped", the
    # alarm-steps-skipped-after-query-error state the mode's contract
    # has documented since #839.
    canary_action="${CANARY_ACTION:-unknown}"
    case "$canary_action" in
      none|issue|comment|skipped|unknown) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: CANARY_ACTION must be one of ${CANARY_ACTION_VOCABULARY} (got '${canary_action}')" >&2
        exit 1
        ;;
    esac
    # The run-wide status/action pair coherence (the same broken-hand-off
    # class the stuck pair checks above reject): a measured CANARY_STATUS
    # pins what the run-wide action leg may say, because the workflow
    # will write the action on the exit path its alert-liveness window
    # selected - a pass window only reaches the arm that filed nothing
    # (none, or skipped when a dead query skipped the alarm branches), a
    # stale window always reaches a filing arm (never none: a canary
    # that measured a dead alert workflow and did nothing about it is
    # the invisible-action shape), and a query_error status never
    # reached a filing branch. An unknown action keeps every status
    # (today's every-run state: the workflow binds no CANARY_ACTION
    # yet, and the absent binding is not a measured did-nothing), the
    # same one-sided rule the stuck pair checks carry - so the guard is
    # safe to land ahead of the workflow half that will bind the env.
    if [ "$CANARY_STATUS" = "pass" ]; then
      case "$canary_action" in
        unknown|none|skipped) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a pass CANARY_STATUS requires CANARY_ACTION none or skipped (got '${canary_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$CANARY_STATUS" = "stale" ]; then
      case "$canary_action" in
        unknown|issue|comment) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a stale CANARY_STATUS requires a filing CANARY_ACTION, not none (got '${canary_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$CANARY_STATUS" = "query_error" ]; then
      case "$canary_action" in
        unknown|none|skipped) ;;
        *)
          echo "workflow_failure_notify.sh: canary-summary: a query_error CANARY_STATUS requires CANARY_ACTION none, skipped or unknown (got '${canary_action}')" >&2
          exit 1
          ;;
      esac
    fi
    # run_count keeps its caller-given form: 0 for a stale window, N for
    # a healthy one, or the literal "unknown" after a failed query.
    # Forcing every value through :str keeps "unknown" from being read
    # as a clean zero by anything parsing the record numerically, and
    # keeps a numeric count textual so 0-vs-unknown stays
    # distinguishable in the fixed key order below — the same rule
    # patrol-summary's RUN_COUNT carries (startup_failure_patrol.sh).
    emit_ci_summary CANARY_SUMMARY \
      status:str="${CANARY_STATUS}" \
      run_count:str="${RUN_COUNT}" \
      patrol_liveness:str="${patrol_liveness}" \
      patrol_liveness_action:str="${patrol_liveness_action}" \
      weekly_fresh:str="${weekly_fresh}" \
      weekly_stale:str="${weekly_stale}" \
      weekly_error:str="${weekly_error}" \
      alert_failure_status:str="${alert_failure_status}" \
      alert_failure_count:str="${alert_failure_count}" \
      alert_failure_startup_count:str="${alert_failure_startup_count}" \
      alert_failure_action:str="${alert_failure_action}" \
      stuck_status:str="${stuck_status}" \
      stuck_run_count:str="${stuck_run_count}" \
      stuck_action:str="${stuck_action}" \
      window_hours="${WINDOW_HOURS:-24}" \
      action:str="${CANARY_ACTION:-unknown}"
    # A query_error (or an unexpected status value) must not read as a
    # passing canary: the record is emitted first (so the failure is
    # still grep-able), then the exit status carries it to the job
    # conclusion for an if: always() step. The same rule extends to the
    # new legs' dead-query arms (#978): a weekly dead query
    # (WEEKLY_ERROR non-zero) or a stuck query_error reds the record's
    # step even though their own steps already red, because an
    # if: always() summary step must not wash a sibling step's red out.
    # A DETECTED state (a stale weekly verdict, a stuck count) stays an
    # info-level incident marker that exits 0 — the alarm belongs to
    # the step that filed it, the same polarity a detected burst and
    # the canary's own "stale" carry.
    exit_code=0
    if [ "$CANARY_STATUS" != "pass" ] && [ "$CANARY_STATUS" != "stale" ]; then
      exit_code=1
    fi
    if [ "$weekly_error" != "unknown" ] && [ "$weekly_error" != "0" ]; then
      exit_code=1
    fi
    if [ "$alert_failure_status" = "query_error" ]; then
      exit_code=1
    fi
    if [ "$stuck_status" = "query_error" ]; then
      exit_code=1
    fi
    exit "$exit_code"
    ;;
  *)
    echo "workflow_failure_notify.sh: unknown mode '$mode' (expected comment-body|issue-body|failed-jobs|check-existing-issue|canary-run-count|canary-body|alert-failure-count|alert-failure-body|canary-summary|patrol-canary-run-count|patrol-canary-body|weekly-stale|weekly-stale-body|file-alarm)" >&2
    exit 1
    ;;
esac
