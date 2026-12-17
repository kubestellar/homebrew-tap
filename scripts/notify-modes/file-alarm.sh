# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# file-alarm mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `file-alarm` case arm, and the contract docs moved with it.
#
# file-alarm mode uses (issue #1084's script half: the alarm-filing
# decision shared by the 7 inline `if [ -n "$EXISTING" ]; then gh
# issue comment ... else gh label create ... gh issue create ... fi`
# blocks across alert-canary.yml, startup-failure-patrol.yml and
# scheduled-workflow-failure-issue.yml):
#   REPOSITORY       - e.g. "kubestellar/homebrew-tap"
#   WORKFLOW_NAME    - the detector's workflow name (the dedup search
#                      key, same as check-existing-issue)
#   TITLE            - the full tracker title, e.g. "Workflow failure:
#                      Fuzzing" (the dedup matches the exact title)
#   BODY             - the alarm body (rendered by the caller's own
#                      body mode; file-alarm does not render bodies)
# Optional:
#   GH               - override the gh binary (used by tests)
#   LABEL_DESCRIPTION - override the label's description (the one
#                      inline copy that differed, the stuck arm's)
#   COMMENT_BODY     - per-branch body override for the comment arm
#                      (issue #1092 slice C's script half: a caller
#                      whose two branches render DIFFERENT bodies -
#                      scheduled-workflow-failure-issue.yml renders
#                      comment-body vs issue-body - passes BODY as the
#                      shared default plus these overrides instead of
#                      pre-branching the call itself)
#   ISSUE_BODY       - per-branch body override for the create arm
#                      (same shape as COMMENT_BODY)
# file-alarm performs the dedup (this script's own
# check-existing-issue query, failed-query-is-fatal), then either
# comments on the existing tracker or ensures the workflow-failure
# label and files a new issue, printing `action=comment` or
# `action=issue` on stdout AHEAD of the gh call it describes (the
# #1028 write-ahead rule, now assertable by a suite), plus
# `issue_number=<N>` on the comment branch (the caller's own body
# mode may reuse it). It exits 0 after a successful filing either way
# — the alarm polarity (exit 1 after filing) belongs to the calling
# step, exactly as it does for the inline blocks it replaces; a dead
# dedup query exits 1 with NO action line, the failed-query-is-fatal
# policy #972/#974 established for the dedup half.


  # The alarm-filing decision half of the detector contract (issue
  # #1084's script half): every detector workflow's alarm branch
  # carries the same `if [ -n "$EXISTING" ]; then gh issue comment
  # ... else gh label create ... gh issue create ... fi` block, 7
  # near-identical inline copies across alert-canary.yml (5),
  # startup-failure-patrol.yml (1) and scheduled-workflow-failure-
  # issue.yml (1), while every other half of the same contract
  # (query, body render, dedup, record) is a tested mode of this
  # script. The write-ahead discipline those blocks hand-copy (the
  # action line must precede the gh call it describes, #1028's rule)
  # is exactly where #1082 fired: the alert-failure step's inline
  # block wrote alert_failure_status on one arm only. This mode puts
  # the shared decision in one place a suite can pin.
  require REPOSITORY
  require WORKFLOW_NAME
  require TITLE
  require BODY
  # Per-branch body overrides (issue #1092 slice C's script half):
  # ${VAR:-"$BODY"} keeps BODY the required shared default - a caller
  # that sets neither override keeps the pre-extension single-body
  # behaviour byte-for-byte - while a caller whose branches render
  # different bodies (the scheduled-workflow-failure-issue.yml shape)
  # can delegate the branch choice instead of pre-branching the alarm
  # call. Plain defaults, not require: the overrides are optional per
  # the contract docs above.
  comment_body="${COMMENT_BODY:-"$BODY"}"
  issue_body="${ISSUE_BODY:-"$BODY"}"
  gh_bin="${GH:-gh}"
  # The dedup half is this script's own check-existing-issue mode
  # (its failed-query-is-fatal policy and its
  # successful-but-warned-query stream separation are the contracts
  # #972/#974 landed; re-invoking the mode keeps one query block,
  # one stderr policy and one dedup suite). Under this script's
  # `set -uo pipefail` the command substitution propagates the
  # mode's exit 1 on a dead query, so a dead dedup query fails this
  # mode with no action line — never falls into the create branch
  # the way the inline blocks' plain capture-then-test shape
  # allowed before that fix.
  existing_output="$(REPOSITORY="$REPOSITORY" WORKFLOW_NAME="$WORKFLOW_NAME" "$repo_root_notify/scripts/workflow_failure_notify.sh" check-existing-issue)" || exit 1
  existing="$(printf '%s\n' "$existing_output" | sed -n 's/^issue_number=//p')"
  if [ -n "$existing" ]; then
    # Write-ahead (#1028's rule, now testable): the action line
    # names what this branch is about to do, so the caller's
    # $GITHUB_OUTPUT write ordering survives into its record even
    # if the gh call below fails (#1019's lesson).
    printf 'action=comment\n'
    printf 'issue_number=%s\n' "$existing"
    "$gh_bin" issue comment "$existing" \
      --repo "$REPOSITORY" \
      --body "$comment_body"
  else
    printf 'action=issue\n'
    # The label-ensure half: idempotent (|| true), the shared
    # description and color every inline copy carried. The
    # LABEL_DESCRIPTION override exists for the one arm whose inline
    # copy differed (the stuck arm's "a workflow-failure class the
    # alert gates cannot see"), so re-pointing that site needs no
    # vocabulary change here.
    "$gh_bin" label create workflow-failure \
      --repo "$REPOSITORY" \
      --description "${LABEL_DESCRIPTION:-Automated: scheduled or main-branch workflow failed}" \
      --color d93f0b 2>/dev/null || true
    "$gh_bin" issue create \
      --repo "$REPOSITORY" \
      --title "$TITLE" \
      --label "workflow-failure,kind/bug,lifecycle/frozen" \
      --body "$issue_body"
  fi
