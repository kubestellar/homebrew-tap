## What changed

- `docs/slo.md`, `runbooks/scheduled-workflow-failure.md` and the
  drift suite's own docstring: the failure-signal drift gate's record
  no longer promises its verdict fires "in its own PR" unconditionally.
  Both record surfaces gain a PR-surface caveat naming the #939
  finding: the suite runs only in `validate-formulae.yml`'s
  `unit tests + drift check` job, which the dorny `detect-changes`
  filter gates on PRs, and that filter carries no
  `.github/workflows/**` entry - so a workflow-file-only PR (the
  instance-five shape the gate exists to catch) skips the job and
  merges without seeing the verdict; such a change reaches the gate
  only on the daily scheduled run or the post-merge push.
- `scripts/test_scheduled_workflow_failure_signal_drift.py`: a new
  both-directions pin (`test_pr_surface_caveat_matches_dorny_state`)
  derives the dorny filter's workflow coverage from
  `validate-formulae.yml` itself (the wiring-state family's
  convention: detection on what the filter lists, not on step names)
  and holds both docs to the matching wording - the caveat present
  while the filter omits `.github/workflows/**`, removed once a
  widening edit (or the #939 wiring) covers workflow-only diffs.

## Why

The gate's PR-time promise was unverifiable where it mattered: an
operator reading `docs/slo.md` or the runbook's "Keeping the coverage
lists honest" note would conclude an unwatched scheduled workflow
warns on its own PR, when a workflow-only diff skips the only job that
runs the suite (verified live on 2026-12-10: the dorny `any` list
matches zero entries for such a diff, and README/docs-only PRs skip
the `unit tests + drift check` job while scripts-touching PRs run
it). A present-tense coverage claim a workflow cannot honour is the
same drift the wiring-state doc-drift suites exist to catch for
canary steps. The #939 wiring half (running the two stdlib-only
scheduled-workflow suites in `actionlint.yml`'s `workflow-paths` job,
which does run on workflow-file PRs) is specced in the issue and
needs a workflows-capable lane; this record half makes the docs tell
the truth about the gap until then, and the new pin makes the
wiring PR remove the caveat in the same change instead of leaving a
stale one behind.

## Expected behavior

On this tree nothing user-visible changes: the gate still runs in
`validate-formulae.yml`, now enforcing (the rebase rides #946's
flip and #947's annotation-mode pin; the caveat wording says
"verdict", which is true in either mode). The full suite is green
(677 tests). If the #939 wiring lands without its doc edit, the
new pin fails both docs (the caveat must come out); if the docs are
reworded away from the caveat while the filter still omits
`.github/workflows/**`, the pin fails them the other way. Red-first
verified in both directions: on pristine `main` the new test fails
(neither doc carries the caveat), and against a simulated widened
dorny filter it demands the caveat's removal.
