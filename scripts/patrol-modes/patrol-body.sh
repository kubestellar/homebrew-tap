# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# patrol-body mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `patrol-body` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh patrol-body
#     Renders the markdown body for the burst issue from the TSV on
#     stdin (the output of list-runs): the lookback window, the run
#     count, the run table, and the runbook link. Used for both the
#     new-issue and the comment-on-existing paths, like
#     workflow_failure_notify.sh's comment-body/issue-body.

require REPOSITORY
printf '## pull_request_target startup_failure burst\n\n'
printf 'The scheduled Actions-API patrol found `pull_request_target` workflow runs that concluded `startup_failure` in the last %s hours.\n\n' "$lookback_hours"
printf '| Detail | Value |\n'
printf '|--------|-------|\n'
printf '| **Repository** | `%s` |\n' "$REPOSITORY"
printf '| **Detected** | %s |\n' "$now"
if [ -n "${PATROL_RUN_URL:-}" ]; then
  printf '| **Patrol run** | %s |\n' "$PATROL_RUN_URL"
fi
printf '\n'
run_count=0
branch_summary=""
while IFS="$(printf '\t')" read -r run_id wf_name created_at branch; do
  [ -n "$run_id" ] || continue
  if [ "$run_count" -eq 0 ]; then
    printf '| Run | Workflow | Created | Branch |\n'
    printf '|-----|----------|---------|--------|\n'
  fi
  # wf_name and branch are escaped (#836): both can carry markdown
  # metacharacters, and branch is attacker-chosen via a PR source
  # branch. run_id and created_at come from the API and are inert.
  printf '| [%s](https://github.com/%s/actions/runs/%s) | %s | %s | `%s` |\n' \
    "$run_id" "$REPOSITORY" "$run_id" "$(md_escape_field "$wf_name")" \
    "$created_at" "$(md_escape_field "$branch")"
  run_count=$((run_count + 1))
  # No grep -q here (SIGPIPE race under pipefail, the class #907
  # filed for the test library's assert helpers): grep -q exits at
  # the first match while printf is still writing, so on a large
  # branch_summary the writer takes SIGPIPE (141), pipefail fails
  # the pipeline with the needle PRESENT, and the branch is
  # appended a second time - inflating branch_count below. grep
  # without -q reads all stdin, so the writer can never race it;
  # exit-status semantics are identical.
  if ! printf '%s\n' "$branch_summary" | grep -xF "$branch" >/dev/null; then
    branch_summary="${branch_summary}${branch}
"
  fi
done
branch_count="$(printf '%s' "$branch_summary" | grep -c .)"
printf '\n**%s run(s) across %s branch(es).**\n\n' \
  "$run_count" "$branch_count"
printf 'Follow the [incident-class section of the Scheduled Workflow Failure runbook](https://github.com/%s/blob/main/runbooks/scheduled-workflow-failure/incident_class_correlated.md): verify the burst signature, corroborate against sibling repositories before assuming a repo-local cause, and do not change any `.github/workflows/` file in response to a sibling-correlated burst.\n\n' "$REPOSITORY"
printf -- '---\n'
printf '*This issue was automatically created by the startup-failure patrol workflow.*\n'
