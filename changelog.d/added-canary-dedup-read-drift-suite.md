## What changed

- `runbooks/scheduled-workflow-failure.md`: the dead-dedup-query triage
  paragraph no longer claims the canary shares the
  failed-query-is-fatal contract. The alert workflow and the patrol read
  the tested `check-existing-issue` mode with a plain capture, so the
  mode's exit 1 reds their jobs - but the canary's two liveness steps
  strip the mode's `issue_number=` line through a `| sed` pipeline, and
  under a GitHub `run:` block's default `bash -e` (no pipefail) a
  pipeline's status is the last command's, so `sed`'s 0 swallows the
  mode's exit 1 (the exact swallow the run-count read in the same step
  was reworked away from in PR #849). A new pending paragraph states
  what actually happens in the canary on a dead dedup query: it reads
  as no-open-issue, the step files a duplicate `workflow-failure`
  issue for an alarm an open issue already tracks, and the run still
  exits 1 - a red run that DID file, the inverse of the
  nothing-was-filed contract the paragraph above it teaches.
- `docs/slo.md`: the Alert-canary health entry now states the dedup
  read's pending state rather than implying the mode's
  failed-query-is-fatal policy reaches the canary.
- `scripts/test_alert_canary_dedup_read_doc_drift.py` (5 checks, new
  suite): pins both docs to `alert-canary.yml`'s actual read shape, in
  both directions - while a canary step still pipes `check-existing-issue`
  into `sed`, the runbook's pending paragraph and the SLO entry's
  pending clause must stay (red-first verified: all five checks fail
  against the pre-change docs); once every read is a plain capture
  (verified against a simulated flip), both pending clauses must drop
  in the same PR that flips the reads. Detection keys on the read
  shape itself (a command substitution piping the mode into `sed`), so
  any future read that reintroduces the swallow re-arms the pending
  branch.

## Why

The `check-existing-issue` mode gained its failed-query-is-fatal policy
on 2026-12-08 (exit 1 on a dead `gh issue list`, never `exists=false`),
and the runbook's triage paragraph landed in the same change teaching
that a red run with `gh issue list failed` in its step log filed
nothing. That contract holds for the two workflows whose steps capture
the mode's output into a variable, but the canary's two liveness steps
read the same mode through a `sed` pipeline, and without pipefail the
pipeline returns `sed`'s 0 - the mode's exit 1 never reaches the step.
The two canary steps therefore kept the exact silent branch the policy
was written to close, and the runbook's triage guidance for them is
inverted: an on-call reader who hits a dead canary dedup query during
an API incident (the moment several workflows fail together) is told
nothing was filed, while the step has just filed a duplicate
workflow-failure issue. The workflow-file fix (flipping the two reads
to the capture-then-strip shape the sibling workflows use) needs a
workflows-capable lane; this change lands the record half - the honest
docs plus the both-directions pin - so the flip PR has a contract to
satisfy and the gap is not invisible until then.
