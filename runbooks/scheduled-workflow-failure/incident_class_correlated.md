## Incident class: correlated `startup_failure` bursts on `pull_request_target` workflows

**Covered since the startup-failure patrol landed**
([`.github/workflows/startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml),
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
`scripts/test_startup_failure_patrol.list-runs.sh` (the drop-pre-policy /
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
  [`.github/branch-protection-policy.md`](../../.github/branch-protection-policy.md))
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
   has landed:** [`startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml)
   runs daily (08:13 UTC), queries `startup_failure` runs over a 26-hour
   lookback, and its query, window filter and issue body are
   regression-tested in `scripts/startup_failure_patrol.sh` (see
   the split family parts, chiefly `test_startup_failure_patrol.list-runs.sh`). The response in step 2 (no
   workflow churn during a sibling-correlated burst) remains correct; the
   patrol detects, a human still classifies using the ladder above.

