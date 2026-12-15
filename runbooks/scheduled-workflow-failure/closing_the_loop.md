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

