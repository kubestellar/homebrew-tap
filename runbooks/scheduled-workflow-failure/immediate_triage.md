## Immediate Triage

1. Open the linked run from the auto-filed issue and read the failing step's
   logs.
2. Classify the failure:
   - **Infrastructure/transient** (runner outage, network timeout, upstream
     rate limit) — re-run the workflow (`gh run rerun <run-id> --repo
     kubestellar/homebrew-tap`) and comment the outcome on the issue.
   - **Known recurring signature** — check the
     [Known Recurring Failure Signatures](./README.md#known-recurring-failure-signatures)
     table below before investigating from scratch.
   - **Real regression** (formula syntax/structure break, dependency scan
     finding, drift check failure) — proceed to step 3.
3. For `Homebrew CI` / `Validate Formulae` failures on `main`, treat as a
   candidate incident per [`docs/slo.md`](../../docs/slo.md) and follow the
   [Formula Rollback Runbook](../formula-rollback.md) if user installs are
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
   `validate-formulae.yml`'s main job 20). A job whose body is a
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

17. For a `Workflow failure: run stuck in queued and never started`
   tracker (the run-that-never-starts class, the stuck arm of
   `alert-canary.yml`'s `Check for stuck queued runs` step —
   [issue #1055](https://github.com/kubestellar/homebrew-tap/issues/1055),
   the #971 folded finding's alarm, this paragraph being the
   runbook half its alarm body has pointed at since the #978
   wiring): a workflow run entered `queued` and never started —
   zero jobs, no conclusion, no events — so **every conclusion-based
   detector is blind to it by construction** (the alert workflow's
   `workflow_run` arm fires only on completed events, the canary's
   patrol-liveness step counts the patrol's own runs, the
   `list-runs` mode queries runs that concluded `startup_failure`,
   and the weekly-stale modes read the newest run's age — a zombie
   queued run is not the newest run of a workflow whose later runs
   completed). The canary's stuck step is the class's only
   detector: it counts runs still `queued` older than
   `STUCK_THRESHOLD_HOURS` (default 6) through the tested
   `stuck-queued-count` mode of `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.stuck.sh` regression-tests
   the mode), and a non-zero count files this tracker — deduplicated on
   the stable title — and reds the canary job. **The worst case is a
   PR-gating workflow stuck this way: the check sits `queued` on the
   PR forever with no failure to alert on, silently blocking the
   merge.** The response is the two commands the alarm body inlines:
   find the stuck run(s) — `gh api "repos/$REPOSITORY/actions/runs?status=queued&per_page=100" --jq '.workflow_runs[] | [.id, .name, .created_at] | @tsv'` —
   then cancel each — `gh api -X POST repos/$REPOSITORY/actions/runs/RUN-ID/cancel`.
   The cancel is a maintainer step (agent tokens are denied the
   Actions write endpoints); a stuck run is terminal residue that
   clears only by cancellation, so the tracker closes on the
   cancellations, not on a re-run. Read the canary run's
   `CANARY_SUMMARY` record for the arm's legs when triaging:
   `stuck_status`/`stuck_run_count` carry the measurement
   (`clean`/`stuck`/`query_error` — a dead query reads `query_error`
   with `stuck_run_count` `unknown`, never a fake zero), and
   `stuck_action` carries what the arm did (`none` on a measured
   clean window, `comment`/`issue` on the filing arms, `unknown`
   only when the step died before any branch ran — the
   [#1019](https://github.com/kubestellar/homebrew-tap/issues/1019)
   record contract). A zombie that survives cancellation attempts or
   reappears on fresh runs is a GitHub-side runner-capacity problem,
   not a tap defect; corroborate across sibling repositories before
   assuming a repo-local cause (the same rule the correlated-burst
   section carries).
18. For the event-triggered reusable-caller class — the eight
   workflows that delegate their entire job body to a
   `kubestellar/infra` reusable at a pinned SHA (`add-help-wanted.yml`
   "Add Help Wanted Label", `issues: labeled`; `assignment-helper.yml`
   "Assignment Helper", `issue_comment: created`; `copilot-dco.yml`
   "Copilot DCO", `pull_request`; `feedback.yml` "Feedback Wanted",
   `pull_request: closed`; `label-helper.yml` "Label Helper",
   `issue_comment: created`; `greetings.yml` "Greetings",
   `issues` + `pull_request_target`; `ai-fix.yml` "AI Fix with Copilot",
   `issues` + `pull_request_target` + `workflow_dispatch`;
   `copilot-automation.yml` "Copilot PR Automation",
   `pull_request_target` + `workflow_dispatch`, added by the #1294
   widening because its dispatched runs are dropped by the burst
   projection's event-scoped select and by nothing else — the
   `EVENT_CALLER_WATCH_TABLE` of
   `scripts/startup_failure_patrol.sh`): when one of them cannot even
   start (a stale infra pin, a callee contract change, a permissions
   reshape that blocks the reusable call), every triggering event
   produces a run that concludes `startup_failure` with zero jobs,
   and **no detector in this repository can see it** — the alert
   workflow's `workflow_run` arm never fires for a `startup_failure`
   source (GitHub does not start the downstream run — the
   [console-kb#3980](https://github.com/kubestellar/console-kb/issues/3980)
   constraint the burst class already cites), `list-runs` filters to
   `pull_request_target` by design (**an event-scoped filter**: the
   projection selects `.event == "pull_request_target"`, so a
   dual-trigger caller's `issues`-event runs are dropped exactly like
   a pure event caller's runs — the boundary the
   [#1132](https://github.com/kubestellar/homebrew-tap/issues/1132)
   widening corrected by keying class membership on the event, not
   the workflow's whole trigger set; a workflow is excluded only when
   `pull_request_target` is its SOLE event trigger), the liveness
   table watches `schedule:`-bearing files only, and the stuck-queued
   window holds runs that never concluded. The class hit this tap on
   **2026-07-03 01:40–03:15 UTC** (four runs: `add-help-wanted` ×2,
   `assignment-helper` ×2, each with zero jobs — run ids 28632807156,
   28634872723, 28635957169, 28635994692), the org-wide
   permissions-reshape window console records as its
   [#20190](https://github.com/kubestellar/console/issues/20190)
   instance (88 `feedback` + 39 `label-helper` runs there over 3.25
   days, found by a chance audit, not a detector) — and the same
   window held **four Greetings `issues`-event `startup_failure`
   runs** (2026-06-30T05:12:25Z through 2026-07-01T21:59:07Z, run ids
   28421904595, 28470488157, 28484478197, 28550492997, each verified
   zero-job) that the five-member table counted as zero until the
   #1132 widening added the two dual-trigger callers. The tested
   script half is landed: the `event-caller-failure-count` mode of
   `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.event-caller.sh`
   regression-tests the mode, including the e10a warn-passthrough
   case for the walk's gh query;
   `scripts/test_event_caller_watch_table_doc_drift.py` pins
   the watch table to the eight workflow files in both directions,
   holding the two dual-trigger members and the prt-plus-dispatch
   member in the table against a re-application of the old
   file-scoped exclusion and the pre-#1294 dispatch blindness - a
   `workflow_dispatch` trigger breaks prt-only the same way a class
   event does, because a dispatched run is never burst-projected)
   counts the watch table's runs concluded `startup_failure` in a
   26-hour window (`EVENT_CALLER_WINDOW_HOURS`, overridable). The
   workflow half has landed: `alert-canary.yml`'s `Check for
   event-caller startup failures` step reads the count and files on
   a detected window with the same dedup and `file-alarm` shape the
   stuck step carries, and the summary record binds the
   `EVENT_CALLER_*` legs from the step's outputs (issue #1110's
   wiring half; `scripts/test_canary_summary_event_caller_wiring_doc_drift.py`
   pins both halves to the wired state in both directions). Read the
   canary run's `CANARY_SUMMARY` record for the arm's legs when
   triaging: `event_caller_status`/`event_caller_run_count` carry
   the measurement (`clean`/`detected`/`query_error`), and
   `event_caller_action` carries what the arm did. The by-hand
   backstop command still works for a between-runs check:

   ```bash
   REPOSITORY=kubestellar/homebrew-tap bash scripts/startup_failure_patrol.sh event-caller-failure-count
   ```

   A non-zero count is the alarm. The manual triage shape is the
   burst class's own: confirm the zero-jobs signature on one run
   (`gh api repos/kubestellar/homebrew-tap/actions/runs/<run-id>/jobs
   --jq '.total_count'` returns 0), diff the workflow file's `uses:`
   pin against the infra repository's current ref, and check the
   workflow's `permissions:` block against the callee's needs before
   editing — the recorded instances in the siblings were both
   permissions reshapes, not pin drift. Corroborate across sibling
   repositories before assuming a repo-local cause (the same rule the
   correlated-burst section carries).

19. For the stranded-check class — a PR-gating check stranded by a
   cancelled `pull_request_target` run (the cross-PR cancellation
   defect [#1158](https://github.com/kubestellar/homebrew-tap/issues/1158)
   filed; the detection half of that finding, folded into
   [tracker #1147](https://github.com/kubestellar/homebrew-tap/issues/1147)):
   when two `pull_request_target` runs start close together, the
   shared `github.ref` concurrency group makes the newer cancel the
   older **across PRs**, so the cancelled run's PR carries a check
   that will never finish. **No detector this repository runs can see
   a cancelled run**: the alert workflow's failure window counts
   `failure`/`startup_failure` conclusions (a cancelled run has
   neither), the patrol's `list-runs` and `event-caller-failure-count`
   modes filter those same conclusions, `stuck-queued-count` holds
   runs that never concluded, and `weekly-stale` reads the newest
   run's age — which a cancelled newest run satisfies as fresh. The
   class recorded seven cross-PR cancellations between 2026-10-05 and
   2026-12-21 (all dependabot bursts), two of them stranding
   `Verify PR Title` on open PRs #1154/#1155 at the 2026-12-21
   07:49Z burst — found by manual Actions-API analysis, not by any
   alert. The tested script half is landed: the
   `stranded-check-count` mode of
   `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.stranded.sh`
   regression-tests the mode, including the sc10a warn-passthrough
   case for both of the mode's gh queries) counts (workflow, head-branch) pairs whose **newest** run
   concluded `cancelled` **and** whose branch still has an **open PR**
   — the same-PR supersede (the concurrency group working as
   intended, its canceller's own run following on the same branch) is
   excluded by construction: the walk is newest-first and only a
   pair's first-seen run counts, so a superseded pair's newest run is
   the green canceller. The open-PR resolution reads each run's own
   **head-repository owner**: this repository carries thirteen
   `pull_request_target` runs on fork heads (`test/patrol-policy-cutoff`
   under ChinesePrince07, `fix/issue-858` under kr-subh), and a fork
   head's PR lives under the fork's owner — resolving it against the
   repository owner would answer zero rows and silently drop the
   strand. An octal-shaped or zero `STRANDED_CHECK_WINDOW_HOURS` is
   rejected loudly (bash's arithmetic reads a leading-zero literal as
   octal, which would leave the since-bound empty and the query
   unbounded — a false all-clear). The workflow half is landed: the
   `Check for stranded checks` step of `alert-canary.yml` reads the
   count (the tested `stranded-check-count` mode) and files on a
   detected window, with `STRANDED_CHECK_STATUS`/
   `STRANDED_CHECK_RUN_COUNT`/`STRANDED_CHECK_ACTION` legs in the
   `CANARY_SUMMARY` record (the record half landed first: the
   `canary-summary` mode reads the three legs, each defaulting to
   the literal `unknown`, guarded by the vocabulary and coherence
   checks the stuck legs established, case 21 of
   `scripts/test_workflow_failure_notify_canary_summary.sh`), the
   record-side-first order every window family took;
   `scripts/test_canary_summary_stranded_wiring_doc_drift.py` held
   the unwired state in both directions until the step landed.
   The by-hand backstop still works between schedules for a
   window the daily cadence may miss:

   ```bash
   REPOSITORY=kubestellar/homebrew-tap bash scripts/startup_failure_patrol.sh stranded-check-count
   ```

   A non-zero count is the alarm. The manual triage shape: find the
   cancelled run's PR (the count's pairs name the branch and the
   run's head-repository owner; `gh api
   "repos/kubestellar/homebrew-tap/pulls?head=<owner>:<branch>&state=open"`
   resolves it — a fork-head run's `<owner>` is the fork's owner,
   `kubestellar` for same-repo heads), confirm the run never started
   (its jobs endpoint returns zero jobs — a run the runner never
   picked up cannot re-fail), then clear it one of three ways: a
   maintainer re-runs the cancelled run (`gh run rerun <id>`, or the
   Actions UI's re-run button; agent tokens are denied the Actions
   write endpoints), the branch moves (a new push re-triggers the
   workflow fresh), or **any update to the PR itself re-triggers the
   workflow** (a title edit or any other `pull_request_target`
   activity on the PR supersedes the cancelled run as the pair's
   newest; this is the one path that needs no Actions write access
   at all, so it is the path an agent or a reviewer without
   maintainer rights can take). The
   titles of the affected PRs pass the title gate locally before any
   re-run (`PR_TITLE='<title>' scripts/verify_pr_title.sh`), so a
   re-run is safe to perform. The structural fix has landed: PR
   #1159 (issue #1158) re-keyed `pr-verifier.yml`'s group on
   `github.event.pull_request.number`, so future bursts no longer
   cancel across PRs. The two 2026-12-21 stranded checks are
   cleared (issue #1168): the dependabot PRs #1154 and #1155 merged
   at 18:56-18:57Z on 2026-12-21, and each branch's newest run
   turned `success` first — the PR title edits at 18:56Z re-triggered
   `pull_request_target` (the third clear path above), then the
   merges retired the branches. The mode's clean-window proof on
   main is `run_count=0` (verified 2026-12-22 on `e4e5aa1`: the
   count is zero because the strands cleared, not because the mode
   is blind). The
   mode stays as the coverage for the class (a re-introduction
   of a shared `pull_request_target` group, on this workflow or any
   other) and for stranded residue a burst leaves behind.

20. For a `Workflow failure: Validate Formulae` tracker whose failed
   run's log carries `AssertionError: Lists differ: ['vX.Y.Z'] != []`
   from `test_console_quickstart_tag_matches_kc_agent_formula_tag`
   (the quick-start pin drift class, [issue
   #1179](https://github.com/kubestellar/homebrew-tap/issues/1179)):
   a console stable release landed, `goreleaserbot` pushed the
   `Formula/kc-agent.rb` bump to `main`, and the README quick-start
   still names the previous tag — the fourth-recurrence class the
   [Known Recurring Failure
   Signatures](./README.md#known-recurring-failure-signatures) table
   row and the nightly-clobber postmortem record (#819, #834, #1001,
   #1150). User installs are unaffected (`brew install kc-agent`
   reads the formula, not the README). The repair is one command:
   `python3 scripts/repin_quickstart_tag.py` rewrites the README
   quick-start pin(s) to the tag the formula serves (refusing on any
   shape it does not fully recognize, printing a `REPIN_SUMMARY:`
   record; `--check` reports without editing), then open the two-line
   diff as a PR citing the tracker — the drift test itself stays
   untouched and goes green on the merged re-run of `Validate
   Formulae` on `main`. Do not weaken the drift test to quiet the
   red: the postmortem's action-item wording is that the module is
   the guard that makes the repin mandatory.

21. For an `action-vocabulary derivation gate: FAIL` banner from
   `scripts/check_action_vocabulary_derivation.py` (the action-guard
   derivation gate, [issue
   #1192](https://github.com/kubestellar/homebrew-tap/issues/1192)):
   a `canary-summary` action guard stopped deriving from its
   `*_ACTION_VOCABULARY` constant — the banner names the file and
   line of a hand-copied `case` spelling (the pre-fix shape, where a
   typo'd member admitted to the spelling widens the guard while
   every behavior suite stays green), an orphaned constant no guard
   enforces, a guard naming an undefined or another leg's constant,
   or a helper that stopped comparing members whole. Convert the
   guard to the shared `in_action_vocabulary` call naming its own
   leg's constant (the helper lives in
   `scripts/notify-modes/notify_lib.sh` beside the constants) — do
   not delete the guard or widen a spelling to quiet the gate: the
   constants exist so the guards and the tests cannot drift apart,
   and the refusal message interpolates the constant, so a guard
   wider than its constant names a vocabulary it does not enforce.
   This gate runs in `actionlint.yml`'s `workflow-paths` job (the
   step named "Check canary-summary action guards derive from their
   vocabularies", beside the canary-summary leg-set gate), so the
   banner reddens that job on the PR that breaks the derivation;
   its real-repo test
   (`scripts/test_check_action_vocabulary_derivation.py`) also runs
   in the daily `validate-formulae` unittest discovery, and a local
   run —
   `python3 scripts/check_action_vocabulary_derivation.py` —
   reproduces the same banner. `case` cannot interpolate the
   constants' pipe-separated spelling (an unquoted expansion's `|`
   is a literal pattern character, not an arm separator), so the
   derivation is the helper's exact-string membership walk, never a
   `case` pattern built from the constant.
22. For `file-size-ratchet:` errors from
   `scripts/check_file_size_ratchet.sh` (the hot-file line-count
   ceiling, [issue #1213](https://github.com/kubestellar/homebrew-tap/issues/1213)'s
   ratchet port; run by `scripts/run_shell_tests.sh` after the
   suites, so the red lands in this workflow's `unit tests + drift
   check` job rather than a lint job): a watched file's line count
   on the tested tree is over its `.github/file-size-ratchet.txt`
   row, and each `::error file=<path>::` line names the file, its
   actual size and its ceiling. Distinguish the seed race from a
   genuine regrowth before touching anything: the race shape is a
   red on `main` whose commit merged cleanly while every prior
   run was green — two same-day PRs, each green at its own head,
   where one seeded or moved a manifest row and the other grew the
   watched file past it (the live instance: [issue
   #1224](https://github.com/kubestellar/homebrew-tap/issues/1224),
   where PR #1216 landed the ratchet seeded at `bf2f607`'s sizes
   838/1261 while PR #1223, merged 18 minutes earlier, had already
   grown both watched files to 926/1370 — from the ratchet's own
   landing commit, every battery run on `main` failed on two rows
   no `main` commit ever satisfied). Verify with
   `git show <row's-seed-commit>:<path> | wc -l` against the row's
   ceiling: a size main already had at the seed is the race; a size
   the seed did not have is a real regrowth. The remedy for the
   race is to reseed the row to the landed `main` size in the same
   PR that un-reddens `main`, with a provenance note in the
   manifest header naming the two PRs and their merge times (the
   shape PR #1227 landed); do NOT raise a row without shrinking
   the file first, and do NOT delete the row to quiet the gate —
   strict mode fails any unlisted file over the 800-line default
   ceiling, so deletion reddens elsewhere. A genuine regrowth
   follows the manifest header's contract: split the file and
   lower the ceiling in the same PR, or move content out. The
   gate's structured record is the `FILE_SIZE_RATCHET_SUMMARY:`
   line (status/rows/failures/strict via
   `scripts/lib_emit_summary.sh`, emitted on every
   post-argument exit path): grep it in the job log to read the
   row and failure counts and whether the completeness arm ran
   (`strict:"true"` / `"false"`) before opening the raw
   `::error::` lines — a battery failure whose
   `RUN_SHELL_TESTS_SUMMARY` reads `status:"fail"` with `fail:0`
   and whose `FILE_SIZE_RATCHET_SUMMARY` reads `status:"fail"` is
   this gate reddening the battery, not a test failure.

23. For a `Workflow failure: Validate Formulae` tracker whose failed
   run's log carries `FAIL test_startup_failure_patrol.list-runs.sh`
   (or any `FAIL test_*.sh` family part) on an assertion whose needle
   is a dated fixture - `lookback-drop keeps fresh`,
   `now-anchored-window`, or any `expected output to contain: <run
   id>\t...\t2026-XX-XX...` line - where the failing assertion PASSED
   on the previous day's scheduled run and `main`'s head commit
   changed nothing the suite reads (the [live
   instance](https://github.com/kubestellar/homebrew-tap/issues/1232),
   run
   [51917501465](https://github.com/kubestellar/homebrew-tap/actions/runs/51917501465),
   2026-12-26 07:47 UTC: zero commits to the patrol in the window):
   a wall-clock-dependent test fixture aged out of its window
   overnight - a fixture time bomb, not a product regression. The
   class signature is a test comment that bounds its own freshness
   ("sit within 500h for runs up to 2026-12-26" - the pre-#1232
   wording of the very case that fired) or an oversized
   `LOOKBACK_HOURS=20000` fudge factor standing in for a pinned
   clock. Distinguish from a genuine regression before touching
   anything: a time bomb reds on a scheduled run with no relevant
   commit in the window (check `git log --since="2 days ago" --
   scripts/` first); a genuine regression reds at the commit that
   introduced it (the PR's own run was red). The remedy is to pin
   the clock, never to bump the fudge factor: the mode's window
   must anchor on the shared `now` clock (the documented `NOW` env
   override, the same discipline `event-caller-failure-count` and
   `stranded-check-count` state at their window bounds) and the
   suite must set `NOW="<fixture day> <time> UTC"` so the fixture's
   window arithmetic is exact at any wall clock the suite runs at,
   forever - the shape the #1232 fix landed for `list-runs`; then
   add the anchoring regression case (a pinned PAST clock with a
   narrow window) so a quiet revert to the wall clock fails on the
   first post-revert run instead of on the next fuse. Do NOT
   increase `LOOKBACK_HOURS` to push the fuse out (that schedules
   the same red for a later team, the exact shape that fired here:
   the 500h window was itself the pre-#1164 `LOOKBACK_HOURS=0`
   refusal's replacement), and do NOT delete the failing case (it
   is the only pin on the lookback filter's drop behavior). Close
   the auto-filed tracker on the first green `Validate Formulae`
   run on `main`.
24. For a `Workflow failure: run stuck in_progress after its jobs
   completed` tracker (the finished-jobs residue class, the sibling
   status value of step 17's run-that-never-starts class): a workflow
   run **started, its jobs ran and completed, and only the run-level
   record never closed** - it sits `status=in_progress`,
   `conclusion=null`, forever, with green jobs behind it. Every
   conclusion-based detector is blind to the class by construction
   (the alert workflow's `workflow_run` arms fire only on completed
   events a run stuck this way never emits, `list-runs` and
   `event-caller-failure-count` query runs that CONCLUDED, and
   `stranded-check-count` filters `cancelled` conclusions), the
   weekly-stale liveness read counts the stuck run's own timestamps
   as freshness (a workflow whose runs stick reads as perfectly
   alive), and `stuck-queued-count` scopes to `status=queued`, which
   a run stuck `in_progress` is outside by definition. The class is
   proven live in the org: console's `Label Helper` run
   [30165202220](https://github.com/kubestellar/console/actions/runs/30165202220)
   has sat `in_progress` since 2026-07-25T16:13:43Z while its one
   job completed `success` seven seconds in, invisible to console's
   own hourly stuck-detection patrol for five months (console issue
   [#26612](https://github.com/kubestellar/console/issues/26612):
   that patrol queried the runs endpoint without the status filter,
   so it only ever inspected the newest 30 runs - the structural
   blindness the server-side `status=in_progress` filter closes by
   construction, which is the shape this repository's mode uses).
   This repository held zero in_progress zombies at the mode's
   landing (verified live), so the coverage is preventive for the
   org-wide class, the same reasoning steps 17 and the liveness job
   took. The detector is the tested `stuck-inprogress-count` mode of
   `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.stuck.sh`'s si1-si10 section
   regression-tests it): it counts runs still `in_progress` older
   than `STUCK_INPROGRESS_THRESHOLD_HOURS` (default 6) over the
   server-side `created=*..<before>` window, reading the Actions
   API's server-computed `total_count`. **The worst case is a
   PR-gating workflow stuck this way: the check sits pending on the
   PR forever WITH green jobs behind it, so the run's own log page
   looks healthy while the merge is silently blocked - strictly
   worse to triage than the queued shape, where at least no job
   pretends to have passed.** The mode is invoked by the canary's
   `Check for stuck in_progress runs` step (beside the stuck-queued
   step, the same capture-then-branch, dedup and record-legs
   shape): a non-zero count files the
   `Workflow failure: run stuck in_progress after its jobs
   completed` tracker this step triages, and the record legs to
   read are `stuck_inprogress_status`/
   `stuck_inprogress_run_count`/`stuck_inprogress_action` in the
   canary's `CANARY_SUMMARY` line (the `query_error` polarity that
   never reads as a fake zero). The by-hand count remains valid
   between canary runs:
   `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh stuck-inprogress-count`
   (a non-zero count is the alarm). To eyeball the raw data the mode
   reads: `gh api "repos/$REPOSITORY/actions/runs?status=in_progress&per_page=100" --jq '.workflow_runs[] | [.id, .name, .created_at, .updated_at] | @tsv'`
   - a run whose `updated_at` is hours behind `created_at` with no
   conclusion is the residue shape. Triage: read the run's jobs
   first (`repos/<repo>/actions/runs/<id>/jobs` - a stuck
   in_progress run's jobs completed, which is the discriminator from
   the queued class, whose jobs endpoint reports `total_count: 0`);
   the failure is in the run-level lifecycle record, not in any
   workflow file this repository owns, so cancel the run (Actions
   UI or `gh api -X POST repos/$REPOSITORY/actions/runs/RUN-ID/cancel`,
   a maintainer step - agent tokens are denied the Actions write
   endpoints) and expect the cancel to answer `409 Conflict` for a
   run whose jobs already completed: terminal residue that clears
   only by GitHub-side expiry or a support request, the same
   expectation the queued class documents - recording it beats
   retrying. On a PR-gating workflow, re-run or re-push so the gate
   has a live run to conclude on. Several repositories of the org
   stuck in the same window is a GitHub-side incident, not a tap
   defect; corroborate before changing anything (the same rule the
   correlated-burst section carries).
25. For a `Workflow failure: cancelled main run hiding a failing job`
   tracker (the twin-push blind-spot class, issue
   [#1266](https://github.com/kubestellar/homebrew-tap/issues/1266)):
   a `main` push whose CI job failed ended its run-level conclusion
   `cancelled`, so every conclusion-based detector stayed quiet
   while the failing job's own check-run on the commit reads
   `failure` - a human browsing the commit sees a red X nothing
   filed about. The recurring source is the stable-release twin
   push: `goreleaserbot` pushes the two lockstep formulae
   (`kc-agent`, `kubestellar-ops`/`kubestellar-deploy`) as two
   separate commits about two seconds apart, the second push lands
   inside the first run's window, and the shared
   `${{ github.workflow }}-${{ github.ref }}` concurrency group (the
   #869 fix working as designed - it exists to stop duplicate
   analyses on superseded heads) cancels the first run mid-flight
   while its jobs' verdicts stand. The detector is the tested
   `cancelled-failure-count` mode of
   `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.stuck.sh`'s cf1-cf12 section
   regression-tests it): it counts completed runs on `main` whose
   run-level conclusion is `cancelled` while any of their jobs
   concluded `failure`, with the job-level read as the discriminator
   - a cancelled run with zero failing jobs is the legitimate
   merge-train cancel the mode deliberately does not count. The mode
   is invoked by the canary's `Check for cancelled-but-failing main
   runs` step (the same capture-then-branch, dedup and record-legs
   shape the stuck steps use): a non-zero count files the
   `Workflow failure: cancelled main run hiding a failing job`
   tracker this step triages, and the record legs to read are
   `cancelled_failure_status`/`cancelled_failure_run_count`/
   `cancelled_failure_action` in the canary's `CANARY_SUMMARY` line
   (the `query_error` polarity that never reads as a fake zero). The
   by-hand count remains valid between canary runs:
   `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh cancelled-failure-count`
   (a non-zero count is the alarm). Triage, in order: read the tip
   commit's own run first (`gh api "repos/$REPOSITORY/actions/runs?branch=main&per_page=5" --jq '.workflow_runs[] | [.id, .name, .conclusion, .head_sha[0:8], .created_at] | @tsv'`
   - the twin-push intermediate's verdict lives in the SECOND
   push's run, which is the one that completed); verify the second
   push arrived (`git log --oneline origin/main | head` - two
   formula bumps about two seconds apart); if it did, the state is
   the 2-second intermediate and the tip commit's own run is the
   verdict to read - green means the release channel is healthy and
   the tracker closes as resolved-by-supersession, the same
   expectation the redundant-version signature carries; if it did
   not, that is the stuck-tail case and the fix is the missing
   formula bump (the `test_console_quickstart_tag_matches_kc_agent_formula_tag`
   drift class, step 12's repair half: `python3
   scripts/repin_quickstart_tag.py`). Do not change the concurrency
   group (it is the #869 fix) and do not file upstream against
   `goreleaserbot`'s two-commit push shape without an owner's call -
   both are out of scope for this triage step, and the issue body
   records why.
26. For a `Workflow failure: Validate Formulae` tracker whose failed
   run's log carries `changelog drift: N unconsumed fragment(s) in
   changelog.d/` (the `Check changelog fragments are folded` step of
   `validate-formulae.yml`, the #1003 fold consumer's `--check` mode):
   a PR landed one or more `changelog.d/` fragments without folding
   them into `CHANGELOG.md`'s `[Unreleased]` section in the same PR -
   the fragment-per-PR convention CONTRIBUTING.md's "Changelog
   fragments" section states, with this gate as its consumer half.
   The step's structured record is the `CHANGELOG_FOLD_SUMMARY:` line
   (status/fragments/folded/check via
   `scripts/lib_emit_summary.py`, emitted on every post-argument exit
   path): grep it in the job log to read the verdict and the
   unconsumed-fragment count before opening the raw `::error::`-adjacent
   stderr - `status:"drift"` with `fragments:N` is this gate
   reddening the job (a battery failure whose every sibling record
   reads green), `status:"clean"` is the empty-directory
   short-circuit a green run reports, and `status:"fragment_error"`
   or `status:"no_changelog"` name a malformed fragment (the stderr
   line names the file) or a missing `CHANGELOG.md` - structural
   breaks the by-hand fold must not paper over. The remedy is the
   mechanical fold the drift message itself states: `python3
   scripts/assemble_changelog.py` writes the bullets into
   `[Unreleased]`, consumes the fragments, and emits its own
   `status:"ok"` record; commit the fold (and nothing else) as the
   PR that un-reddens `main`, then close the tracker on the first
   green `Validate Formulae` run. Do NOT delete the fragments to
   quiet the gate (the changelog record is the tap's own curated
   history; deleting an unwritten bullet loses it) and do NOT
   hand-edit `CHANGELOG.md` instead of running the fold (the fold's
   duplicate-skip keeps a re-run idempotent; a hand edit bypasses
   the parse that names a malformed fragment).
27. For a `Workflow failure: push or dispatched run that never
   started` tracker (the push/dispatch startup_failure class, issue
   [#1294](https://github.com/kubestellar/homebrew-tap/issues/1294)'s
   workflow half): a run whose event is `push` or `workflow_dispatch`
   concluded `startup_failure` with zero jobs - a run that never
   started produces no check run at all, so neither the commit's
   status rollup nor any `workflow_run` arm shows it, and on a push
   there is not even a PR page to read. No detector this repository
   ran could see the class: the alert workflow's gate reads
   `workflow_run.conclusion == 'failure'` (a different conclusion,
   and the workflow_run arm cannot observe a startup_failure source
   at all - GitHub does not start the downstream run,
   console-kb#3980), the patrol's `list-runs` selects
   `.event == "pull_request_target"` inside its `--jq` projection (a
   push run is dropped by construction), `event-caller-failure-count`
   keys on the watch table's names (`OpenSSF Scorecard` is not a
   member), `weekly-stale` reads the newest run of ANY event (a
   failing push run refreshes the freshness signal, so the arm reads
   verdict=fresh on a workflow failing every push),
   `stuck-queued-count`/`stuck-inprogress-count` scope to
   `status=queued`/`status=in_progress` (a startup_failure run is
   `completed`), `stranded-check-count` requires an open PR on the
   head branch (a `main` push has none), and `cancelled-failure-count`
   selects `cancelled` conclusions. The class is proven live on this
   tap: **14 OpenSSF Scorecard `push`-event `startup_failure` runs on
   `main` between 2026-06-24T19:28:40Z and 2026-06-27T06:39:39Z**
   (run ids 28124166120, 28138928457, 28151470839, 28151471554,
   28152224785, 28194799734, 28197427230, 28198357911, 28221469503,
   28221470180, 28222865870, 28281001028, 28281001544, 28281451972;
   every one verified `total_count: 0` on its jobs endpoint), filed
   by nothing and ended only by sync PR #137's scorecard.yml
   permissions reshape (the `reusable-scorecard.yml@1a04a3fd` pin
   from #125 whose caller-side job-level permissions block no longer
   matched the callee). The narrower sibling member is preventive: a
   dispatched `copilot-automation.yml` run (a
   `pull_request_target`-only caller whose dispatch runs the burst
   projection drops) sits in the same blind spot - no dispatched run
   exists on record, and the #1294 widening added the workflow to
   `EVENT_CALLER_WATCH_TABLE` so the event-caller arm covers its
   name on every event while this arm covers every other name on
   push/dispatch. The detector is the tested
   `push-dispatch-failure-count` mode of
   `scripts/startup_failure_patrol.sh`
   (`scripts/test_startup_failure_patrol.push-dispatch.sh`
   regression-tests it): it counts runs with
   `status=startup_failure` and event `push`/`workflow_dispatch`
   over the standard 26-hour window (`PUSH_DISPATCH_WINDOW_HOURS`,
   overridable), excluding `pull_request_target` (already covered by
   `list-runs`) so the two arms partition the startup_failure space
   instead of double-counting it. The mode is invoked by the canary's
   `Check for push/dispatch startup failures` step (the same
   capture-then-branch, dedup and record-legs shape the stuck steps
   use): a non-zero count files the `Workflow failure: push or
   dispatched run that never started` tracker this step triages, and
   the record legs to read are `push_dispatch_status`/
   `push_dispatch_run_count`/`push_dispatch_action` in the canary's
   `CANARY_SUMMARY` line (the `query_error` polarity that never reads
   as a fake zero). The by-hand count remains valid between canary
   runs: `GH=gh REPOSITORY=kubestellar/homebrew-tap scripts/startup_failure_patrol.sh push-dispatch-failure-count`
   (a non-zero count is the alarm). Triage, in order: confirm the
   zero-jobs signature on one run (`gh api
   repos/kubestellar/homebrew-tap/actions/runs/RUN-ID/jobs
   --jq '.total_count'` returns 0); diff the workflow file's `uses:`
   pin against the kubestellar/infra repository's current ref; and
   check the workflow's `permissions:` block against the callee's
   needs before editing - the recorded instance was a permissions
   reshape, not pin drift, so read the callee's required permissions
   before changing the caller's. Corroborate across sibling
   repositories before assuming a repo-local cause (the same rule the
   correlated-burst section carries): the June window was org-wide.
