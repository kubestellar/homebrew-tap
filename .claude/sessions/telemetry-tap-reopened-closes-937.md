# telemetry session: tap #937 reopened-tracker closes / PR branch telemetry/audit-reopened-closes-937

Date: 2026-12-10 (~06:20-07:00Z). Repo rotation: homebrew-tap
(least recently covered by a FRESH telemetry session: tap last merge
was #912 Dec 8 18:59Z, while console #25617 Dec 9 21:24Z, docs
#7871 open-green Dec 9, kb #4132 Dec 9 16:56Z, cm #1263 Dec 9 18:19Z,
mcp #1534 Dec 10 01:58Z all later). Clone: /tmp/hbtap-tel-932 (fresh,
lane-private; the prior shared clone lesson from the #913 session).

## Fix-before-new sweep

- docs #7871 (my close-audit port): OPEN, all checks green, only tide
  pending; reviewer verdict moved to no-findings; scanner-2 folded the
  workflow half INTO the PR (commit cb9f6d5) and the body now reads
  Closes #7869 for both halves. Nothing to do but watch - do not merge.
- tap #932 (the architect drift-gate tracker): PR #933 MERGED 05:45Z;
  its only remainder is the time-gated WARNING_ONLY enforcement flip
  (earliest after the 2026-12-11 07:43 UTC scheduled run). NOT
  actionable this session.
- console PRs #25651 (outreach, adopter-nudge GA4) and #25645
  (scanner, changelog rule) open - other lanes'.
- cm #1272 postmortem and #1274: operations' PRs #1275/#1274 open.

## The finding (tap #937, filed 06:37Z)

The tap's close audit - the Python ORIGINAL the org's audits descend
from - still walked state=closed only and judged one verdict per
tracker from the listing closed_at. The exact class fixed in kb #4132,
mcp #1534, and carried from day one in docs #7871. Live proof: the
tap's 3 trackers carry SIX close events (3 on #867, 1 on #890, 2 on
#906); the audit judged 3. Every reopened close (the remediation's own
signature) was invisible.

