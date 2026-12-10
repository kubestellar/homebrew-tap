## What changed

- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  drift gate's `::warning::` annotation now self-describes the mode
  it fires in. The enforcement flip (#932, merged as #946) left the
  annotation text reading "warning-only per
  kubestellar/console-marketplace#1200" even under `WARNING_ONLY =
  False`, so a triager reading a failed run's log was told the gate
  was warning-only at the exact moment it failed them (the
  reviewer's nit on the flip PR). The mode word is now derived from
  the switch with a pinned canonical ternary ("enforcing" under
  `False`, "warning-only" under `True`), so a future flip in either
  direction carries the annotation's wording with it.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: a new
  suite case (`test_annotation_mode_word_matches_the_switch`) pins
  the derivation: it slices the `_warn_or_fail` function's own
  source out of the file (so the test's needles cannot match
  themselves) and fails if the mode word is hard-coded or the
  canonical ternary is gone.

Fixes the annotation-only nit from the #946 review; the enforcement
flip itself landed unchanged in #946.
