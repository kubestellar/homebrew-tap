## What changed

- `scripts/check_burst_tracker_closes.py`: `classify_close` now
  recognizes the owner-ruling close shape (#906's root-cause close,
  #945's detector-replay close) beside the clean-window all-clear: a
  close whose tracker timeline carries a comment authored by the
  repository owner (the API's `author_association`
  `OWNER`/`MEMBER` field, now passed through with the body and the
  author login in `audit_repository`'s comment shaping) reads as
  compliant with the ruling named in its reason (`OK - owner-ruling
  close: the repository owner's evidence comment (...) is on the
  timeline`). A new exported pure half, `select_ruling_evidence`,
  finds the first OWNER/MEMBER comment; bot and outside comments
  (association `CONTRIBUTOR`/`NONE`, the shape every premature close
  in the class took) return nothing, so the ruling cannot be
  self-granted by the agent lanes that comment on these trackers
  daily. The all-clear heading keeps precedence (a timeline with both
  reads as an all-clear close), the per-close-event walk names the
  ruling on every verdict it satisfies (#906's collateral Dec-8 close
  now also reports OK with the ruling applied), and `--selftest`
  gained the owner-ruling fixture.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `OwnerRulingCloseTests` class (6 pure cases: the compliant verdict
  with the ruling named, the self-grant guard, the all-clear
  precedence, `select_ruling_evidence`'s find and miss, the MEMBER
  association, the per-close-event application on a reopened
  tracker), a new `OwnerRulingAuditWalkTests` class (2 in-process
  live-walk cases: the OK form end to end with the association
  pass-through, and the violation that stays when the owner
  association is stripped), and the selftest fixture verdict pinned.
  Red-first verified: 4 of the 6 pure cases and the live-walk OK case
  fail against the pristine script and shaping.
- `runbooks/scheduled-workflow-failure.md`: both dated records that
  rule the owner closes expected (#906 in the fifth-day record, #945
  in the 2026-12-10 second record) now say the audit has learned to
  read that ruling from the evidence itself, with the OK form, the
  association it keys on and the self-grant guard stated; the
  Closing-the-Loop audit bullet carries the second compliant shape
  beside the all-clear, and the measured summary line is updated
  (`4 tracker(s), 7 close(s), 4 contract violation(s)` on this tap:
  the three owner-ruled close events report OK across two trackers
  (#945's one close, #906's two - the ruling applies to both its
  closes), the four collateral closes stay violations).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: the two
  ruling pins follow the records' past-tense forms, and three new
  tests hold the recognition (the fifth-day sentence, the second
  record's OK form, association key and self-grant guard) so a fresh
  `--audit` run printing OK for #906/#945 has its cause recorded.

## Why

The runbook ruled both owner closes "expected VIOLATION" and left the
reinterpretation to the reader: every fresh `--audit` run (the patrol
workflow runs it daily) re-printed
`#945 closed 2026-12-10T14:35:01Z: VIOLATION` and
`#906 closed 2026-12-09T15:40:13Z: VIOLATION` against a runbook that
says those exact lines are expected - the audit's own output
contradicted its recorded contract on every run, and a responder
reading the audit line first had no way to know the ruling applied
without reading two dated runbook records. The evidence the rulings
rest on is already on each tracker's timeline (#906: the owner's
15:40:09Z `Fixed:` comment; #945: the 14:34:59Z closing comment one
second before the close), and the audit's comment read already
fetches the field that identifies it, so the audit can read the
ruling from the evidence it already has rather than from a
hand-maintained exemption list. The association field is also the
self-grant guard: bots and outside contributors never carry it, so
the recognition cannot weaken the audit for the closes that actually
violated the contract (the four collateral closes on #867/#890 stay
violations). Measured live after the change:
`4 tracker(s), 7 close(s), 4 contract violation(s)` (was 7
violations), with the three owner-ruled close events (two trackers)
carrying the ruling in their reason strings.

Issue #953 follow-on (the audit half of the replay-close ruling the
runbook's 2026-12-10 second record documents).
