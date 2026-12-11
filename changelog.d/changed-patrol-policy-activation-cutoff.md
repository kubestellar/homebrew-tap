## What changed

- `scripts/startup_failure_patrol.sh`: `list-runs` resolves a burst
  cutoff and drops every run created before it, in the
  console-#25668 order (the earliest active enabling policy's
  `created_at` from `repos/<owner>/<repo>/actions/policies`, then the
  `POLICY_CUTOFF` env override, then the recorded activation instant
  `2026-12-09T15:27:20Z`). The policies endpoint answers the 403
  shape the repository token gets live, so the fallback is loud on
  stderr, never silent; a malformed `POLICY_CUTOFF` exits 1 instead
  of widening the window; epoch 0 legitimately disables the cutoff
  for the window-filter tests. A window holding only pre-policy runs
  now reads as a clean window, so the #945-class re-filing (settled
  history counted as current failure) resolves instead of re-filing.
- `scripts/test_startup_failure_patrol.sh`: five new test groups
  (drop-pre-policy/keep-post-policy, all-pre-policy clean window,
  disallowing-policy no-cutoff arm, 403 and recorded-default
  fallbacks, malformed-override refusal); the stub helpers answer the
  policies endpoint with the 403 shape so the window-filter tests
  keep their semantics, and the existing lookback-pinning cases set
  `POLICY_CUTOFF` to the epoch to stay pinned on the lookback.
- `runbooks/scheduled-workflow-failure.md`: a dated record of the
  cutoff's contract (the owner's named detector follow-up, now
  implemented), after the 2026-12-10 second record.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: five new
  drift pins hold the record, the shared activation instant in both
  the runbook and the script's `DEFAULT_POLICY_CUTOFF_ISO`, and the
  SLO doc's companion entry.
- `docs/slo.md`: the burst-class SLI now counts "at least one
  post-policy `startup_failure` before filing".

## Why

The 2026-12-10 patrol slot filed #945 over 22 pre-recovery-tail runs
(the newest the 14:54:44Z Dec-9 run the fifth-day record already
named), all created before this repository's Actions policy 28097
re-allowed `pull_request_target` at ~15:38 UTC on Dec 9: settled
history counted as current failure. The owner closed the tracker as
detector replay and named the follow-up - "ignore runs older than the
policy's activation" - as tracked separately. The canonical
implementation landed in kubestellar/console#25668, whose
sibling-sync list names this repository; kubestellar-mcp#1553 and
console-marketplace#1284 ported it to their shell copies. This is
this repository's port: the same resolution order, the same loud
fallbacks, and the same refusal contract, so the six patrol copies
agree on what counts as a burst.
