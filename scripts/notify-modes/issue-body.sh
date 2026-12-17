# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# issue-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `issue-body` case arm, and the contract docs moved with it.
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
  require WORKFLOW_FILE
  # Same escaping rule as comment-body (#847); WORKFLOW_FILE comes
  # from the Actions API's run path and is repo-maintained like the
  # other two fields.
  printf '## Workflow Failure\n\n'
  printf 'The **%s** workflow failed.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
  printf '| Detail | Value |\n'
  printf '|--------|-------|\n'
  printf '| **Workflow** | `%s` |\n' "$(md_escape_field "$WORKFLOW_NAME")"
  printf '| **Run** | [#%s](%s) |\n' "$RUN_ID" "$RUN_URL"
  printf '| **File** | `%s` |\n' "$(md_escape_field "$WORKFLOW_FILE")"
  printf '| **Time** | %s |\n' "$now"
  if [ -n "${FAILED_JOBS:-}" ]; then
    printf '| **Failed jobs** | `%s` |\n' "$(md_escape_field "$FAILED_JOBS")"
  fi
  printf '\n### Next Steps\n'
  printf '1. Check the [failed run](%s) for error details\n' "$RUN_URL"
  printf '2. Follow the [Scheduled Workflow Failure runbook](https://github.com/kubestellar/homebrew-tap/blob/main/runbooks/scheduled-workflow-failure.md)\n'
  printf '3. Fix the underlying issue\n'
  printf '4. **Do not close** this issue until the workflow passes on `main`\n\n'
  printf -- '---\n'
  printf '*This issue was automatically created by the scheduled workflow failure monitor.*\n'
