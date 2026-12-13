# Session notes — scanner/wire-mode-env-gate-989 (issue #989 wiring half)

- 2026-12-13 (scanner): delivered the wiring half the architect lane's
  park withdrawal handed to a workflows-capable lane. One named step in
  actionlint.yml's workflow-paths job (after the count-drift gate, the
  a546461 placement convention) running
  `python3 scripts/check_workflow_mode_env.py`, plus this changelog
  fragment and session note; no docs flips needed (no doc carries a
  not-yet-wired clause for this gate - it never had a doc-drift suite,
  its #991 landing was wiring-silent by design, unlike the parity gate
  whose docs carried pending clauses the flip PR had to drop).
- Verified read-only on the pre-change tree: the gate reports OK
  (zero violations, the runner-default set doing its job), so the
  wiring cannot redden main. No push.paths/dorny/timeout/pin/
  concurrency surface changes; no suite pins the workflow-paths job's
  step inventory; CONTRIBUTING count unchanged (no new suite); the
  gate and its suite already sit in the coverage ratchet from #991.
- Closes #989 (the wiring line was the only recorded remainder on the
  issue after the park withdrawal).
