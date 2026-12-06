# Scheduled Workflow Failure Runbook

**Repository:** `kubestellar/homebrew-tap`
**Applies to:** `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, `actionlint`, `Startup Failure Patrol`, and the [`pull_request_target` `startup_failure` burst class](#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows)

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
  `actionlint`, or `Startup Failure Patrol` fails, or
- `Homebrew CI` or `Validate Formulae` fails on `main`.

This closes the alert gap described in [`docs/slo.md`](../docs/slo.md#slos-service-level-objectives):
previously these scheduled/`main` runs could fail silently, with detection
depending on someone noticing a red check.

The alert workflow itself is monitored by
[`alert-canary.yml`](../.github/workflows/alert-canary.yml) (daily): if
`scheduled-workflow-failure-issue.yml` has no run in the last 24h, it files
`Workflow failure: Open Issue on Scheduled Workflow Failure`. Check whether the
workflow was disabled (60 days of inactivity) or its trigger list was broken.

The canary can also fail its own job: it resolves the run count through
`scripts/workflow_failure_notify.sh canary-run-count`, which exits 1 when its
`gh run list` query fails (expired token, API outage) rather than reporting a
count it could not compute. A **red `Alert Workflow Canary` run** (no
workflow-failure issue) is that dead-query mode — the diagnostic is in the
run's `Check alert workflow ran in last 24h` step log, and the alert workflow
itself may be perfectly healthy; retry the run once the `gh` failure (auth,
rate limit, API) clears. Distinguish it from the **no-runs alarm** above,
which surfaces as a filed issue (and a red run that filed it) and means the
alert workflow really has not run in 24h.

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
- **Never put a closing keyword (`Fixes`/`Closes`/`Resolves`) for the
  auto-filed issue in the fix PR's body or commits.** GitHub applies the
  keyword the moment the PR merges into the default branch, which closes the
  issue with no green run at all — the rule above is then violated by
  automation before any human can apply it. That is not hypothetical: PR
  [#843](https://github.com/kubestellar/homebrew-tap/pull/843) closed
  `Workflow failure: Startup Failure Patrol` (#842) with `Fixes #842` two
  seconds after merging and two seconds *before* the `actionlint` push run
  validating the fix's own new gate had started, while the patrol itself had
  produced zero successful runs ever. Reference the issue (`Refs #<n>`)
  instead and close it manually once the passing run exists (the
  half-fix-closes-the-tracker pattern this rule guards against is the same
  one the 2026-01-29 clobber postmortem records under What Went Poorly).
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
