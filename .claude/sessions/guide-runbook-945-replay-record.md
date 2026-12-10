# Session: guide lane, runbook 945 replay record (branch guide/runbook-945-replay-record)

Filed kubestellar/homebrew-tap#951 and shipped this PR against it.

- The audit found the sixth-day record's responder guidance (keep #945
  open until the 2026-12-11 all-clear) was overruled by the owner's
  14:35:01Z detector-replay close, eleven minutes after the record
  merged. No repo surface recorded the ruling.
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
