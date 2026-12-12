## What changed

- `scripts/startup_failure_patrol.sh`: gained a `stuck-queued-count`
  mode, the detector for the run-that-never-starts class (a workflow
  run that enters `queued` and never starts: no conclusion, no jobs,
  no events), ported from kubestellar-mcp #1552 and docs #7905. No
  existing detector in this tap can see the class: the alert
  workflow's `workflow_run` arm fires only on completed events, the
  canary's patrol-liveness step counts the patrol's own runs,
  `list-runs` queries runs that concluded `startup_failure`, and the
  weekly-stale modes read the newest run's age - so a stuck run sits
  invisible in the Actions tab forever while a PR-gating workflow
  stuck this way silently blocks its merge with a pending check no
  gate can red. The mode counts runs still `queued` older than
  `STUCK_THRESHOLD_HOURS` (default 6h; this tap's queue latency is
  ~0s) over a server-side `created=*..<before>` window reading the
  Actions API's server-computed `total_count` (`per_page=1`, so a
  queue larger than any client page still counts exactly - the #846
  page-ceiling class closed by construction), prints one
  `run_count=<N>` line with gh's stderr kept out of the count
  (captured to a scratch file, passed back on success, so a gh that
  succeeds while warning cannot read as an unparsable multi-line
  total), and exits 0 whether the count is zero or non-zero (a
  non-zero count is the detected state; the alarm branch belongs to
  the caller) while a failed or unparsable query or a non-numeric
  threshold exits 1 - a dead query can never read as a clean queue.
  This tap holds zero stuck runs today (verified 2026-12-11), so the
  mode is preventive coverage for the burst shape the siblings
  recorded (a 2026-12-07 event left 7 zombies in console, 6 in docs
  and 1 in kubestellar-mcp in one 19:28Z window; console carries 36
  since 2026-03-05, all found by hand, none by a detector).
- `scripts/test_startup_failure_patrol.sh`: ten new red-first
  regression cases (s1-s10) mirroring the mcp sibling's #47-56: the
  argv shape (repo-wide runs endpoint, `status=queued`, server-side
  closed `created=*..` window, `per_page=1`), the single-line stdout
  contract, the non-zero-count-is-not-a-failure exit, the zero-count
  exit, the failed-query fatality with the diagnostic naming repo and
  window, the unparsable-total refusal, the non-numeric-threshold
  refusal, the missing-REPOSITORY refusal, the threshold override
  moving the window, and the warn-on-stderr passthrough with stdout
  exactly the count line. Verified red-first: against the pristine
  script all ten fail (23 assertion failures); with the mode they
  pass. The unknown-mode message's expected-mode list now teaches the
  new mode's name.
- `runbooks/scheduled-workflow-failure.md`: a run-that-never-starts
  record in the detection section - the class, why every existing
  detector is blind to it, the sibling zombie evidence, the mode's
  contract, the by-hand count, the triage steps for a non-zero count
  (find the run, check whether it gates an open PR, cancel it - a
  maintainer step), and the pending wiring state.
- `docs/slo.md`: a run-that-never-starts entry (script half landed,
  wiring pending) naming the class, the mode's contract, the sibling
  zombie populations and the by-hand backstop while the canary step
  that would alarm on a non-zero count stays unwired.
- `scripts/test_stuck_queued_wiring_doc_drift.py` (new): the
  wiring-state doc-drift family's sixth member, holding both docs to
  the pending state in both directions - while `alert-canary.yml`
  invokes no `stuck-queued-count` on a non-comment line, both docs
  must say the mode is not yet invoked by any workflow (anchored to
  this entry's own subject, the #892 rule); once a step invoking the
  mode lands, the not-yet wording, the SLO entry's grep diagnostic
  and the runbook's by-hand-is-the-coverage framing must all be
  dropped in the same PR. Red-first verified both directions:
  stripping either doc's pending wording fails its pin; a simulated
  executed invocation of the mode in the workflow fails four.

## The wiring half (landed in the same change)

- `.github/workflows/alert-canary.yml`: the `Check for stuck queued
  runs` step (the workflow half the folded finding specced for a
  workflows-capable lane): invokes the tested mode on every daily
  canary run with `if: always()`, reads the single `run_count=<N>`
  line with the capture-then-strip shape, exits clean on zero, and on
  a non-zero count dedups onto the stable `Workflow failure: run
  stuck in queued and never started` title through the tested
  `check-existing-issue` mode before reding the job (exit 1) so a
  detected zombie is never silent. In the same change, all three
  `check-existing-issue` reads in the canary (the two liveness steps
  and the weekly-stale step's) flip from the `| sed` pipeline to the
  capture-then-strip shape the alert workflow and the patrol use -
  the issue #974 read flip, closing the swallow under `bash -e` that
  read a dead dedup query as *no open issue* and filed a duplicate
  `workflow-failure` issue.
- The runbook's run-that-never-starts paragraph and dead-dedup
  paragraph, and `docs/slo.md`'s run-that-never-starts and
  Alert-canary dedup-read entries, flip from the pending to the wired
  wording in the same change, as both drift suites'
  (`test_stuck_queued_wiring_doc_drift.py`,
  `test_alert_canary_dedup_read_doc_drift.py`) both-directions pins
  require. Verified on the wired tree: both suites pass in the wired
  state, and the full python suite (743 tests) passes.
