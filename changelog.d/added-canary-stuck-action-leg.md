## What changed

- `scripts/workflow_failure_notify.sh`: the `canary-summary` mode gains
  a `stuck_action` record leg beside the stuck measurement legs - what
  the stuck arm DID about its window (`none` for a measured clean
  window it filed nothing about, `comment` or `issue` when it
  commented on or filed the stuck tracker), defaulting to the literal
  `unknown`, never `none`: the absent binding is not a measured
  did-nothing, the same absent-measurement polarity every leg carries.
  The run-wide `CANARY_ACTION` cannot carry this (no workflow
  expression derives it from the stuck step's filing branches), so a
  stuck run that comments on its tracker recorded `action:"unknown"`
  one second after doing it - the console #25766 record-contract
  class, this repository's 6th sibling instance (console #25766,
  docs #7932, console-kb #4197, kubestellar-mcp #1595,
  console-marketplace #1335). A shared `STUCK_ACTION_VOCABULARY`
  constant (`none|issue|comment|unknown` - no `cancel_clean`: this
  repository's stuck arm has no self-heal sweep) backs a fail-fast
  vocabulary guard and three status/action coherence guards (a clean
  status requires `none`, a stuck status requires a filing action,
  a `query_error` status requires the literal `unknown`), the same
  broken-hand-off class the status/count cross-checks reject.
- `scripts/test_workflow_failure_notify_canary_summary.sh`: case 16 -
  the absent-binding default, the measured-clean and filing records,
  the vocabulary refusal (no record emitted), the three coherence
  refusals, the unknown-status-keeps-any-action one-sided rule, and
  the fully-bound record; the byte-pins and step-summary table pins
  updated to the additive shape (37 shell tests unchanged in count;
  the file's assertions grew within its cases).
- `scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`
  (new, 5 checks): a both-directions wiring-state suite holding the
  workflow half to its recorded unwired state - while no executed
  line of `alert-canary.yml` writes or binds `STUCK_ACTION`, the
  docs must say so; the dead-write arm (a write nothing reads) is
  refused in the unwired state; the `STUCK_ACTION_WIRED` constant
  must flip in the same change that lands the wiring.
- `runbooks/scheduled-workflow-failure.md` and `docs/slo.md`: the
  stuck-action how-to-read (a `stuck_status: stuck` window with
  `stuck_action: unknown` is a missing binding, not a filed-nothing)
  and the workflow half's exact spec (the stuck step's
  `stuck_action=` writes on every non-error exit path, the summary
  step's `STUCK_ACTION` binding), each pinned to the unwired state by
  the new drift suite.
- `CONTRIBUTING.md`: suite count carried 881 -> 886.

## Why

The canary's own record could not say what its stuck arm did. The
record's per-window legs carry measurements
(`stuck_status`/`stuck_run_count`), but the run-wide `action` leg keys
on the alert-liveness window's outcome expression only - no leg says
the stuck arm commented on a tracker, filed one, or filed nothing.
Every sibling fixed exactly this through its own ordinary finding
(console #25766 via #25765, docs #7932 via #7937, console-kb #4197 via
#4198, kubestellar-mcp #1595 via #1597, console-marketplace #1335 via
the folded #1350); this repository's instance is the 6th, verified
live: every canary run's record reads `"action":"unknown"` while the
stuck step's dedup-and-file branch sits unwritten in the summary
step's env map.
