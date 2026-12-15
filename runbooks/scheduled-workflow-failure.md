# Scheduled Workflow Failure Runbook

**Repository:** `kubestellar/homebrew-tap`
**Applies to:** `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, `actionlint`, `Startup Failure Patrol`, `Alert Workflow Canary`, and the [`pull_request_target` `startup_failure` burst class](#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows)

---

## When to Use This Runbook

Use this runbook when you are assigned, or notice, an auto-filed issue
titled `Workflow failure: <workflow name>` and labeled `workflow-failure`.
These issues are created by
[`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
(applied in #441; extended to `actionlint` in
[#551](https://github.com/kubestellar/homebrew-tap/pull/551)) whenever:

- A scheduled (`cron`) or manually (`workflow_dispatch`) triggered run of
  `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Stale Issues`,
  `actionlint`, `Startup Failure Patrol`, or `Alert Workflow Canary`
  fails, or
- `Homebrew CI` or `Validate Formulae` fails on `main`.

This closes the alert gap described in [`docs/slo.md`](../docs/slo.md#slos-service-level-objectives):
previously these scheduled/`main` runs could fail silently, with detection
depending on someone noticing a red check.

The alert workflow itself is monitored by
[`alert-canary.yml`](../.github/workflows/alert-canary.yml) (daily): if
`scheduled-workflow-failure-issue.yml` has no run in the last 24h, it files
`Workflow failure: Open Issue on Scheduled Workflow Failure`. Check whether the
workflow was disabled (60 days of inactivity) or its trigger list was broken.

A red run of the alert workflow, the patrol, or the canary whose
`Check for existing open issue` step log says `gh issue list failed` is
the **dead dedup query** mode: the dedup step's query itself failed
(rate limit, API outage, expired token), and the step fails the job
instead of reporting `exists=false`. A dedup query that fails and reads
as "no open issue" would have the workflow file a
*duplicate* tracker/issue for something an open issue was already
tracking, so the failed-query-is-fatal policy is deliberate — the same
rule the canary's run-count query follows. Nothing was filed by that
run; re-run the workflow (or wait for its next trigger) once the `gh`
failure clears, and check whether the burst/failure it was about to
dedup onto is still open before assuming it needs re-filing.
`scripts/test_alert_canary_dedup_read_doc_drift.py` pins this contract
to the canary's actual read shape (a plain capture of the mode's
output, then the `issue_number=` strip), in both directions.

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

Every canary run leaves a `CANARY_SUMMARY:` record in the
`Emit canary CI-observability summary` step's log, and the record
carries all four detector windows the run measured (issue
[#978](https://github.com/kubestellar/homebrew-tap/issues/978)):
`status`/`run_count` (the alert-liveness window),
`patrol_liveness`, the weekly tallies
(`weekly_fresh`/`weekly_stale`/`weekly_error`) and the stuck legs
(`stuck_status`/`stuck_run_count`), each leg `unknown` when its
measurement is not bound — never a clean-looking value, so an absent
leg reads as unmeasured, not as measured-clean. Reading the record
when triaging a red canary run: `weekly_error` non-zero or
`stuck_status: query_error` is a dead query on that leg (the record's
step re-surfaces it so an `if: always()` summary cannot wash a
sibling step's red out); `weekly_stale` non-zero or
`stuck_status: stuck` on a green job is the canary working — the
tracker the detected step filed is the alarm. **The summary step binds
all six legs** (the workflow half of #978: the weekly step writes its
`$GITHUB_OUTPUT` tally, the stuck step captures `status=`/`count=`
before its alarm branch, and the summary step's `env:` binds
`WEEKLY_*`/`STUCK_*`/`PATROL_LIVENESS` from those step ids), so a leg
reading `unknown` means its step genuinely did not run in that
invocation — visible, not silent.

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
(before `exit 0`), `stuck_action=comment` before the alarm branch's
comment on the existing tracker, `stuck_action=issue` before its
new-issue branch — and the summary step's `env:` binds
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
measured-pass exit (before `exit 0`), `action=comment` before the
alarm branch's comment on the existing tracker, `action=issue` before
its new-issue branch — and the summary step's `env:` binds
`CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}`,
so every wired canary run carries the arm's measured action in the one
grep-able record line.** The dead-query arm writes no action (only
`unknown` describes a query that died before any branch ran), which
keeps the leg at its honest `action:"unknown"` default — never a false
`none`. `CANARY_ACTION_WIRED` sits at `True` in
`scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`,
flipped in the same change that landed the wiring, so the drift suite
and this paragraph cannot disagree about the state.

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
allows). The
`weekly-stale` / `weekly-stale-body` modes of
`scripts/workflow_failure_notify.sh` (regression-tested in
`scripts/test_workflow_failure_notify_weekly_stale.sh`) are the tested
half the canary step calls: one `verdict=fresh|stale` line per
weekly workflow, a failed query fatal, a workflow with no runs at all
reported stale with `age_hours=unknown` — never fresh.

## Immediate Triage

1. Open the linked run from the auto-filed issue and read the failing step's
   logs.
2. Classify the failure:
   - **Infrastructure/transient** (runner outage, network timeout, upstream
     rate limit) — re-run the workflow (`gh run rerun <run-id> --repo
     kubestellar/homebrew-tap`) and comment the outcome on the issue.
   - **Known recurring signature** — check the
     [Known Recurring Failure Signatures](#known-recurring-failure-signatures)
     table below before investigating from scratch.
   - **Real regression** (formula syntax/structure break, dependency scan
     finding, drift check failure) — proceed to step 3.
3. For `Homebrew CI` / `Validate Formulae` failures on `main`, treat as a
   candidate incident per [`docs/slo.md`](../docs/slo.md) and follow the
   [Formula Rollback Runbook](formula-rollback.md) if user installs are
   affected.
4. For `CodeQL Analysis` / `OpenSSF Scorecard` failures, distinguish a scan
   *execution* failure (the job itself errored — fix the workflow/config)
   from a scan *finding* (a security alert was reported — triage under
   normal vulnerability handling, not this runbook).
5. For `Fuzzing` failures, check whether a recent `Formula/**` change or an
   unrelated shared-script change (e.g. to `scripts/validate_formulae.py`)
   caused the regression, then fix and re-run.
6. For `Stale Issues` failures, this is an infra/permissions/reusable-workflow
   break in the stale-triage automation itself (see
   [#365](https://github.com/kubestellar/homebrew-tap/issues/365)), not a
   formula or code regression — issues/PRs due for stale-marking or
   auto-closing per policy simply won't be, with no other signal until this
   alert fires. Fix the workflow/permissions issue and re-run.
7. For `actionlint` failures, this signals a floating-tag pin drift or a
   shellcheck regression in a workflow file with no matching
   `.github/workflows/**`/`scripts/**.sh` push or PR diff — fix the
   underlying lint finding or re-pin the action and re-run.
8. For a `workflow job-timeout gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job of
   `actionlint`, which runs `scripts/check_workflow_timeouts.py`): one or
   more normal jobs were added or edited without a `timeout-minutes:` cap,
   so they would run on GitHub's 360-minute default when they hang (the
   gap tracked in
   [#806](https://github.com/kubestellar/homebrew-tap/issues/806)). Add
   `timeout-minutes:` to each listed job: `5` matches every other short
   job in this tap (`actionlint.yml`, `alert-canary.yml`,
   `pr-verifier.yml`, `scheduled-workflow-failure-issue.yml`); match the
   job's real budget for longer ones (`brew-ci.yml`'s matrix job uses 30,
   `validate-formulae.yml`'s main job 10). A job whose body is a
   `uses:` call to a reusable workflow cannot take the key: cap it in
   the reusable workflow itself (`kubestellar/infra` for this tap), as
   the banner's guidance line says.
9. For a `workflow action-pin gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job of
   `actionlint`, which runs `scripts/check_workflow_action_pins.py`): an
   action is pinned to two different commit SHAs across this
   repository's workflows. One of the two is a typo (the class that made
   the patrol itself fail `startup_failure` with an un-actionable
   `Unable to resolve action` error before its first step,
   [#842](https://github.com/kubestellar/homebrew-tap/issues/842)) or an
   unreconciled version mix. Re-pin every occurrence to the same SHA and
   keep the `# vX.Y.Z` version comment in sync, as the banner's guidance
   line says.
10. For a `workflow push-concurrency gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job of
   `actionlint`, which runs `scripts/check_workflow_concurrency.py`): a
   workflow triggered by `push` has no top-level `concurrency:` group,
   or declares one without `cancel-in-progress: true`, so a burst of
   pushes (goreleaserbot's per-formula commits, merge trains) runs
   duplicate analyses on heads a later commit supersedes — the waste
   the gate closed for `scorecard.yml` (the last bare one; #403, #626
   and 366ac8d5 covered the siblings). Give the listed workflow the
   same group its siblings carry:
   `concurrency: { group: "${{ github.workflow }}-${{ github.ref }}", cancel-in-progress: true }`.
   Scope is `push` only: a `pull_request`-triggered workflow keyed on
   `github.ref` sees one ref per PR branch, where a cancel-in-progress
   group buys nothing (do not add one there to quiet the gate — the
   gate does not flag `pull_request`-only workflows), as the banner's
   guidance line says.
11. For a `workflow PR-filter parity gate: FAIL` banner (the gate mode
   `scripts/check_workflow_paths.py --pr-filter-parity`, run by the
   `workflow-paths` job of `actionlint`, wired in
   [#883](https://github.com/kubestellar/homebrew-tap/pull/883) per
   the spec folded into
   [#869](https://github.com/kubestellar/homebrew-tap/issues/869),
   now closed as complete): one
   workflow's `detect-changes` dorny paths-filter list and its
   `on.push.paths` list disagree, meaning the two copies of the same
   PR-relevance list that gate the main job for `pull_request` and
   `push` events respectively. The banner names each side's extra
   entries. Copy the missing entry to the list that lacks it (the
   lists are meant to be identical; do not re-derive them). The drift
   class is the #731 shape: a PR touching only a brew-relevant helper
   skipped `brew audit + install smoke test` on its own PR.
   Once the step lands, this paragraph's where-it-runs clause must be
   dropped in the same PR
   (`scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`
   pins both directions).
12. For a `contributing-count-drift:` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job
   of `actionlint`, which runs
   `scripts/check_contributing_count_drift.py`): CONTRIBUTING.md's
   local-gates suite counts no longer equal the suites themselves, so
   a PR landed (or a `CONTRIBUTING.md`-only push was made) that added
   or removed tests without carrying the count in the same change —
   the class that fired as #969 (676 claimed vs 732 actual, two days
   stale) and as the #995 merge race on this gate's first day wired
   into the job (#970 and #991 merged one minute apart, each green at
   its own head, only the combined `main` drifted). The banner names
   both numbers ("CONTRIBUTING.md says N, the suite holds M") and the
   file the sentence lives in. Write the suite's number, not the
   doc's: run `scripts/unittest_summary.sh` and
   `bash scripts/run_shell_tests.sh` (or read the failing banner's
   "the suite holds M" value) and put that integer into the
   local-gates comment with a refreshed as-of date, in the same PR
   that adds or removes a suite. Do not change the gate to make a
   count pass — the count is the fact, the gate only reports it
   (both directions fail: a doc that overstates and one that
   understates). The gate is source-driven; the derivation for each
   count lives in the gate script itself.
13. For a `workflow mode-env gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job
   of `actionlint`, which runs
   `scripts/check_workflow_mode_env.py`): a workflow step invokes a
   mode of `scripts/workflow_failure_notify.sh` or
   `scripts/startup_failure_patrol.sh` whose `require` list names an
   env var the step neither binds in its `env:` block nor exports in
   its run block, and that is not in the runner's default env, so the
   mode refuses at run time ("missing required env var") on the
   branch that reaches it — the class that fired as #982 (the
   canary-summary step's credential-less re-query, found only by a
   reddened scheduled run) and #983 (`WEEKLY_FILE` set by a shell
   loop but never exported). The banner names the step, the mode and
   the missing var. Add the binding to the step's `env:` block (or
   export the var before the invocation), as the banner's guidance
   line says — do not delete the `require` from the mode to quiet the
   gate. Vars the GitHub Actions runner sets on every step
   (`GITHUB_SERVER_URL`, `GITHUB_RUN_ID`, ...) never report: the
   gate's `RUNNER_DEFAULT_ENV` set counts them as always supplied,
   the correction review made on this gate's first cut when it
   flagged the canary's two liveness steps for exactly those vars.

14. For a `workflow download-digest gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job
   of `actionlint`, which runs
   `scripts/check_workflow_download_digests.py`): a workflow step
   fetches a release asset or installer script at run time and
   executes it with no digest verification in the same step — the
   class #527 filed and #528 half-fixed by pinning the installer URL
   (the deferred digest half is what this gate now catches), accepted
   as a standing check by #1009's ruling. The banner names the step
   and the fetch kind. Pin the artifact's digest from the release's
   own checksums file and verify it in the same step before use —
   `echo "${TOOL_SHA256}  tool.tar.gz" | sha256sum -c -` — the same
   immutable-digest discipline this repository applies to actions,
   pip wheels and kcov. A version bump must re-derive the digest from
   the new release's checksums file (the digest is version-specific).
   Do not delete the fetch to quiet the gate; do not verify in a later
   step (the artifact is already on disk, and in the `curl | tar`
   shape already executed, before a later check runs).
15. For a `workflow step-output gate: FAIL` banner from
   `scripts/check_workflow_step_outputs.py` (the step-output gate,
   [issue #1034](https://github.com/kubestellar/homebrew-tap/issues/1034)):
   a workflow step reads a `steps.<id>.outputs.<key>` expression whose
   key no step of that workflow writes to `$GITHUB_OUTPUT` (or whose
   id no step declares). GitHub Actions renders such a read as the
   empty string with no error, so an `|| 'default'` fallback silently
   converts the dead hand-off into a plausible-looking value — the
   live instance was `alert-canary.yml`'s `RUN_COUNT` binding, whose
   `steps.alert-liveness.outputs.run_count` read rendered empty
   on every canary run since the #971 wiring until #1034's fix wrote
   the count ahead of the measured-pass exit (the binding's
   `|| 'unknown'` fired in the step env while the record's count came
   only from the step's own re-query, which the fix also dropped). The
   banner names the reading
   step, the id and the missing key. Add the write to the producing
   step's run block — `echo "key=..." >> "$GITHUB_OUTPUT"` — ahead of
   the exit or `gh` call it must survive, and give the step an `id:`
   key if it lacks one; do not delete the read to quiet the gate (the
   read is the hand-off the record depends on; the write is the half
   that is missing). The gate runs in `actionlint.yml`'s
   `workflow-paths` job (the "Check step-output reads resolve to real
   writes" step, after the mode-env step), so the red arrives as a
   `path filters cover invoked files` check failure; its real-repo
   test also runs through the daily `validate-formulae` unittest
   discovery, and a local run —
   `python3 scripts/check_workflow_step_outputs.py` — reproduces the
   same banner.
16. For a `mode-arm lockstep: FAIL` banner from
   `scripts/check_mode_arm_lockstep.py` (the mode-arm lockstep gate,
   [issue #1042](https://github.com/kubestellar/homebrew-tap/issues/1042)):
   a dispatch script's unknown-mode error string and its
   `case "$mode"` arm set differ — either a mode arm whose name is
   missing from the `*)` arm's expected list (a caller passing it
   gets `unknown mode` for a mode that exists), or a name the error
   string carries for an arm the dispatch no longer has (stale). The
   banner names the script and the mode. Add the new arm's name to
   the `*)` arm's expected list (or remove the stale name), as the
   banner's guidance says — do not delete the arm to quiet the gate.
   This gate runs in `actionlint.yml`'s `workflow-paths` job (the
   step named "Check dispatch mode arms match the error strings",
   beside the mode-env and step-output gates), so the banner
   reddens that job on the PR that breaks the lockstep; its
   real-repo test also runs in the daily `validate-formulae`
   unittest discovery, and a local run —
   `python3 scripts/check_mode_arm_lockstep.py` — reproduces the
   same banner.

## Known Recurring Failure Signatures

These `Homebrew CI` failures have a confirmed root cause and a known outcome —
check here before re-investigating from scratch.

| Signature | Root cause | Expected outcome |
|-----------|------------|-------------------|
| `brew audit --strict` fails on exactly one formula with `` Stable: `version X.Y.Z` is redundant with version scanned from URL `` (no other finding) | `goreleaserbot`'s formula-bump commits always emit an explicit `version "X.Y.Z"` line. Homebrew's `redundant_version` strict-audit rule flags this whenever the tag is a plain semver (a stable release, e.g. `v0.9.15`) because the version is then also inferable from the download URL. It does **not** fire for nightly tags (e.g. `v0.9.15-nightly.20260920`), whose suffix isn't trivially URL-inferable — so this is specific to stable-version bump commits, confirmed recurring at [#426](https://github.com/kubestellar/homebrew-tap/issues/426) (`kc-agent` v0.3.41, 2026-09-13) and [#511](https://github.com/kubestellar/homebrew-tap/issues/511) (`kubestellar-deploy`, v0.9.15, 2026-09-20). | `brew audit --strict` is a lint, not an install check — `brew install`/`brew upgrade` are unaffected. In every observed case, main went green again within minutes once the next commit (usually a same-day nightly bump) superseded the flagged stable-version commit. **Confirm `main`'s current `Homebrew CI` run is green before closing** the auto-filed issue as resolved-by-supersession; do not treat it as a live incident once confirmed. The permanent fix (accepting a *sole* `redundant_version` finding as non-fatal in `scripts/brew_audit_all.sh`) landed in [#515](https://github.com/kubestellar/homebrew-tap/pull/515) (merged 2026-09-20) — the script now logs it as an `::warning::` and continues. If this signature re-appears on `main` after that date, look for a *regression* in the tolerance (e.g. an extra problem line alongside the redundant-version one, which is designed to still fail), not for an unfiled fix. |
| `Validate Formulae` → `unit tests + drift check` fails only `test_formula_test_block_readonly_invariants...test_test_block_chains_at_least_two_readonly_system_calls` for `kubestellar-deploy` and/or `kubestellar-ops` with `test do body has 1 read-only ... invocations, want at least 2` | Historically, `goreleaserbot`'s nightly formula-bump commits regenerated the whole `.rb` from a `brews[].test` template in [kubestellar-mcp `.goreleaser.yaml`](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) that only emitted `system bin/"<tool>", "version"`, wiping every in-tap re-add of the second `--help` call ([#532](https://github.com/kubestellar/homebrew-tap/pull/532), [#556](https://github.com/kubestellar/homebrew-tap/pull/556), [#564](https://github.com/kubestellar/homebrew-tap/pull/564), [#572](https://github.com/kubestellar/homebrew-tap/issues/572)). The upstream template was fixed in [kubestellar-mcp#1003](https://github.com/kubestellar/kubestellar-mcp/pull/1003) (merged 2026-09-26): the `brews[].test` block for both `kubestellar-ops` and `kubestellar-deploy` now chains `system bin/"<tool>", "version"` **and** `system bin/"<tool>", "--help"`. | Since the upstream fix, a fresh recurrence of this exact signature on `main` means the `brews[].test` block in `.goreleaser.yaml` regressed (either call dropped, or `goreleaserbot` is pushing from a pre-1003 branch) — verify [`.goreleaser.yaml`'s `brews:` section](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) still chains both calls before re-adding `--help` in the tap as a temporary patch, and do **not** weaken the invariant in `scripts/test_formula_test_block_readonly_invariants.py`. |

## Incident class: correlated `startup_failure` bursts on `pull_request_target` workflows

**Covered since the startup-failure patrol landed**
([`.github/workflows/startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml),
the scheduled Actions-API patrol response step 4 below proposes): a daily
cron run queries the Actions API for `startup_failure` runs over a
26-hour lookback window and files a deduplicated `workflow-failure`
issue. Before the patrol, this class was **not covered by any alert**:
`scheduled-workflow-failure-issue.yml`'s job gate is
`conclusion == 'failure'` only, and its watch list contains none of the four
`pull_request_target`-triggered workflows (`pr-verifier.yml`, `greetings.yml`,
`ai-fix.yml`, `copilot-automation.yml`). A run that GitHub rejects before
creating any job concludes `startup_failure`, not `failure`, so even adding
the names to the watch list alone would not fire the alert.

