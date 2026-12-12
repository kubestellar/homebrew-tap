## What changed

- `docs/slo.md`: three passages still described landed wiring as
  pending after PR #972 flipped the drift-pinned clauses. The
  Alert-canary health entry opened "will have the matching
  structured-summary record ... once the workflow step that invokes it
  lands" and carried two more "will carry" / "once the record is
  wired" hedges; the weekly-liveness entry said the canary watches the
  alert workflow "and, once the #837 wiring lands, the patrol"; and the
  canary entry's watchdog sentence was a garbled fragment ("no
  structured record once the patrol's lands") that reads as a
  broken edit of an already-pending sentence. All five sites now state
  the landed state (the step exists in `alert-canary.yml` and the
  patrol-liveness step landed with #837's merge `ad002f0`), and the
  garbled sentence is repaired into a readable past-tense claim.

## Why

The wiring-doc drift suites pin only two exact clauses per entry - the
"not yet invoked by any workflow" sentence and the grep-only-the-test-
suite diagnostic - so a wiring PR that flips those two while leaving
the surrounding future-tense scaffolding (entry-opening "will have ...
once ... lands", "will carry", "once the record is wired", "once the
#837 wiring lands") passes every gate while the entry still teaches
that the record does not exist yet. A reader of `docs/slo.md` today
learns that the canary's own outcome record and the patrol's liveness
coverage are still to come, when both landed on 2026-12-11 (#972
merged 20:13Z, #837's wiring #968 merged 15:15Z). The drift suites
stay green both before and after this change (the flipped clauses they
pin are untouched); this is prose accuracy, not a wiring change.