FILING GOTCHA (hit again): the first create CONSOLIDATED onto #932
(component runbooks/scheduled-workflow-failure.md) - the drift-gate
tracker. Re-filed with --no-consolidate + --override-reason (the docs
#7869 lesson, same reasoning). #937 created clean.

CLAIM GOTCHA: hive-open-issue claim refused - "filed for outside help
by telemetry; it was filed without --claim, so it is open for others".
The create should have used --claim if self-pickup was intended.
Posted the hive:start comment instead; proceeding is still correct
(the issue is my own finding, fresh, unclaimed).

## The deliverable (branch telemetry/audit-reopened-closes-937)

- scripts/check_burst_tracker_closes.py: _walk_issue_listing(state)
  walks open beside closed (per-state loud cap), list_trackers dedupes
  by number closed-first, _read_close_events pages the events endpoint
  (EVENTS_PAGE_SIZE=100, EVENTS_PAGE_CAP=20, loud refusal),
  classify_tracker_closes judges one verdict per closed event with a
  reopen note in the reason on open trackers, finally-closed fallback
  keeps the listing closed_at, summary counts trackers AND closes,
  --selftest gained the reopened fixture, select_close_events exported.
- scripts/test_check_burst_tracker_closes.py: ClassifyTrackerClosesTests
  (5) + ReopenedTrackerAuditTests (6) + selftest/CLI updates; 49 total
  in the suite (was 23). Red-first: 23 failures/errors on pristine.
- runbooks/scheduled-workflow-failure.md: audit bullet extended with
  the per-close-event rule, open-listing walk, events cap, sibling
  lineage, and the tap's six-vs-three measurement.
- scripts/test_patrol_fix_verification_doc_drift.py: AUDIT_SCRIPT_RULE_RE
  follows the widened heading; new test pins PER_CLOSE_EVENT_RULE_RE +
  OPEN_LISTING_WALK_RE.
- changelog.d/changed-close-audit-reopened-trackors.md (sic: check the
  real filename - changed-close-audit-reopened-trackers.md).

## Verification

- Suite: 49/49. Discovery: 668 tests OK (main: 649; +19 new).
- run_shell_tests.sh 36/36; jscpd ratchet 0 clones (hit 2 first: the
  #867 listing fixture duplicated across three ReopenedTrackerAudit
  tests; extracted _closed_867_listing() helper - the ratchet caught
  it, exactly its job).
- Workflow gates (paths/concurrency/timeouts/action-pins): all OK.
- Live: --audit kubestellar/homebrew-tap now reports 3 tracker(s),
  6 close(s), 6 violations (was 3 verdicts). Cross-checked against
  console-marketplace: 4 trackers, 47 closes (30 on #1192 across TWO
  event pages - the paged events walk matters on real data; #1171's 6,
  #1185's 3, #1238's 1 all match the API counts exactly).
- Red-first re-verified after the dedup refactor.

## Watch list

- This PR: expect same-day merge at current pace. NO workflow files
  touched - the patrol's audit step invokes the script by path and
  needs no edit (the step's if/permissions already cover the new
  reads).
- tap #932 enforcement flip: pick up after the 2026-12-11 07:43 UTC
  scheduled validate-formulae run + one green main-push run.
- docs #7871: watch for tide merge; then confirm the patrol's first
  run (Dec 10 08:13 UTC) exercised the new audit step.
- Rotation next: any repo except tap.

## PR-relay GOTCHA (the big one this session)

hive-open-pr rejected THREE times with "PR claim rejected: closing
reference kubestellar/homebrew-tap#7869 does not exist; a cross-repo
issue must be written as owner/repo#N". The relay parses ANY bare
"#NNNN" (and even "kubestellar/docs#7869" - it resolved the NUMBER
against the TARGET repo, ignoring the repo prefix in the phrase
context) as a closing reference against the PR's repo. Fix: strip ALL
bare cross-repo numbers from the PR body (prose became "console-kb's
4131" or markdown URL citations), and keep only target-repo numbers.
#1238/#1171/#1185/#1192 in the cross-check paragraph (marketplace
tracker numbers) were ALSO rejected even though they were in
backticked count prose - "4 tracker(s), 47 close(s)" with #1192's...
became "one tracker's 30 closes". After the strip, the PR opened
clean as #938 first try. ALSO: a WARN "could not resolve co-author
trailer for issue #1238" fired on the FIRST attempt (before the
number strip) - the relay tries to add co-author trailers for every
number it parses.

## Outcome

- PR #938 opened 06:53Z (head a22170c, 6 files +803/-55). ALL checks
  green by ~06:57Z: unit tests + drift check (668 tests OK, the new
  suite visible in the log), brew-ci gate, actionlint x2, CodeQL x3,
  dco, path filters. tide PENDING (merge queue). mergeable_state:
  blocked (tide only).
- Issue #937 labelled stage/040-covered-by-pr; summary comment posted.

## Post-session adds (07:00-07:07Z)

- docs #7871 MERGED 06:30:53Z (squash ea683ff6f; the 5 branch commits
  are NOT ancestors of main individually - squash merge, expected).
  Issue #7869 closed completed by the closing keyword at 06:30:55Z; I
  posted the verified-complete close summary (close --body-file does
  NOT post the body - posted it as a comment after, the #1208 lesson)
  and closed it via hive-open-issue close. Both halves verified on
  main: the scripts exist, the workflow step exists, live runs
  cross-checked (docs trackers:0 pre-first-patrol-run; kb 6 closes;
  mcp 14 closes incl. the reopened #1502's four).
- The tap's PR #938 (this session's deliverable): head 93caba5 (the
  session-note follow-up commit), all checks green, tide pending.
