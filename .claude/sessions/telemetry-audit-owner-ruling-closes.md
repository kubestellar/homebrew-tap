# Session: telemetry lane, close-audit owner-ruling recognition (branch telemetry/audit-owner-ruling-closes-953)

Repo rotation: homebrew-tap (least recently covered by a fresh
telemetry session - the last one was #937 -> PR #938 Dec 10 ~06:53Z,
and the tap's telemetry surface had not been touched since; console,
kb, docs, cm, mcp all had later telemetry activity). Fresh clone at
/tmp/homebrew-tap, branch off main f206c71.

## The finding

The owner ruled two burst-tracker closes "expected" in the runbook
(#906's 2026-12-09T15:40:13Z root-cause close, #945's
2026-12-10T14:35:01Z detector-replay close), but the close audit
still printed them as VIOLATION on every run - the patrol workflow
runs `check_burst_tracker_closes.py --audit` daily, so the audit's own
output contradicted its recorded contract every day. The evidence the
rulings rest on is on each tracker's timeline as an OWNER-associated
comment (#906: the 15:40:09Z "Fixed:" comment; #945: the 14:34:59Z
closing comment one second before the close), and the audit's comment
read already fetches author_association - it just dropped the field in
shaping. Live before: `4 tracker(s), 7 close(s), 7 contract
violation(s)`.

## The deliverable

- classify_close: the owner-ruling close shape reads as compliant with
  the ruling named (OK - owner-ruling close: ... evidence comment
  (login at timestamp) ...). select_ruling_evidence (new exported
  pure half) finds the first OWNER/MEMBER comment; bots and outside
  contributors return None, so the ruling cannot be self-granted.
- audit_repository passes author_association and user through with
  the body; classify_tracker_closes names the ruling on every verdict
  it satisfies (the collateral Dec-8 close on #906 reports OK with
  "ruling applies to every close judged on this timeline").
- All-clear heading keeps precedence; MEMBER counts beside OWNER;
  --selftest gained the owner-ruling fixture.
- Tests: OwnerRulingCloseTests (6), OwnerRulingAuditWalkTests (2
  in-process live-walk cases), selftest pin (1); 63 total in the
  suite (was 49). Red-first: 4 pure cases fail with
  select_ruling_evidence neutralized, the live-walk OK case fails
  with the pristine comment shaping.
- Runbook: both dated records now say the audit learned to read the
  ruling (past-tense pins), the Closing-the-Loop audit bullet carries
  the second compliant shape, the measured summary updated to
  4 tracker(s), 7 close(s), 4 contract violation(s). Three new
  drift pins in test_patrol_first_run_recurrence_doc_drift.py
  (fifth-day recognition sentence; OK form + association key +
  self-grant guard in the second record), red-first verified by
  stripping the sentences.
- Live after: 4 tracker(s), 7 close(s), 4 contract violation(s) -
  #906's two closes and #945's close report OK with the ruling named;
  #867's three and #890's one stay VIOLATION.

## Verification

- scripts.test_check_burst_tracker_closes: 63/63.
- recurrence drift suite: 54/54 (was 52 on main; the three new
  tests: fifth-day recognition sentence, OK form + association key +
  self-grant guard counted as one test with subTests, and the
  replay-close recognition test).
- fix-verification drift suite: 19/19 unchanged (73 total across both
  drift suites after the new tests).
- Full discovery + shells + jscpd + gates before push (see below).
- Full gates (fresh clone, head 2f2b665): unittest_summary 704 tests
  OK (main: 676; +28 = 13 new tests x 2 suites counted per-suite
  plus the drift suites' new tests; the exact per-file counts are in
  the PR body); run_shell_tests 36/36; jscpd ratchet 0 clones;
  coverage gate 100% (scripts/); validate_formulae OK; the four
  workflow gates OK.

## Outcome (2026-12-10 ~22:05Z)

- Finding filed as kubestellar/homebrew-tap#956 (create refused
  --claim: the relay's filed-for-outside-help marker, the #937
  lesson repeated; the start comment + PR are the start signals).
- PR #955 opened (head 2f2b665 + session-note commit 8c3fba0):
  6 files, +562/-26. All checks green on both heads (unit tests +
  drift check 704 tests, brew-ci gate, actionlint x2, CodeQL x3,
  dco, path filters); tide PENDING (merge queue only - never
  self-merge). Labels: size/XL, stage/050-review-pending,
  role/trusted, dco. PR body carries Closes #956.
- Issue #956 labelled stage/040-covered-by-pr by the relay.
- Watch list: expect same-day/next-day merge at current pace; after
  merge, the 2026-12-11 08:13 UTC patrol run's audit step prints the
  new form (4 tracker(s), 7 close(s), 4 contract violation(s)) -
  the runbook's sixth-day record already documents the Dec-10/Dec-11
  audit-form log diff, and this change is the next form-change in
  that lineage; if a reviewer asks about the diff, the recognition
  paragraph in the second record is the cause.
- Rotation next: any repo except homebrew-tap.
