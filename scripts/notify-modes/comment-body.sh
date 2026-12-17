# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# comment-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `comment-body` case arm, and the contract docs moved with it.
# Required env vars (mirroring the workflow_run event context):
#   WORKFLOW_NAME   - e.g. "Fuzzing"
#   RUN_ID          - e.g. "123456789"
#   RUN_URL         - e.g. "https://github.com/.../actions/runs/123456789"
# issue-body also uses:
#   WORKFLOW_FILE   - e.g. ".github/workflows/fuzz.yml"
# Optional for comment-body / issue-body:
#   FAILED_JOBS     - comma-joined failed job names; omitted row if unset/empty.
#   NOW             - override the timestamp line (used by tests); defaults
#                     to the current UTC time.

  require WORKFLOW_NAME
  require RUN_ID
  require RUN_URL
  # WORKFLOW_NAME and FAILED_JOBS are escaped (#847): both can carry
  # markdown metacharacters (a workflow `name:` key and an Actions job
  # name permit backticks, pipes, brackets, & and angle brackets), and
  # this body feeds the same auto-filed workflow-failure issues the
  # patrol's #836 fix protects. RUN_ID/RUN_URL come from the API and
  # are inert.
  printf '**Still failing** — `%s` failed again.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
  printf -- '- **Run:** [#%s](%s)\n' "$RUN_ID" "$RUN_URL"
  printf -- '- **Time:** %s\n' "$now"
  if [ -n "${FAILED_JOBS:-}" ]; then
    printf -- '- **Failed jobs:** `%s`\n' "$(md_escape_field "$FAILED_JOBS")"
  fi
