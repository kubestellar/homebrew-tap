## What changed

- `CONTRIBUTING.md`'s "Sign-off and review" section gained a
  "PRs from forks: workflows await maintainer approval" subsection:
  GitHub gates fork-PR workflow runs for first-time contributors until
  a maintainer approves them, so those PRs' Checks tab shows
  `Homebrew CI`, `Validate Formulae`, `CodeQL Analysis`, and
  `Copilot DCO` in the `action_required` state instead of running.
  The subsection says what the state means, how a maintainer starts
  the runs (PR page -> Checks -> the awaiting workflow ->
  "Approve and run"), that a new push can re-arm the gate, and that
  the required checks cannot report before the approval - so a fork
  PR's checks sitting unstarted is this gate, not broken CI.

## Why

PR #860 (a fork PR from a first-time contributor) has had all four
`pull_request` workflows sit `action_required` on every head commit
since 2026-12-05 (12 runs across three heads, each push re-arming the
gate), and the contributor asked for the approval click four times in
PR comments. Nothing in the repository told either side what the state
was: `action_required` is GitHub's first-contribution fork gate, not a
CI failure, and the required merge contexts cannot start until it is
approved. The gap is documentation only - no workflow edit is wanted,
matching the runbook's no-workflow-churn rule while the
sibling-correlated `pull_request_target` burst is live.
