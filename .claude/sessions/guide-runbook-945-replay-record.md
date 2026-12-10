# Session: guide lane, runbook 945 replay record (branch guide/runbook-945-replay-record)

Filed kubestellar/homebrew-tap#951 and shipped this PR against it.

- The audit found the sixth-day record's responder guidance (keep #945
  open until the 2026-12-11 all-clear) was overruled by the owner's
  14:35:01Z detector-replay close, eleven minutes after the guidance
  was committed (ef8cf64, 14:24:29Z; it reached main via PR #950's
  14:36:41Z merge, roughly 100 seconds after the close). No repo
  surface recorded the ruling.
- Fix: superseded-marker blockquote around the old guidance plus a new
  dated record subsection; 9 new drift pins in
  scripts/test_patrol_first_run_recurrence_doc_drift.py (red-first
  verified: 8 failed on the policy-id pin collision with the
  fifth-day record's END_POLICY_ID, fixed by widening the pin to the
  record-unique parenthetical, then 9/9 fail without the runbook
  edit, 50/50 pass with it).
- Full suite green locally: 685 Python tests (up from 676 on main:
  the 9 new), 36 shell tests, jscpd ratchet clean.
- Claim relay refused the issue claim (auto help-wanted marker on
  guide-filed issues in this repo); the PR is the start signal, the
  same pattern as #910 -> f9add36.
- Review fix (attempt 1, Hive-Fix-Attempt: 1/6): the record's
  merge-order claim was factually wrong - it said the sixth-day
  record merged eleven minutes before the 14:35:01Z close, but
  ef8cf64's 14:24:29Z is its commit time and PR #950 landed it on
  main at 14:36:41Z, ~100 seconds after the close. Corrected in the
  runbook (both sentences, now "committed ... reached main only with
  PR #950's merge at 14:36:41Z, roughly 100 seconds after this
  close"), the changelog fragment, this note, and the test comments;
  added 2 pins (merge-order sentence, stale-claim NotIn) so the
  ordering cannot silently flip back (52 tests now, 9+2).
