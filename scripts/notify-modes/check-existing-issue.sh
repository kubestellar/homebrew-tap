# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# check-existing-issue mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `check-existing-issue` case arm, and the contract docs moved with it.
# check-existing-issue mode uses (called by the `Check for existing open
# issue` step in .github/workflows/scheduled-workflow-failure-issue.yml,
# by the same-titled step of startup-failure-patrol.yml, and inline by
# alert-canary.yml — which previously inlined the same
# `gh issue list … --jq …` dedup snippet untested):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   WORKFLOW_NAME   - e.g. "Fuzzing"
#   GH              - override the gh binary (used by tests)
# check-existing-issue prints two lines, mirroring the step's
# $GITHUB_OUTPUT contract:
#   exists=true|false
#   issue_number=<N>        (second line only when exists=true)
# It searches open issues labeled "workflow-failure" whose title is
# exactly "Workflow failure: <WORKFLOW_NAME>" (the `--search` full-text
# query narrows the candidate set; the `select(.title == …)` jq filter
# then enforces an exact match so a workflow name that is a substring of
# another, e.g. "CodeQL" vs. "CodeQL Analysis", cannot dedup onto the
# wrong issue). A failed `gh issue list` query is FATAL: exit 1 with a
# diagnostic on stderr, never an `exists=false` line — the exact
# failed-query-is-fatal policy canary-run-count established for its own
# query. Before this, a dead dedup query (auth hiccup, rate limit, API
# outage) read as "no open issue" in all three calling workflows: the
# alert workflow and the patrol each filed a duplicate tracker for a
# burst already being tracked, and the canary opened a second
# workflow-failure issue for an alarm already filed — the silent branch
# was the empty-`$existing` path, which the plain unredirected command
# substitution handed to on any gh failure.

  require REPOSITORY
  require WORKFLOW_NAME
  # A dead dedup query must read as a dead dedup query, never as
  # "no open issue": the plain command substitution below handed gh's
  # failure (auth hiccup, rate limit, API outage) to the empty-
  # $existing branch — exists=false, exit 0 — in every calling
  # workflow, so the alert workflow and the patrol each filed a
  # duplicate burst tracker for a burst one open tracker was already
  # tracking, and the canary opened a second workflow-failure issue
  # for an alarm it had already filed. The capture-into-variable
  # shape (stderr merged into the captured text on failure, like
  # list-runs, but kept separate on success via a scratch file, like
  # canary-run-count: a successful query that warns on stderr must
  # not pollute the issue_number line) makes the failure fatal here,
  # the same failed-query-is-fatal policy canary-run-count,
  # patrol-canary-run-count, weekly-stale and list-runs already
  # enforce for their queries.
  gh_bin="${GH:-gh}"
  gh_stderr="$(mktemp)"
  trap 'rm -f "$gh_stderr"' EXIT
  search_title="Workflow failure: ${WORKFLOW_NAME}"
  export SEARCH_TITLE="$search_title"
  if ! existing="$("$gh_bin" issue list \
    --repo "$REPOSITORY" \
    --state open \
    --label "workflow-failure" \
    --search "in:title \"${search_title}\"" \
    --json number,title \
    --jq '.[] | select(.title == env.SEARCH_TITLE) | .number' \
    2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: check-existing-issue: gh issue list failed for repo=${REPOSITORY} workflow=${WORKFLOW_NAME}: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  # gh warned but succeeded: keep the warning visible in the calling
  # workflow's log (stderr passes through untouched by command
  # substitution) while stdout keeps the two-line $GITHUB_OUTPUT
  # contract — a successful-but-warned query cannot corrupt the
  # issue_number line the workflow strips with sed.
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  if [ -n "$existing" ]; then
    printf 'exists=true\n'
    printf 'issue_number=%s\n' "$existing"
  else
    printf 'exists=false\n'
  fi