### Observed instance (2026-12-04)

On 2026-12-04 at 06:43:51-06:43:54 UTC, all four `pull_request_target`
workflows failed `startup_failure` on the same PR event
([PR #807](https://github.com/kubestellar/homebrew-tap/pull/807), branch
`ci-maintainer/workflow-timeout-gate`, head `9edf96d`), followed by a fifth
run at 06:51:25Z (`PR Verifier` again, on the same head SHA — no new commit):

| Run | Workflow | Created | Event |
|-----|----------|---------|-------|
| [47283594037](https://github.com/kubestellar/homebrew-tap/actions/runs/47283594037) | PR Verifier | 06:43:51Z | `pull_request_target` |
| [47283595861](https://github.com/kubestellar/homebrew-tap/actions/runs/47283595861) | AI Fix with Copilot | 06:43:52Z | `pull_request_target` |
| [47283597546](https://github.com/kubestellar/homebrew-tap/actions/runs/47283597546) | Copilot PR Automation | 06:43:53Z | `pull_request_target` |
| [47283598837](https://github.com/kubestellar/homebrew-tap/actions/runs/47283598837) | Greetings | 06:43:54Z | `pull_request_target` |
| [47284591516](https://github.com/kubestellar/homebrew-tap/actions/runs/47284591516) | PR Verifier | 06:51:25Z | `pull_request_target` |

Signature (verified on every run): zero jobs
(`GET .../runs/<id>/jobs` returns `total_count: 0`), zero check runs for the
affected workflows, and 404 on the run-logs endpoint — a run rejected at
startup/parse time, not a step-level failure. In the same minute, every
`pull_request`-triggered workflow on the identical head SHA `9edf96d`
succeeded (`Homebrew CI`, `Validate Formulae`, `actionlint`,
`CodeQL Analysis`; `Copilot DCO` skipped by its guard), and PR #807's status
check rollup stayed green throughout.

#### The day did not stop there (recurrence record)

Those five runs were the first hour of an **all-day outage**, not the whole
event. Every `pull_request_target` run in this repository on 2026-12-04
failed `startup_failure` — **22 of 22 runs, zero successes** — across five
branches (06:43:51Z through at least 12:44:26Z, the last run observed while
writing this record):

| Branch (PR) | Runs | Window (UTC) |
|-------------|------|--------------|
| `ci-maintainer/workflow-timeout-gate` (#807) | 6 | 06:43:51-09:02:10 |
| `ops/pr-target-startup-failure-runbook` (#809) | 4 | 08:31:13-08:31:16 |
| `telemetry/actionlint-summary-workflow-paths` (#811) | 4 | 11:20:52-11:20:55 |
| `scanner/fix-806-timeouts` | 4 | 11:49:33-11:49:36 |
| `quality/gate-ratchet-membership` | 4 | 12:44:23-12:44:26 |

The 12:44Z recurrence on `quality/gate-ratchet-membership` carries the same
verified signature (run 47337042421: zero jobs, logs 404) while every
`pull_request`-triggered workflow on the same head SHA at the same second
stayed green (`Homebrew CI`, `Validate Formulae`, `actionlint`, `CodeQL
Analysis` all `success`; `Copilot DCO` skipped by its guard) — so the burst
was still active **after** runbook PR #809 itself was opened, reviewed and
merged mid-burst (09:17:33Z), and after PR #811 merged at 12:04:01Z. The
greeting and Copilot conveniences did not run on a single PR event in this
repository all day, including on the PRs that fixed the very documentation
of the outage.

#### The burst recurred, and the patrol caught it (2026-12-06 recurrence record)

The 2026-12-04 class recurred. The patrol - dead for its first day (the
#842 pin failure, fixed 2026-12-05 12:48:51Z by PR #843) - completed its
**first successful run ever** on 2026-12-06 at 08:19:11 UTC (schedule
run [47627256495](https://github.com/kubestellar/homebrew-tap/actions/runs/47627256495)),
and that run did its job: it filed
[#867](https://github.com/kubestellar/homebrew-tap/issues/867) listing
**112 in-class runs across 17 branches** in its 26-hour window (cross-validated
against the Actions API: 96 + 16 runs between 2026-12-05T06:19:11Z and
2026-12-06T08:19:11Z, zero successes). This is the patrol's first live
detection, the event its test suite has been modelling.

The classification was re-derived per the ladder above, not inherited:

- **Same signature**: zero jobs (`GET .../runs/<id>/jobs` returns
  `total_count: 0`), 404 on the run-logs endpoint, on every sampled run
  (47618608089, 47608634716, 47602467974, all 2026-12-06).
- **Still sibling-correlated**: every `kubestellar/*` sibling was still
  failing `pull_request_target` runs `startup_failure` into the morning
  of 2026-12-06 (`console-marketplace` at 06:53:08Z, `docs` at 07:27:53Z,
  `kubestellar-mcp` at 07:02:08Z, `console-kb` at 07:10:15Z, `console` at
  08:27:44Z), so the external condition on GitHub's privileged dispatch
  path outlived the patrol's entire dead day.
- **Still not repo-local**: the four workflow files are unchanged since
  `bf2132a` (2026-11-10, #789) and the affected heads touch only
  `scripts/` (e.g. `f81cce8`, the `architect/pr-filter-parity-866` head,
  touches `scripts/check_workflow_paths.py` and its test only).

The response ladder's step 2 (no workflow churn) applies unchanged.

**The dispatch rule was violated a second time, and the cost is
measured.** PR #843's fix landed 2026-12-05 12:48:51Z; no
`workflow_dispatch` run followed; the patrol's next execution was the
following day's cron, not a `workflow_dispatch`, so the burst ran another
~19.5 hours with no detector: **65 in-class runs** in this repository
between 2026-12-05T13:18:58Z and 2026-12-06T06:34:42Z stayed invisible
to the only alert layer for the class, exactly the cost the Closing the
Loop dispatch rule (landed in #854, 2026-12-05 22:23Z, *after* the fix it
retrofits) exists to prevent. The rule's first live test was failed by
the process that landed the fix, one day after the rule landed. When the
next patrol fix merges, run
`gh workflow run startup-failure-patrol.yml --repo kubestellar/homebrew-tap`
- the record above is what waiting for the cron costs.

#### The burst's second day, and the patrol's second firing (2026-12-07 record)

The burst ran into a second day the patrol covered, and the patrol filed it:
run [47779961955](https://github.com/kubestellar/homebrew-tap/actions/runs/47779961955)
(2026-12-07 08:24 UTC, `success`) found **92 in-window runs
across 17 branches** (26-hour lookback, i.e. from 2026-12-06 ~06:24 UTC) and, finding
no open burst tracker (the Dec-6 one, #867, had been closed completed at
06:11:38Z after its window's runs ended), auto-filed
[#890](https://github.com/kubestellar/homebrew-tap/issues/890) as a fresh
tracker. Per day inside the window: 51 on 2026-12-06, 41 on 2026-12-07
through the 07:50:59Z event (the four dependabot bumps of that morning -
`codeql-action`, `ruby/setup-ruby`, `Homebrew/actions/setup-homebrew`, and
the `coverage` pip bump - each contributed a four-workflow set, PR #888's
branch among them). Per workflow: PR Verifier 32, Copilot PR Automation 28,
Greetings 16, AI Fix with Copilot 16. Still zero `pull_request_target`
successes in this repository since 2026-11-30, and the four workflow files
remain unchanged since `bf2132a` (2026-11-10).

This firing is the patrol working as designed on its second live burst day:
detecting, deduplicating on the stable title, and filing with the full
per-run table when no open tracker exists (the same one-tracker-per-burst
shape the Dec-6 firing demonstrated by commenting instead). The
classification is unchanged (external, sibling-correlated - the same window
produced `startup_failure` runs in every sibling `kubestellar/*`
repository, e.g. `kubestellar-mcp` at 09:42Z and `console` at 09:07Z),
so the response ladder's step 2 applies: no workflow churn. From this
firing forward #890 is the running count record for the class in this
repository; its dated patrol comments (or the clean-window all-clear the
Closing the Loop section describes) are the tracker's continuation.

#### The burst's third day, and the patrol's third firing (2026-12-08 record)

The burst ran into a third consecutive day the patrol covered, and the
patrol filed it again: run
[48018710200](https://github.com/kubestellar/homebrew-tap/actions/runs/48018710200)
(2026-12-08 08:21 UTC, `success`, `PATROL_SUMMARY:
{"status":"burst","run_count":"66","lookback_hours":26,"action":"issue"}`)
found **66 in-window runs across 15 branches** (26-hour lookback, i.e.
from 2026-12-07 ~06:21 UTC; re-derived from the Actions API: 42 on
2026-12-07 through the 16:28:58Z event, 24 on 2026-12-08 through the
04:54:17Z event - the four dependabot bumps of Dec-7 morning, PR #893's
record branch and the `scanner/fix-884`,
`quality/fix-env-i-coverage-blind-spot` and
`telemetry/patrol-list-runs-exact-count` branches among the 15). Per
workflow: PR Verifier 20, Copilot PR Automation 16, Greetings 15, AI
Fix with Copilot 15. Still zero `pull_request_target` successes in
this repository since 2026-11-30T07:49:54Z (the newest success on
record), and the four workflow files remain unchanged since `bf2132a`
(2026-11-10).

The reason this firing *filed* rather than commented is the second
premature close the Closing the Loop section's audit records, and it is
worth reading as the exact cost the closing-keyword ban predicts: the
Dec-7 tracker
[#890](https://github.com/kubestellar/homebrew-tap/issues/890) was
closed at 2026-12-07T11:23:15Z by the merge of the *record* PR
[#893](https://github.com/kubestellar/homebrew-tap/pull/893) (its body
carried `Closes #890`) with in-class runs still appearing in this
repository hours later (through 16:28:58Z) and the burst verifiably
live in every sibling; `scripts/check_burst_tracker_closes.py --audit`
flags it as a contract violation (closed with no clean-window all-clear
comment on its timeline), the same verdict it returns for #867. The
consequence landed on this firing: with no open tracker to comment on,
the patrol's dedup arm could not attach the Dec-8 window to the Dec-7
timeline, so the count record forked into a third issue,
[#906](https://github.com/kubestellar/homebrew-tap/issues/906), and the
per-day continuity (Dec-6 #867 → Dec-7 #890 → Dec-8 #906) now lives
only in this runbook's dated subsections.

The classification is re-derived per the ladder, not inherited: same
signature on the newest window run
([47990080047](https://github.com/kubestellar/homebrew-tap/actions/runs/47990080047),
PR Verifier, 04:54:17Z: zero jobs from the runs/jobs API), and
sibling-correlated across all five siblings in the same window
(`kubestellar-mcp` at 08:21:35Z, `console-marketplace` at 08:20:08Z,
`docs` at 07:57:20Z, `console-kb` at 07:16:26Z, `console` at
07:42:17Z). At 2026-12-08 ~18:00Z the burst was still 100% in-class
org-wide - every `pull_request_target` run of the day in all six
repositories concluded `startup_failure` (this repository 32 through
12:06:10Z, `console` 517 through 17:57:13Z, `console-kb` 63, `docs` 71,
`console-marketplace` 77, `kubestellar-mcp` 58) with zero successes -
while `pull_request`-triggered workflows in the same repositories
succeeded on the same heads. The response ladder's step 2 applies: no
workflow churn. From this firing forward #906 carried the count record
for the class in this repository; its dated patrol comments (and the
clean-window all-clear the Closing the Loop section describes) were
the tracker's continuation until the burst ended 2026-12-09 (see the
fifth-day record below).

#### The burst's fourth day, and the patrol's first comment-continuation (2026-12-09 record)

The burst ran into a fourth consecutive day the patrol covered, and
this time the patrol *commented* instead of filing: run
[48260730204](https://github.com/kubestellar/homebrew-tap/actions/runs/48260730204)
(2026-12-09 08:25:41 UTC, `schedule`, `success`, `PATROL_SUMMARY:
{"status":"burst","run_count":"64","lookback_hours":26,"action":"comment"}`)
found **64 in-window runs across 12 branches** (26-hour lookback, i.e.
from 2026-12-08 ~06:25 UTC; re-derived from the Actions API: 39 on
2026-12-08 through the 18:43:34Z event, 25 on 2026-12-09 through the
07:42:26Z event; the record branches `ops/record-dec8-patrol-third-firing-906`
and `ops/patrol-liveness-canary-wiring`, `scanner/fix-913`, the
`ci/fix-test-lib-sigpipe` SIGPIPE fix and the
`telemetry/dedup-dead-query-fatal` fix among the 12). Per workflow:
PR Verifier 24, Copilot PR Automation 20, Greetings 10, AI Fix with
Copilot 10. Still zero `pull_request_target` successes in this
repository since 2026-11-30T07:49:54Z (the newest success on record),
and the four workflow files remain unchanged since `bf2132a`
(2026-11-10).

The reason this firing *commented* is the other half of the dedup
design working as intended for the first time on this burst, and it is
worth recording as the positive control for the reopen rule the prior
day's record could only state: the Dec-8 tracker
[#906](https://github.com/kubestellar/homebrew-tap/issues/906) had
been closed at 2026-12-08T19:00:43Z by the merge of record PR
[#909](https://github.com/kubestellar/homebrew-tap/pull/909) (its body
carried `Fixes #906` while its own prose said the tracker stays open
until the patrol posts its clean-window all-clear - the third
premature close, and the same self-contradictory-body shape as
#893's), and it was reopened bare at 2026-12-09T04:31:44Z on live
evidence (11 in-class runs after the close, newest 02:27:37Z). Because
the reopen held, the patrol's dedup step found the open tracker (`Found
existing issue #906`, run log 08:25:50Z), commented the Dec-9 window
on its timeline
([7545037669](https://github.com/kubestellar/homebrew-tap/issues/906#issuecomment-7545037669),
08:25:51Z) and set `action: comment` - so for the first time in this
burst the count record *continued* on one timeline instead of forking
into a fifth issue (#867 → #890 → #906 → a fifth). Every prior firing
filed fresh because its predecessor tracker had been closed while the
burst was live; this firing is what the same patrol looks like when
nobody closes the tracker.

The classification is re-derived per the ladder, not inherited: same
signature on the newest window run
([48254268894](https://github.com/kubestellar/homebrew-tap/actions/runs/48254268894),
PR Verifier, 07:42:26Z: zero jobs from the runs/jobs API), and
sibling-correlated across all five siblings in the same window
(`console` through 09:01:07Z, `console-marketplace` through
09:05:19Z, `docs` through 08:35:12Z, `console-kb` through 06:16:39Z,
`kubestellar-mcp` through 07:38:05Z, all 2026-12-09; zero
`pull_request_target` successes anywhere in the org since
2026-12-02T06:02:28Z, the newest sibling success on record). The
response ladder's step 2 applies: no workflow churn. #906 carried the
count record for the class in this repository until the burst ended
2026-12-09; this dated patrol comment was the continuation the Dec-8
record promised, and the close condition was met not by a keyword
close or an observed clean window but by the root-cause remedy the
fifth-day record below describes.

#### The burst's fifth day, and its end by remedy (2026-12-09 record)

The burst ended on 2026-12-09 the way no day in this chain had ended:
by root-cause fix, not by the window drifting clean. The repository
owner applied a narrowly scoped repository Actions policy again
allowing the `pull_request_target` event (policy **28097**, applied
~15:38 UTC) after the org-wide condition documented above had run six
days. The boundary is verifiable from the Actions API:

- The **first run past the event gate** is
  [48338942930](https://github.com/kubestellar/homebrew-tap/actions/runs/48338942930)
  (Copilot PR Automation, 2026-12-09T15:38:49Z, `pull_request_target`,
  started and completed as `skipped`-as-designed rather than failing
  `startup_failure` with zero jobs).
- The **first `success`** on the privileged path is
  [48351494657](https://github.com/kubestellar/homebrew-tap/actions/runs/48351494657)
  (PR Verifier, 16:38:00Z, `pull_request_target`, `success` on the
  branch that landed #927).
- The **last in-class run** overall is
  [48329667662](https://github.com/kubestellar/homebrew-tap/actions/runs/48329667662)
  (PR Verifier, 14:54:44Z); Dec 9 produced 43 in-class runs in this
  repository (01:01:07Z through 14:54:44Z), the fifth consecutive
  100% day. Verified 2026-12-09 ~20:50Z: 7 post-policy
  `pull_request_target` runs (15:38:49Z through 19:25:47Z) across 3
  branches with zero `startup_failure`.

The owner then closed the burst tracker
[#906](https://github.com/kubestellar/homebrew-tap/issues/906) at
2026-12-09T15:40:12Z (direct close, actor recorded on the issue's
timeline) with that fix as the evidence. That close is legitimate under
the Closing the Loop rule "fix the underlying cause and confirm the
workflow passes" - the remedy is confirmed by the runs above - but it
is not the clean-window form the recorded close contract describes:
**no clean window was ever observed while the tracker was open**,
because the remedy ended the burst before any patrol window could come
back clean (the 2026-12-10 08:13 UTC patrol is the first run whose
window could report one). The close audit
(`scripts/check_burst_tracker_closes.py --audit`) therefore reported
`#906 closed 2026-12-09T15:40:12Z: VIOLATION - closed ... with no
clean-window all-clear comment on its timeline`, and that line was
**expected**: it recorded this deliberate, evidence-backed non-standard
close, not a defect to chase or a tracker to reopen. The audit has
since learned to read that ruling from the evidence itself (the
`OK - owner-ruling close` form the second record below documents), so
this close now reports as compliant with the ruling named; the ruling
does not weaken the audit - a future close with neither a remedy nor an
all-clear comment is still a violation.

The record is finalized, not rotated: no successor tracker is open, and
the next patrol filing is expected, not a regression. The 2026-12-10
08:13 UTC patrol run still sees a burst window (the 26-hour lookback
reaches back to 06:13 Dec 9, past the 14:54:44Z last in-class run), so
with #906 closed its dedup step finds no open tracker and **files a
fifth tracker for the burst's tail** - the count record for the runs
after the fourth firing's window, not a duplicate to delete. A
responder keeps that fresh tracker open until the **2026-12-11 08:13
UTC patrol** (the first slot whose lookback edge, 06:13 Dec 10, falls
past the last in-class run) posts the clean-window all-clear, then
closes it on that comment as the normal contract requires.

#### The predicted fifth tracker arrived, and the audit step ran five minutes behind #938 (2026-12-10 record)

The closing prediction above came true on schedule, and this record is
its receipt. The Dec-10 patrol slot ran at 2026-12-10T08:26:11 UTC
(run
[48504581852](https://github.com/kubestellar/homebrew-tap/actions/runs/48504581852),
`schedule`, `success`) with `PATROL_SUMMARY:
{"status":"burst","run_count":"22","lookback_hours":26,"action":"issue"}`:
**22 in-window in-class runs across 5 branches** (26-hour lookback,
edge 2026-12-09T06:26Z; re-derived from the Actions API with
`status=startup_failure&event=pull_request_target` and
`created=2026-12-09T06:26:00Z..2026-12-10T08:26:11Z`, total_count
22). Per
branch: `ops/canary-red-run-watch-gap` 8 (through the 14:54:44Z PR
Verifier the fifth-day record already names as the last in-class
run), `ci/fork-gate-contributing-docs` 4,
`ops/record-dec9-patrol-fourth-firing-906` 4,
`scanner/fix-921-comment-page-guard` 4, `scanner/fix-906-audit-wiring`
2; per workflow: PR Verifier 8, Copilot PR Automation 6, Greetings 4,
AI Fix with Copilot 4. Every one of the 22 is pre-recovery tail - the
newest is the 14:54:44Z run, the exact boundary the fifth-day record
fixed - and zero post-policy runs appear in the window. The dedup step
found no open tracker (#906 closed 2026-12-09T15:40:12Z), so the
`Open new issue` step filed
[#945](https://github.com/kubestellar/homebrew-tap/issues/945) at
08:26:22Z with the patrol's label set (`workflow-failure`,
`kind/bug`, `lifecycle/frozen`): the fifth tracker in the
#867 → #890 → #906 → #945 line, and the first filed for a burst tail
rather than a live burst - the exact filing the fifth-day record said
was "expected, not a regression".

The inversion held through the patrol moment, and the count is
re-derivable: 52 `pull_request_target` runs from the first post-policy
start ([48338942930](https://github.com/kubestellar/homebrew-tap/actions/runs/48338942930),
15:38:49Z Dec 9, itself the first of the 52 on `fix/issue-858`)
through the patrol run's own creation (08:26:30Z Dec
10) - 27 `success`, 25 `skipped`, **zero** `startup_failure` - across
10 branches (`arch/three-list-drift-gate`,
`ci/fork-merge-gap-docs-943`, `fix/issue-858`,
`ops/canary-red-run-watch-gap`,
`ops/concurrency-gate-triage-entry-935`, `ops/finalize-906-record`,
`outreach/readme-community-parity-928`,
`quality/drift-gate-pr-surface-claim-939`, `scanner/fix-932`,
`telemetry/audit-reopened-closes-937`; the same `created=` range
query reproduces the count). The 22 runs the patrol reported are
therefore entirely the pre-recovery tail the window still held; the
post-policy half of the same window is clean, which is why this
filing is the count record for a tail, not evidence of a sixth burst
day. The scanner lane's sibling-corroboration comments on #945
(09:04Z and 09:05Z, zero in-class runs org-wide since 15:00Z Dec 9)
carry the org-wide version of this fact.

One fact in that run's log needs its cause recorded or it will read
as a regression: the `Audit closed burst trackers` step printed the
**pre-#938 verdict form** - `3 closed tracker(s), 3 contract
violation(s)` - while the audit on current `main` prints `3
tracker(s), 6 close(s), 6 contract violation(s)`. The cause is a
checkout-time race, not a script change: the patrol checks out `main`
at run start, and run 48504581852 checked out head `4d108cb` at
08:26:12Z, five minutes before #938 (the widened per-close-event
audit that judges reopened trackers, merged 08:31:43Z) and #944
(08:31:24Z) landed. The old form judged one verdict per tracker from
the closed listing, so #906's 2026-12-08 keyword close went unjudged
in that run's output. The **2026-12-11 08:13 UTC slot is the first
patrol run that executes the widened audit**; a log diff between the
Dec-10 and Dec-11 runs that shows the count jump from 3 closes to 6
is this race, not a defect in `check_burst_tracker_closes.py`.

The responder guidance that record carried - keep #945 open until
the **2026-12-11 08:13 UTC patrol** posts the clean-window all-clear
on its timeline - was the correct reading of the close contract at
the time it was written (commit `ef8cf64`, 14:24:29Z). It is kept
below in full as the record of what the sixth-day responder was
told, but it no longer binds: the repository owner overruled it, and
the record after this one documents that ruling. (Order of events,
since the timestamps alone mislead: the guidance was *committed* at
14:24:29Z but only reached `main` when PR #950 merged at 14:36:41Z,
about 100 seconds *after* the owner's 14:35:01Z close - the close is
recorded here as overruling the guidance as written, not as beating
it to `main`.)

> Keep-#945-open guidance (superseded 2026-12-10T14:35:01Z, see the
> next record): keep #945 open until the **2026-12-11 08:13 UTC
> patrol** (lookback edge 2026-12-10T06:13Z, past the 14:54:44Z
> Dec-9 last in-class run) posts the clean-window all-clear on its
> timeline, then close it on that comment as the normal contract
> requires - a human or the verify-close lane closes it, never the
> patrol and never a PR keyword. Anything that shuts it before that
> all-clear lands is a contract violation the audit will report; the
> reopen rule applies.

#### The owner closed the fifth tracker as detector replay (2026-12-10 second record)

At 2026-12-10T14:35:01Z the repository owner closed #945 directly
(state reason `not planned`), eleven minutes after the sixth-day
record above was committed (`ef8cf64`, 14:24:29Z) and before any
clean-window all-clear existed. The record reached `main` only with
PR #950's merge at 14:36:41Z, roughly 100 seconds after this close,
so the ordering to carry is: the guidance was written first, the
owner's close came eleven minutes after it was written, and the
record documenting both landed on `main` after the close. The
closing comment (14:34:59Z) rules the tracker's
filing **detector replay, not a live incident**: the root cause - the
per-repo repository Actions policies that re-allow the
`pull_request_target` event after GitHub's default policy blocked it
(this repository's is policy 28097, applied 2026-12-09 ~15:38 UTC) -
was already fixed; current `pull_request_target` runs conclude
`success` or `skipped` with no `startup_failure`; and the patrol's
26-hour lookback still reaches pre-policy runs, which is why it
re-filed at all. The same owner closed the sibling burst trackers
org-wide within the same minute (`console#25661` 14:34:50Z,
`console-marketplace#1276` 14:34:52Z, `console-kb#4143` 14:34:55Z,
`docs#7882` 14:34:57Z; `kubestellar-mcp#1502` was reopened and
remains open), so the ruling is repo-family-wide, not tap-local.

This is the second deliberate, evidence-backed non-standard close in
the tracker line (after #906's root-cause close on 2026-12-09): the
close audit's `#945 closed 2026-12-10T14:35:01Z: VIOLATION` line was
**expected** for the same reason #906's was - it recorded a close that
deliberately did not take the clean-window form, with the owner's
evidence in the closing comment, not a defect to chase. The audit now
recognizes that evidence itself and reports both closes as `OK -
owner-ruling close` instead (the `#906/#945` shape): a close whose
tracker timeline carries a comment authored by the repository owner
(`author_association` `OWNER`/`MEMBER`, the API field the audit's
comment read already fetches - #906's evidence is the owner's
15:40:09Z `Fixed:` comment, #945's the 14:34:59Z closing comment one
second before the close) reads as a compliant close with the ruling
named in its reason, so the owner's recorded rulings no longer need a
runbook reader to reinterpret a VIOLATION line. A future close with
neither an owner ruling nor an all-clear comment is still
a violation - bot and outside comments never carry the ruling
association, so an agent lane cannot self-grant it.

Two consequences a responder must know:

- **The promised 2026-12-11 clean-window artifact cannot land.** The
  patrol's `Comment resolution on existing issue for a clean window`
  step is gated on a dedup issue being *open*
  (`steps.check.outputs.exists == 'true'`); with every tracker in the
  #867 → #890 → #906 → #945 line closed, a clean Dec-11 window
  comments on nothing. Do not wait for an all-clear comment that the
  workflow structurally cannot post on a closed line.
- **A patrol re-file on 2026-12-11 or later is expected tail, not a
  new burst.** The 26-hour lookback reaches pre-policy runs until the
  slot whose window edge passes 2026-12-09T14:54:44Z; the sixth-day
  record already classified the Dec-10 filing as pre-recovery tail.
  Triage a fresh filing per the owner's ruling: verify the policy is
  still in place and current `pull_request_target` runs are healthy,
  then close it as a duplicate of the resolved root cause with that
  evidence - not as a new burst cycle waiting for its own all-clear.

The owner's closing comment names a detector follow-up - "ignore runs
older than the policy's activation and dedupe against an existing
open burst issue per repo" - and says it "is tracked separately". No
open tracker for it existed in any of the six kubestellar repositories
as of 2026-12-10 ~15:00Z (checked each); this record notes the gap so
the next reader knows the follow-up was named but not yet tracked.

#### The detector follow-up landed: the policy-activation cutoff (2026-12-11 record)

The first half of the owner's named follow-up - "ignore runs older
than the policy's activation" - is now implemented in this
repository's patrol copy:
`scripts/startup_failure_patrol.sh list-runs` resolves a **burst
cutoff** and drops every run created before it, in the same order
every sibling ported from the canonical console fix
(kubestellar/console#25668, merged 2026-12-10T15:18:39Z; this
repository's port follows kubestellar-mcp#1553 and
console-marketplace#1284, which landed the same class for their shell
copies):

1. **Policy activation (primary):** the earliest `created_at` among
   active policies that allow `pull_request_target`, read from
   `repos/<owner>/<repo>/actions/policies` and each policy's detail.
   Earliest, not latest, so a later enabling policy cannot push the
   cutoff past genuine post-activation failures.
2. **`POLICY_CUTOFF` env (fallback 1):** an ISO-8601 instant. A
   malformed value exits 1 instead of widening the window - reading it
   as "no cutoff" would re-open the re-filing bug, the same refusal
   contract a malformed `LOOKBACK_HOURS` would break. Epoch 0
   (1970-01-01) legitimately disables the cutoff, so emptiness (not
   smallness) is the refusal condition.
3. **The recorded activation instant `2026-12-09T15:27:20Z`**
   (fallback 2): the earliest activation instant recorded for the
   fleet's policies (this repository's own policy 28097 went on at
   ~15:38 UTC, inside the same window), so a token that cannot read
   the policies endpoint still cannot re-file settled history.

The policies endpoint is not readable by the repository token the
patrol runs with (a 403 is the expected live shape), so the fallback
is **loud on stderr, never silent**: a silent fallback would hide a
token-permission change that quietly pins the cutoff to the built-in
default. The cutoff is resolved before the pagination walk and applied
in the client-side filter loop alongside the lookback check. Because
every burst step in the workflow is gated on `run_count != '0'`, a
window holding only pre-policy runs now reads as clean, which resolves
a tracker instead of re-filing a settled burst - the exact live shape
of the #945 re-filing (22 pre-recovery-tail runs, the newest the
14:54:44Z Dec-9 run, against a policy created ~15:38 UTC).

The second half of the owner's named follow-up - dedupe against an
existing open burst issue per repo - was already in place (the patrol's
`Check for existing open issue` step); what its absence cost on
Dec-10 was the clean-window/comment distinction, not the dedup.

The regression checks live in
`scripts/test_startup_failure_patrol.sh` (the drop-pre-policy /
keep-post-policy split, the all-pre-policy clean window, the
disallowing-policy no-cutoff arm, the 403 fallback and the
recorded-default arm, and the malformed-override refusal), and the
record chain's drift pins in
`scripts/test_patrol_first_run_recurrence_doc_drift.py` hold this
record the same way they hold the Dec-6 through Dec-10 chain.

### Why it is not a local defect

- The four workflow files are byte-identical between the failing head
  `9edf96d` and `main`: PR #807 touches only `scripts/`, and the last commit
  touching any of the four files is `bf2132a` (2026-11-10, #789), with green
  `pull_request_target` runs on 2026-11-30 and earlier the same day the burst
  was absent (this repository had **zero** `startup_failure` runs between
  2026-11-30 and 06:43:51Z on 2026-12-04).
- `greetings.yml`, `ai-fix.yml` and `copilot-automation.yml` call
  `kubestellar/infra` reusable workflows pinned to immutable SHA `220beeeb`;
  that commit still resolves and still contains all three `reusable-*.yml`
  files with `workflow_call:` triggers (verified 2026-12-04). `pr-verifier.yml`
  calls no reusable workflow at all (self-contained since #463), and it failed
  identically — which rules out any shared-pin theory by itself.
- The burst was **same-minute correlated across sibling repositories**:
  `kubestellar/console` was failing `Hold Issue Guard` and `Bug Fix Forensics`
  at 06:44:29-06:45:17Z and again at 06:51:17-06:52:16Z (bracketing both
  homebrew-tap bursts to the minute), and the same class was hitting
  `kubestellar/docs` (from 02:54:37Z, still recurring at 08:16:42Z),
  `kubestellar/console-marketplace` (04:12:39Z), `kubestellar/kubestellar-mcp`
  and `kubestellar/console-kb` through 07:43Z — including self-contained
  workflows with no `kubestellar/infra` pin in every one of them.
- The correlation held **all day at a 100% failure rate in every checked
  sibling**: as of 2026-12-04 12:49Z, every `pull_request_target` run of the
  day in `console` (100), `console-kb` (100), `console-marketplace` (32),
  `docs` (77) and `kubestellar-mcp` (62) concluded `startup_failure`, with
  zero successes, and fresh failures were still appearing (mcp at 12:46:05Z,
  homebrew-tap at 12:44:26Z). The last successful `pull_request_target` run
  org-wide predates the event by more than a day (`docs` 2026-12-01T23:07:23Z,
  `console-kb` 2026-12-02T06:02:28Z, `console` 2026-12-02T05:08:02Z,
  `console-marketplace` 2026-12-01T06:28:15Z, `kubestellar-mcp`
  2026-12-01T00:50:46Z).
- Conclusion: a transient external condition on GitHub's privileged
  (`pull_request_target`) dispatch path, not a repository regression. The
  repo-local `startup_failure` classes this tap has hit before (the broken
  reusable-workflow reference fixed in #463, the inlined-greetings failure
  fixed in #160) were *permanent* (every run until fixed) and *repo-unique*
  (no sibling showed the same signature at the same time).

### Detecting it manually

```bash
gh api "repos/kubestellar/homebrew-tap/actions/runs?status=startup_failure&per_page=50" \
  --jq '.workflow_runs[] | [.id, .name, .event, .created_at, .head_branch] | @tsv'
```

Corroborate against siblings before assuming a repo-local cause (any sibling
failing the same way in the same window indicates the external/transient
class; on 2026-12-04 every other `kubestellar/*` repo that runs
`pull_request_target` workflows was hit in the same window):

```bash
for repo in console console-kb console-marketplace docs kubestellar-mcp; do
  gh api "repos/kubestellar/$repo/actions/runs?status=startup_failure&per_page=50" \
    --jq '.workflow_runs[] | select(.event=="pull_request_target") |
          [.name, .created_at] | @tsv' | sed "s/^/$repo /"
done
```

### Impact assessment

- **Merge safety: none.** Both required status checks (`brew-ci gate`,
  `unit tests + drift check`, per
  [`.github/branch-protection-policy.md`](../.github/branch-protection-policy.md))
  run on the `pull_request` event and were green on the affected head SHA. No
  merge-gating check depends on a `pull_request_target` workflow; `PR
  Verifier`'s `Verify PR Title` check is advisory (not in the required
  contexts list).
- **What is actually lost during a burst:** the PR-title lint convenience, the
  greeting comment on new PRs, and the Copilot PR-automation/ai-fix
  conveniences. All re-run on the next matching PR event after the transient
  condition clears; a missed `Verify PR Title` check can be reproduced
  locally with `PR_TITLE='<title>' scripts/verify_pr_title.sh` and is enforced
  again on the next push to the PR branch.

### Response

1. Verify the burst signature (zero jobs, zero check runs, 404 logs) with the
   command above, and check siblings for the same-window correlation.
2. Do **not** change any `.github/workflows/` file in response to a burst
   correlated across sibling repositories: the byte-identical-file evidence
   above means there is nothing repo-local to fix, and repin/reguard churn
   adds real risk against a transient. The repo-local `startup_failure`
   classes this tap has hit before (#160, #463) were permanent and
   repo-unique; duration alone does not change the classification — the
   2026-12-04 window ran over six hours in this repository and more than ten
   org-wide before this record was written, with no repository change
   clearing it anywhere. Duration does, however, change the *escalation*
   decision (see step 4).
3. Watch the next `pull_request`/`pull_request_target` events on a new PR in
   this repo. If the same workflow names fail `startup_failure` on a *later,
   different* PR while `pull_request`-triggered workflows stay green, **and
   siblings are clean at that time**, escalate as repo-local and re-triage
   from the #160/#463 playbook (check that every `uses:` pin resolves and the
   caller file parses). The sibling check is the discriminator:
   same-window correlation across repos means external; a repo failing alone
   means repo-local. Note that on 2026-12-04 the "later, different PR" half
   of this test was true all day (five branches, six hours) while the
   "siblings are clean" half was false in every sibling — which is why the
   burst stayed classified external; the sibling check is the discriminator,
   not the recurrence count.
4. If bursts recur at a rate that materially delays PR processing (e.g. the
   PR-title check never running on new PRs), file an issue proposing a
   `startup_failure` arm for `scheduled-workflow-failure-issue.yml` — the
   watch list would also need the `pull_request_target` workflow names
   added, and both edits live under `.github/workflows/`, which this lane's
   token cannot push; a maintainer or a workflows-capable lane must land
   them. **The 2026-12-04 event crossed this criterion** (a full day at a
   100% failure rate across the org: the PR-title check, greetings and both
   Copilot conveniences ran on zero PR events), so a detection proposal is
   warranted for that day's class even though the response in step 2 (no
   workflow churn) remains correct. Be aware of the constraint proven in
   [kubestellar/console-kb#3980](https://github.com/kubestellar/console-kb/issues/3980):
   a `workflow_run`-triggered arm cannot observe a source run that
   concluded `startup_failure` — GitHub does not start the downstream run
   for such a source — so a watch-list-plus-arm edit cannot work; the only
   viable detector is a scheduled Actions-API patrol (a `cron` workflow
   querying `gh api .../actions/runs?status=startup_failure` over a lookback
   window and filing a deduplicated issue), which also lives under
   `.github/workflows/` and needs the same permissions to land. **The patrol
   has landed:** [`startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml)
   runs daily (08:13 UTC), queries `startup_failure` runs over a 26-hour
   lookback, and its query, window filter and issue body are
   regression-tested in `scripts/startup_failure_patrol.sh` (see
   `scripts/test_startup_failure_patrol.sh`). The response in step 2 (no
   workflow churn during a sibling-correlated burst) remains correct; the
   patrol detects, a human still classifies using the ladder above.

## Closing the Loop

- Fix the underlying cause and confirm the workflow passes on `main` (or via
  `workflow_dispatch`).
- **Do not close** the auto-filed issue until that passing run is confirmed —
  the workflow does not auto-close issues; a maintainer must close it once
  green.
- **For a burst-tracking issue (`pull_request_target startup_failure
  burst`), the all-clear is delivered, not inferred.** The close condition —
  "the burst clears and a patrol window reports a clean pass" — used to have
  no detector for its second half: every patrol step was skipped on a clean
  window, so the issue waited forever for an all-clear the patrol never
  posted. The patrol now posts that all-clear itself: when a window comes
  back clean *and* a dedup issue is still open, its
  `Comment resolution on existing issue for a clean window` step comments on
  the issue (body rendered by the regression-tested
  `startup_failure_patrol.sh clean-window-body` mode) naming the clean
  window and this section's close condition. The patrol still does not
  close the issue — a maintainer (or the verify-close lane) closes it with
  that comment as the evidence, so ending an incident stays a human act. If
  the burst recurs, the patrol comments or re-files within its next
  26-hour window.
- **Never put a closing keyword (`Fixes`/`Closes`/`Resolves`) for the
  auto-filed issue in ANY PR's body or commits - fix, record, or docs.**
  GitHub applies the keyword the moment the PR merges into the default
  branch, which closes the issue with no green run at all — the rule above
  is then violated by automation before any human can apply it. That is
  not hypothetical: PR
  [#843](https://github.com/kubestellar/homebrew-tap/pull/843) closed
  `Workflow failure: Startup Failure Patrol` (#842) with `Fixes #842` two
  seconds after merging and two seconds *before* the `actionlint` push run
  validating the fix's own new gate had started, while the patrol itself had
  produced zero successful runs ever. Reference the issue (`Refs #<n>`)
  instead and close it manually once the passing run exists (the
  half-fix-closes-the-tracker pattern this rule guards against is the same
  one the 2026-01-29 clobber postmortem records under What Went Poorly).
- **The 2026-12-07 morning widened that rule's scope: all three close kinds
  violated the burst-tracker contract while the burst was verifiably
  live.** A *fix* PR's keyword (#879's `Fixes #867`, whose own body said
  "the issue stays open until a real clean window delivers the
  all-clear") closed #867 at 02:07:14Z - the keyword outran the PR's
  stated intent at merge time, and the rule it violated landed in that
  same PR. A *record* PR's keyword (#893's `Closes #890`, documenting the
  patrol's second firing) closed #890 at 11:23:15Z with 83 in-class runs
  already in the window and the newest four minutes old; a record PR
  changes no code, so its keyword closes the tracker with no run of
  anything to justify it. And a direct close with no all-clear comment
  closed #867 again at 06:11:38Z, minutes after a reopen comment had
  documented 82 in-window runs. The cost is structural, not cosmetic:
  every premature close of an open tracker forces the patrol to file a
  *fresh* issue rather than comment on the existing one (#867 closed
  06:11:38Z, re-filed as #890 at 08:24:03Z by the same patrol), and the
  clean-window all-clear the closed issue was waiting for lands on a dead
  timeline no maintainer is watching. **That cost was realized on the very
  next firing:** #893's `Closes #890` closed the Dec-7 tracker while the
  burst ran on, and the patrol's Dec-8 08:21 UTC firing - finding no open
  tracker to comment on - filed
  [#906](https://github.com/kubestellar/homebrew-tap/issues/906) as a
  third fresh issue, so the per-day count record is now split across
  three issues (#867, #890, #906) instead of continuing as dated comments
  on one. The ban's scope statement ("ANY PR kind - fix, record, or
  docs") was written from exactly this shape two days before it fired
  again; this line is the receipt.
- **The 2026-12-12 morning: the ban fired twice more, and both closes
  outran any run of the workflow they closed for.** On 2026-12-12 the
  canary's scheduled run (48943069796, 06:43 UTC) and the patrol's
  (48951952430, 08:23 UTC) both failed - the wiring chain #972 landed
  on 2026-12-11 and its first scheduled executions found the
  `WEEKLY_FILE` export gap (#983) and the `--audit --summary` argv
  order (#985) - and both auto-filed trackers were closed by closing
  keywords in their fix PRs at merge time, with **zero runs of either
  workflow at the fix SHA**: #983 (`Workflow failure: Alert Workflow
  Canary`) closed 2026-12-12T12:40:43Z, two seconds after PR #984
  merged, by the `Closes #983` in its body; #985 (`Workflow failure:
  Startup Failure Patrol`) closed 2026-12-12T09:49:31Z, one second
  after PR #986 merged, by the `Closes #985` in its body. The second
  close is the sharper one: the patrol has the `workflow_dispatch`
  trigger the dispatch-and-verify rule below exists for, the fix was a
  one-word argv move verified green locally, and the rule's exact
  command was not run - the keyword closed the tracker instead. The
  first close is the same avoidable shape one layer up: the canary
  DOES carry a `workflow_dispatch` trigger (beside its `schedule:`
  entry since it was created, #709), so the dispatch-and-verify rule
  is followable for a canary fix the same minute (`gh workflow run
  alert-canary.yml --repo kubestellar/homebrew-tap`) - it simply was
  never taught for the canary, and no dispatch run of either workflow
  exists. Both fixes therefore landed unverified by a single
  execution, and the next firing of either failure will file a *fresh*
  issue rather than continue the closed tracker's timeline - the exact
  fork this section's #867 -> #890 -> #906 record documents. The close
  audit cannot see either close: `check_burst_tracker_closes.py`
  judges only the burst-tracker title, so the keyword ban still has no
  mechanical enforcement for any other `Workflow failure:` tracker
  (the audit-scope extension is specced on #993). For the responders:
  the closes become retroactively compliant the moment the
  2026-12-13 slots (canary 06:30 UTC, patrol 08:13 UTC) run green; if
  either reddens, **reopen the corresponding tracker** so the
  recurrence continues the original timeline instead of forking a new
  one, and run the failed workflow's dispatch rather than waiting for
  the cron - the patrol's (`gh workflow run
  startup-failure-patrol.yml --repo kubestellar/homebrew-tap`) and the
  canary's (`gh workflow run alert-canary.yml --repo
  kubestellar/homebrew-tap`) both exist for exactly this.
- **The close event itself is audited, not just trusted, one verdict
  per close event.**
  `scripts/check_burst_tracker_closes.py` re-derives the contract
  post-hoc: for each issue matching the burst-tracker title, a close is
  compliant only when the issue's own timeline carries the patrol's
  clean-window all-clear comment (the `## Clean window:
  pull_request_target startup_failure burst` heading the tested
  `clean-window-body` mode renders) - or, the shape the two owner
  rulings on this tap established (#906's root-cause close,
  #945's detector-replay close), when the timeline carries the
  repository owner's own evidence comment (the API's
  `author_association` `OWNER`/`MEMBER` field on the audit's comment
  read; bot and outside comments never carry it, so the ruling cannot
  be self-granted by an agent lane) - a close with neither is
  reported as a contract violation with the evidence, whatever closed
  it (keyword or hand). Its pure classification logic runs in CI via the
  `unittest_summary.sh` glob (fixtures, no network); the live `--audit`
  mode reads the real tracker timeline and now runs from the patrol
  workflow's "**Audit closed burst trackers**" step (after the
  patrol-summary step, `if: always() && steps.list.outcome ==
  'success'`, so a dead query never audits), landed by a
  workflows-capable lane after the script half's hand-off. The
  `--audit` mode reads the closed-issue listing to its end (a paged walk
  over every closed issue and closed PR, not a page-1-only read - the
  tap crossed 900 closed items in December 2026 and every merged PR
  pushes older trackers toward page 1's edge, the blind spot #913
  fixed); a listing still full at the walk's page cap fails loudly
  rather than auditing a truncated read, and each tracker's comment
  read stays single-page with the same refusal on a full page (#921,
  the console-kb #4118/#4119 contract: a page that comes back exactly
  100 comments may hold the all-clear past page 1, so that timeline is
  refused rather than judged - walk it by hand before judging the
  close) (measured 2026-12-08 at 11/2/5 comments across
  the three then-closed trackers - patrol-driven, one comment per daily
  run). The audit walks the **open listing beside the closed one** and
  judges **one verdict per close event** from each tracker's
  close-event history (the events endpoint, paged to its end with the
  same loud cap refusal - a missed close event is a missed verdict):
  a collateral-closed tracker that a lane reopens - the established
  remediation for the class, and this tap's own #867 and #906 both
  lived it - returns to `state=open` and would otherwise vanish from
  the audit's read with its past closes, while a
  closed-reopened-closed tracker would have only its final close
  judged (the tap's three trackers carry six close events; the
  closed-only walk judged three). The sibling repositories landed the
  same per-close-event contract after each found the identical gap on
  live data (console-kb #4131, kubestellar-mcp #1533, docs #7869); the
  summary line counts trackers AND closes (`4 tracker(s), 7 close(s),
  4 contract violation(s)` on this tap today - the three owner-ruled
  close events report OK across two trackers (#945's one close, #906's
  two: it was closed 2026-12-08T19:00:43Z, reopened 04:31:44Z and
  closed again 15:40:13Z, and the ruling applies to both its closes),
  the four collateral closes stay violations) so one tracker's several
  collateral closes never read as one verdict. The split's units are
  close events, not trackers: #955's first cut of this sentence
  counted the two owner-ruled trackers and wrote "two OK, five
  violations" against a live audit that prints three OK lines - a
  responder running `--audit` read the third OK (#906's Dec-8 close)
  as an unexplained deviation, the exact failure the record exists to
  prevent. `scripts/test_patrol_first_run_recurrence_doc_drift.py`
  pins the split to the count line it quotes (the OK and violation
  numbers must sum to the quoted close count), so a future miscount
  of this shape fails a test instead of a responder.
  The audit step also has a structured outcome record, `AUDIT_SUMMARY:`
  (issue #957): `scripts/check_burst_tracker_closes.py --summary` emits
  a bounded JSON line (status/tracker_count/close_count/violation_count,
  via `scripts/lib_emit_summary.py` - the Python owner of the
  every-sibling-emits-one `PATROL_SUMMARY` convention) that keeps
  `pass` (violations reported, exit 0) distinguishable from
  `query_error` (counts `unknown`, never 0, exit 1), so a dead query
  cannot read as a clean audit. The patrol's step passes the flag
  (`python3 scripts/check_burst_tracker_closes.py --summary --audit
  "$REPOSITORY"`), so every patrol run's log carries the
  `AUDIT_SUMMARY:` line alongside the per-close verdict lines and the
  prose summary line above. The flag order is not cosmetic: the parser
  takes `--audit REPOSITORY` (a flag that consumes a value), so an
  `--audit --summary` argv makes argparse read `--summary` as
  `--audit`'s argument and reject the trailing repository with exit 2
  (kubestellar/homebrew-tap#985, the wiring PR's CI never executing the
  scheduled path it lands); `scripts/test_audit_summary_wiring_doc_drift.py`
  now holds the order itself, a fact the wiring-act regex alone could not
  see.
- **Every other `Workflow failure:` tracker close is audited too, against
  the verifying-run rule.** The burst audit above judges exactly one
  title; the keyword ban covers any auto-filed tracker, and the
  2026-12-12 closes (#983 two seconds after PR #984 merged, #985 one
  second after PR #986, zero runs of either workflow at the fix SHA)
  fired it with no mechanical observer - the record above is the
  receipt. `scripts/check_burst_tracker_closes.py --audit-all-titles
  REPOSITORY` closes that gap: for every issue whose title carries the
  monitor's `Workflow failure: ` prefix (the burst title excluded -
  its own audit owns it), the audit resolves the named workflow from
  the repository's workflow listing, reads its runs created at or
  after the fix the close rode (the commit recorded on the close
  event, else the referenced event at the close second - both
  keyword-close shapes, whose window opens at the close instant, the
  same second the keyword applies the merge - else the tracker's own
  filing instant for a deliberate close, which carries no commit),
  and rules the close compliant only when a
  run of that workflow **concluded success at or after the fix** - or
  when the owner left a ruling comment on the tracker's timeline (the
  same `OWNER`/`MEMBER` association evidence the burst audit accepts).
  The filing-instant bound for deliberate closes is issue #998's
  fix: the close instant as that bound inverted the contract (a
  close that follows its verifying run - the only compliant
  ordering - could never see that run, so the verified-then-closed
  #995 read as a ZERO-runs VIOLATION on the mode's first live day),
  and the filing instant is the earliest bound the API carries for
  the fix (a run before the filing cannot be the verifying run of
  the fix that answered the filing). Its limit: the filing instant
  is a proxy for the fix instant, so it cannot distinguish a
  verification from an unrelated later green run for a close whose
  named workflow has no run at all between filing and close - the
  read stays open-ended (`created=filing..*`), conservative in the
  compliant direction.
  A close with zero runs at or after the fix - the #983/#985 shape -
  and a close whose runs exist but none succeeded are both reported
  as violations; a tracker whose named workflow no longer resolves
  (renamed or deleted after filing) is reported as a violation with
  the resolution gap named, never silently skipped. The
  verifying-run read passes the conclusion server-side
  (`status=success`, one run body), so the boolean answer cannot be
  truncated by a page boundary the way a client-side page walk can.
  Both run reads also pass `status=completed` (issue #1015): a run
  that has not concluded yet - the patrol's own in-flight execution
  carrying this audit, or a queued run - is excluded rather than
  counted, because an unfinished run can never be the verifying
  success but was being read as a failed one. The live instance: the
  2026-12-13 patrol run judged #985 from inside its own execution,
  read exactly one run (itself, in flight), and printed "1 run(s) -
  none concluded success" as a VIOLATION two seconds before that run
  concluded `success` - the verdict a later read of the same window
  (after completion) flipped to OK with no close-event change. The
  exclusion is one-sided: a window holding only unfinished work
  still reads as no verifying run, so the close stays a violation
  until a run actually concludes; reading a "none concluded success"
  line, count only runs that finished.
  The verdict's **read instant is the audit's own, not the close's**
  (issue #1024, the folded #1004 finding): the Actions API retains
  no conclusion-at-instant history, so the audit cannot ask what had
  concluded at the close instant - it reads each window's runs by
  their CURRENT conclusion whenever it runs. Two consequences a
  responder must know. First, a verdict line for a tracker closed
  within the last patrol cadence is read once more before acting on
  it: a run in flight at close time is invisible to that day's audit
  and visible the next day (the #1015 worked instance above is
  exactly this flicker), so a fresh VIOLATION on a young close can
  self-heal on the next read with no close-event change. Second, a
  keyword close whose verifying run was CREATED after the close -
  the #1001 shape: `Workflow failure: Validate Formulae`
  keyword-closed 2026-12-13T08:44:41Z on merge `ab1f069` while its
  verifying run 49088731100 was created at 08:44:42Z, one second
  later, and only concluded success at 08:47:43Z - reads `OK`
  forever, because the historical read pairs `created_at` with the
  current conclusion and never asks what had concluded at the close
  instant. The audit names this in the verdict line through a
  BOUNDED post-close probe: it asks the named workflow for
  successful runs created in `[close, close + 60 minutes]` (one
  page, one run body, the same server-side completion and success
  filters). The probe is bounded because the open-ended read cannot
  answer the question - the Actions API returns runs newest-first,
  so the one run the open-ended read crosses the wire with is
  today's newest success, which postdates every historical close
  and would stamp the distinction on all of them. A probe hit
  appends `- the run was created <instant>, after the close; the
  close outran its verifying run by <gap>` (the #1001 line reads
  `by 0:00:01`; #486 from 2026-09-17, outrun by two seconds, is the
  other live instance). The verdict stays compliant (the run did
  conclude success at or after the fix; the #1015 one-sided
  polarity rule stays intact) - the enforcement gap itself, a close
  ahead of any run, is the class the keyword ban (rule 1 above)
  carries, not the audit; the line says which moment each fact was
  read at so a settled verification and an outrun one are no longer
  indistinguishable. The probe is one-sided the same way the
  completion filter is: a settled close whose verifying run was
  created before the close reads no post-close success in the
  window and keeps its plain reason, and a slow fix whose first
  green run lands beyond the 60 minutes also reads plain - the
  under-reporting direction, never a false distinction.
  The mode carries the same report-and-exit-0 polarity (violations
  are recorded facts; only a dead query exits 1), the same
  `AUDIT_SUMMARY` record shape under `--summary`, and its own
  verdict-line prefix (`tracker close audit:`) so a reader of one
  line knows which contract judged the close. It runs from the
  patrol workflow's audit step beside the burst mode
  (`--summary --audit-all-titles "$REPOSITORY"` after the burst
  read, guarded the same way), and its pure classification logic
  (`classify_tracker_close`) runs in CI on fixtures with no network.
  The mode's first live read (2026-12-12) counted 19 trackers and
  reported the two 2026-12-12 keyword closes as the only violations.
  Both closes have since self-healed the way the record above
  predicted (the 2026-12-13 canary and patrol slots ran green, so a
  run of each closed-for workflow concluded success after its fix):
  a 2026-12-15 read counts 21 tracker(s), 21 close(s), 0 contract
  violation(s), and both #983 and #985 read OK. Treat the count as
  the audit's at-read-time snapshot, not a fixed property - the
  all-titles set grows by one every time a `Workflow failure:`
  tracker is filed and closed, and a verdict can flip from VIOLATION
  to OK when the verifying run the close outran concludes (the
  read-instant rule above).
- **For a `Startup Failure Patrol` failure specifically, "passes on `main`"
  means a completed patrol run, not a green lint gate.** The patrol has a
  `workflow_dispatch` trigger precisely so a fix can be verified without
  waiting for the next 08:13 UTC cron: after the fix merges, run
  `gh workflow run startup-failure-patrol.yml --repo kubestellar/homebrew-tap`,
  then confirm the run completed and — if the burst class is active — that
  the burst issue or its dedup comment appeared. A green `actionlint` push
  run proves the workflow file lints and its action pins resolve; it proves
  nothing about the patrol's query, window filter, or issue filing.
- **Do not wait for the next cron to verify a patrol fix while a burst is
  active.** The patrol's window is a 26-hour lookback *from run time*, so
  every day without a patrol run permanently drops that day's runs before
  ~06:13 UTC from every future window (tomorrow's 08:13 run cannot see
  further back than today 06:13). During the 2026-12-04/05 burst the
  patrol's only scheduled run failed before its first step (mistyped
  `actions/checkout` pin, #842), the fix landed at 12:48 UTC, and no
  dispatch was made — so the 17 in-class runs from 2026-12-04 15:39Z
  onward fell outside every future patrol window and will never appear in
  any auto-filed burst issue. The burst evidence for those hours lives only
  in the Actions API and in #817's incident record.
- If the same workflow keeps failing repeatedly for unrelated causes,
  consider whether the workflow itself needs to be fixed or split, and file a
  tracking issue for that separately.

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
  class](#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows)
  above: those runs produce no check run at all, so neither the PR's status
  rollup nor the alert workflow shows them. On 2026-12-04 that blindness was
  total for a full day (22/22 runs here, 100% of sibling runs too), detected
  only by an operator querying the Actions API — which is exactly what the
  [`startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml)
  patrol that response step 4 proposed now automates: since it landed, a
  daily scheduled run queries the Actions API for `startup_failure` runs
  over a 26-hour lookback and files a deduplicated `workflow-failure`
  issue, so the burst class is no longer blind.
- No runtime backend or metrics exporter is added by this mechanism; it is a
  GitHub Actions `workflow_run` → `gh issue create`/`comment` job only, per the
  no-backend-configured scope of this repository (see `docs/slo.md`).
