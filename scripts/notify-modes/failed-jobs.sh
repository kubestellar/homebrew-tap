# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# failed-jobs mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `failed-jobs` case arm, and the contract docs moved with it.
# failed-jobs mode uses (called by the single `Fetch failed jobs` step in
# .github/workflows/scheduled-workflow-failure-issue.yml, which previously
# inlined the same `gh run view … --jq …` snippet twice):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   RUN_ID          - e.g. "123456789"
# failed-jobs prints the comma-joined names of jobs whose conclusion is
# "failure" for that run, or the empty string if `gh run view` errors
# (matching the `2>/dev/null || echo ""` swallow-on-error contract the
# workflow already relies on so the follow-up step is not blocked).

  require REPOSITORY
  require RUN_ID
  # Preserve the contract of the snippet formerly inlined (twice,
  # byte-identically) in scheduled-workflow-failure-issue.yml's
  # `Fetch failed jobs for comment` / `Fetch failed job details` steps:
  # swallow any `gh run view` failure to an empty string so the calling
  # workflow step keeps its exit-0 contract and downstream steps still run.
  #
  # Unlike the snippet it replaced, a `gh` failure is still logged (to
  # this script's own stderr, which the calling workflow step does not
  # redirect) instead of being fully discarded via `2>/dev/null`. Before
  # this, a `gh run view` failure here (auth hiccup, rate limit, API
  # outage) left no trace at all: the comment/issue body would just
  # silently omit the "Failed jobs" row with nothing in the CI log
  # explaining why.
  if ! jobs_output=$(gh run view "$RUN_ID" \
    --repo "$REPOSITORY" \
    --json jobs \
    --jq '[.jobs[] | select(.conclusion == "failure") | .name] | join(", ")' \
    2>&1); then
    echo "workflow_failure_notify.sh: failed-jobs: gh run view failed for repo=$REPOSITORY run=$RUN_ID: ${jobs_output}" >&2
    echo ""
  else
    printf '%s\n' "$jobs_output"
  fi
