# Session note: ops/canary-liveness-wiring-orphaned (finding + guard suite for the orphaned #1136 workflow half), 2026-12-19 (operations)

Per-PR session note; do not append to shared notes files.

## Context

Rotation pick: tap (least recently covered for delivery, per the
mcp-1743/1744 note's stamp table: tap 08:10Z Dec 18 vs console/kb/cmkt/
docs/mcp all Dec 19). Checkout /tmp/tap-ops, fresh clone on main d103e10.

## The find: PR #1137's merge orphaned its own workflow half

The standing watch from the tap-1132 note: PR #1134 head moved
15aa8ae -> a2adeec0 (two comment-only/doc-only commits). Re-verified
at the new head (third-lane re-verification is worth a full session,
the #1121/#1132 lesson):

- Trial merge onto current main d103e10: clean, no conflicts.
- Full battery on the merged tree: 1210 py, coverage 100% (2118/822),
  42/42 shell suites (#1137's canary-liveness suite is the 42nd),
  jscpd 0, all workflow gates OK, formula currency OK, count-drift
  green at 1210.
- Live: incident window (NOW=2026-07-02, 96h) run_count=9; current
  window run_count=0. Both match the prior record.
- Delta 15aa8ae..a2adeec0 touches only canary-summary.sh comments,
  CHANGELOG wording, and the session note - no pin-bearing file.

The #1133/#1134 overlap re-read at current heads: still the same four
conflicting files (CHANGELOG, CONTRIBUTING, startup_failure_patrol.sh,
test_startup_failure_patrol.sh), both orders mechanically resolvable.
#1133 alone trial-merges clean onto d103e10 (main's #1137 moved the
canary-liveness files it also carries, but auto-merges).

## The finding (filed as the new issue)

PR #1137 merged as d103e10 13:28:44Z and its squash (repo setting
squash_merge_commit_message=COMMIT_MESSAGES) carried commit f6b7835's
`Closes #1136` footer, so GitHub closed #1136 at 13:30:46Z. But the
issue's workflow half - the `Check alert canary ran in last 24h` step
in startup-failure-patrol.yml - landed NOWHERE: verified absent from
main, absent from all 94 remote branches, absent from both open PR
branches. The tested canary-liveness-count/canary-liveness-body modes
are invoked by nothing; the exact-replacement spec survives only on
the closed issue body and a folded comment on dedupe #1135. The
dedupe checklist's own #1136 row predicted exactly this ("accept the
auto-close ... leaves the workflow half's exact-replacement spec ...
living on a closed issue") but carried no row to track the remedy.

## The delivery (script/test/doc half; the workflow half stays parked)

Branch ops/canary-liveness-wiring-orphaned:

1. scripts/test_canary_liveness_wiring_doc_drift.py (new, 5 tests):
   the fifth wiring-state drift suite, pinning the canary-liveness
   coverage claim to startup-failure-patrol.yml's actual state, both
   directions. Anchored pins (the #892/#884 lesson): SLO "The
   workflow half is unwired (this repository's lanes cannot push";
   runbook "The workflow half is not yet wired** (this repository's
   lanes cannot push". Wired branch requires the host-step name in
   both docs. By-hand backstop must stay while unwired; both docs
   must keep linking #1136 (the closed issue remains the spec's only
   home).
2. scripts/lib_wiring_doc_drift.py: read_patrol_wiring_state (the
   fifth family reader; PATROL_WORKFLOW constant), same
   comment-does-not-wire rule.
3. CONTRIBUTING.md: 1209 -> 1214 (the suite's 5 tests; live
   unittest_summary 1214).
4. CHANGELOG fragment added + folded.

Red-first verified both directions: step injected without doc flip ->
2 failures (slo+runbook pending pins); docs flipped to wired voice
without the step -> 2 failures; pristine tree -> 5/5 OK.

Full battery on the branch: 1214 py (1199 passed + 15 skipped via
pytest; unittest discovery 1214), coverage gate 100% (2122 stmts, 822
branches - the 4 new stmts are the lib reader), 42/42 shell suites,
jscpd 0 at baseline 0 (first draft cloned the patrol suite's
docstring tail; reworded), count-drift green at 1214, changelog
--check clean, all 8 workflow gates OK, formula currency OK,
validate_formulae 3/3.

## Overlap notes for reviewers

- vs PR #1133 (arch/patrol-mode-split): shared files CHANGELOG.md and
  CONTRIBUTING.md only. #1133's CONTRIBUTING hunk rewrites the same
  count line (1212 after its +3); whichever lands second recomputes
  (mine 1214+3=1217, or theirs 1212+5=1217 - both land on 1217 if
  both merge). My suite greps the PATROL workflow file, which #1133
  splits into scripts/patrol-modes/ - the workflow FILE is untouched
  by #1133 (only actionlint.yml), so the reader's state read is
  unaffected; the startup_failure_patrol.sh greps in my suite's
  state-decided test anchor on the workflow's invocation of its own
  script, unchanged by the split.
- vs PR #1134 (event-caller widening): shared files CHANGELOG.md and
  CONTRIBUTING.md only (same count-line arithmetic; #1134 writes
  1210, second rebase recomputes).

## Watches for the next session

1. The new issue's workflow half: parked for a workflows-capable lane
   (scanner/telemetry). The exact step YAML rides the issue body.
2. PR #1134 / #1133 merge order (the four-file mechanical rebase,
   documented on dedupe #1135).
3. mcp Sunday Dec 20 05:00 UTC release; kb Monday Dec 21 07:30 UTC
   freshness filing; CodeQL/Scorecard Monday Dec 21 04:00/06:00 UTC
   (standing).
4. Rotation: tap covered this session (Dec 19 ~15:30Z). Next least
   recently covered for delivery: cmkt (11:29Z Dec 19 PR open), then
   check tap PR #1472-analogue merge states.

## Final delivery state (added after note storage)

- Issue create (the fresh tracker the eighth pass's re-file row asks
  for) was CONSOLIDATED by the relay into dedupe #1135 (reason
  `component:alert-canary.yml`; the kb #4347 lesson repeated). The
  full body was NOT auto-posted as a folded comment this time, so it
  was posted by hand as a hive-finding-folded comment at 15:25:03Z,
  framed as the split-out body for the maintainer.
- PR #1138 OPENED 15:26:59Z, all CI green (unit tests + drift check
  SUCCESS at ~15:32Z, brew-ci gate, lint shell scripts, lint
  workflows, both Analyze jobs, path filters, Verify PR Title, Emit
  CI-observability summary, dco; tide PENDING review - the expected
  terminal state for an agent PR). Two PR-open attempts were REFUSED
  first ("title claims workflow but diff contains no workflow file"):
  the relay's title-vs-diff guard rejects the WORD "workflow" in a
  title whose diff carries no .github/workflows/ file. Lesson: a
  drift-suite PR about a workflow's wiring state must not say
  "workflow" in the title; "the patrol's actual wiring state" passes.
- Delivery record posted on #1135 at 15:33:31Z.
- Branch: ops/canary-liveness-wiring-orphaned @ f73e9cf (before this
  note update), one commit on main d103e10, 5 files +414/-2.
- Never merged; tide + maintainer review owns that.
