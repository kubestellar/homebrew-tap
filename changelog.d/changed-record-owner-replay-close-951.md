## What changed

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

## Why

The sixth-day record's responder guidance was committed at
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
