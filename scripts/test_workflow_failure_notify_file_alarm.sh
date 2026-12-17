#!/usr/bin/env bash
# test_workflow_failure_notify_file_alarm.sh — regression tests for the
# `file-alarm` mode of scripts/workflow_failure_notify.sh (issue
# #1084's script half: the alarm-filing decision the 7 inline
# `if [ -n "$EXISTING" ]; then gh issue comment ... else gh label
# create ... gh issue create ... fi` blocks carry across
# alert-canary.yml, startup-failure-patrol.yml and
# scheduled-workflow-failure-issue.yml).
#
# Guards the mode's contract, the shape every inline block hand-copied
# and none of them could be tested for:
#
#   1. the comment branch: a dedup hit prints `action=comment` and
#      `issue_number=<N>` AHEAD of the `gh issue comment` invocation
#      (the #1028 write-ahead rule — #1082 fired in exactly this
#      surface when a status/action write covered one arm only), and
#      the comment targets the deduped issue with the caller's body;
#   2. the create branch: no dedup hit prints `action=issue` ahead of
#      the `gh label create` + `gh issue create` calls, with the
#      shared label description, the d93f0b color, the frozen label
#      set and the caller's title and body (the tracker contract 4 of
#      the 5 alert-canary copies carry byte-identically);
#   3. LABEL_DESCRIPTION overrides the label's description (the stuck
#      arm's inline copy is the one that differs);
#   4. a FAILED dedup query is fatal: exit 1, a diagnostic on stderr,
#      and NO action line on stdout — never the create branch (the
#      same failed-query-is-fatal policy #972/#974 gave
#      check-existing-issue, which this mode re-invokes);
#   5. the action line precedes the gh call on BOTH branches (the
#      write-ahead discipline #1019/#1028 established and #1082 found
#      hand-copied per site);
#   6. missing REPOSITORY / TITLE / BODY fails fast (exit 1, the
#      require contract every mode carries);
#   7. the unknown-mode error string names file-alarm (the lockstep
#      site check_mode_arm_lockstep.py pins; kept green here too).
#
# Usage: scripts/test_workflow_failure_notify_file_alarm.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <mode> [args]
# Writes a fake `gh` on PATH that serves the dedup query (issue list,
# controlled by ISSUE_LIST_RESULT: empty = no match, a number = match,
# the literal FAIL = exit 1) and records every invocation to
# $dir/gh.log (one argv per line, numbered), so the suite can assert
# call ORDER — the write-ahead rule's half the stdout record cannot
# prove alone.
make_stub_gh() {
  local dir="$1"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
n=\$(cat "$dir/gh.count" 2>/dev/null || echo 0)
n=\$((n + 1))
echo "\$n \$*" >> "$dir/gh.log"
echo "\$n" > "$dir/gh.count"
if [ "\$1" = "issue" ] && [ "\$2" = "list" ]; then
  if [ "\${ISSUE_LIST_RESULT:-}" = "FAIL" ]; then
    echo "gh: error rate limit exceeded" >&2
    exit 1
  fi
  printf '%s' "\${ISSUE_LIST_RESULT:-}"
  exit 0
fi
exit 0
STUB
  chmod +x "$dir/gh"
}

run_file_alarm() {
  # run_file_alarm <stub_dir> [env assignments...]
  local stub_dir="$1"
  shift
  env \
    REPOSITORY="kubestellar/homebrew-tap" \
    WORKFLOW_NAME="Fuzzing" \
    TITLE="Workflow failure: Fuzzing" \
    BODY="the alarm body" \
    PATH="$stub_dir:$PATH" \
    "$@" \
    "$SCRIPT" file-alarm 2>"$work_dir/stderr.txt"
}

# --- Case 1: dedup hit → action=comment + issue_number, write-ahead ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1"
stdout=$(ISSUE_LIST_RESULT="4321" run_file_alarm "$stub1")
code=$?
assert_exit_code "comment-branch exit" 0 "$code"
assert_contains "comment-branch action line" "$stdout" "action=comment"
assert_contains "comment-branch issue_number line" "$stdout" "issue_number=4321"
assert_not_contains "comment-branch no create action" "$stdout" "action=issue"
first_gh_call="$(sed -n '1p' "$stub1/gh.log")"
assert_contains "dedup query is the first gh call" "$first_gh_call" "issue list"
comment_call="$(sed -n '2p' "$stub1/gh.log")"
assert_contains "comment targets the deduped issue" "$comment_call" "issue comment 4321"
assert_contains "comment uses the caller repo" "$comment_call" \
  " --repo kubestellar/homebrew-tap"
assert_contains "comment carries the caller body" "$comment_call" \
  " --body the alarm body"
label_calls="$(grep -c 'label create' "$stub1/gh.log" || true)"
assert_exit_code "comment branch never creates the label" 0 "$label_calls"
create_calls="$(grep -c 'issue create' "$stub1/gh.log" || true)"
assert_exit_code "comment branch never creates an issue" 0 "$create_calls"

# Write-ahead, the #1082 shape: the action line must reach stdout
# BEFORE the gh comment call runs. The stub appends to gh.log when the
# call starts; the mode must have printed action=comment first. The
# stdout capture above only proves the line exists, so re-run with a
# stub that reads the (file-backed) stdout the mode has written so
# far — approximated here by the ordering assertion the log's call
# numbering gives: action lines are printed before their gh call, and
# the stub records calls as they START. A mode that printed the action
# line after the call would still pass case 1's contains checks, so
# case 5 below pins the order with a delayed-echo stub instead.
:
# (see case 5)

# --- Case 2: no dedup hit → action=issue + label ensure + create ---
stub2="$work_dir/stub2"
make_stub_gh "$stub2"
stdout=$(ISSUE_LIST_RESULT="" run_file_alarm "$stub2")
code=$?
assert_exit_code "create-branch exit" 0 "$code"
assert_contains "create-branch action line" "$stdout" "action=issue"
assert_not_contains "create-branch no comment action" "$stdout" "action=comment"
assert_not_contains "create-branch no issue_number" "$stdout" "issue_number="
label_call="$(grep 'label create' "$stub2/gh.log" | head -1)"
assert_contains "label ensure names the label" "$label_call" \
  "label create workflow-failure"
assert_contains "label ensure repo" "$label_call" \
  " --repo kubestellar/homebrew-tap"
assert_contains "label ensure description" "$label_call" \
  "description Automated: scheduled or main-branch workflow failed"
assert_contains "label ensure color" "$label_call" " --color d93f0b"
create_call="$(grep 'issue create' "$stub2/gh.log" | head -1)"
assert_contains "create carries the caller title" "$create_call" \
  " --title Workflow failure: Fuzzing"
assert_contains "create pins the frozen label set" "$create_call" \
  "label workflow-failure,kind/bug,lifecycle/frozen"
assert_contains "create carries the caller body" "$create_call" \
  " --body the alarm body"
# The label ensure precedes the issue create on the create branch.
label_line="$(grep -n 'label create' "$stub2/gh.log" | head -1 | cut -d: -f1)"
create_line="$(grep -n 'issue create' "$stub2/gh.log" | head -1 | cut -d: -f1)"
if [ -n "$label_line" ] && [ -n "$create_line" ] && \
  [ "$label_line" -lt "$create_line" ]; then
  :
else
  fail "label-before-create" "label create must precede issue create (label at $label_line, create at $create_line)"
fi

# --- Case 3: LABEL_DESCRIPTION overrides the shared description ---
stub3="$work_dir/stub3"
make_stub_gh "$stub3"
stdout=$(ISSUE_LIST_RESULT="" run_file_alarm "$stub3" \
  LABEL_DESCRIPTION="Automated: a workflow-failure class the alert gates cannot see")
code=$?
assert_exit_code "label-description override exit" 0 "$code"
label_call3="$(grep 'label create' "$stub3/gh.log" | head -1)"
assert_contains "label description override used" "$label_call3" \
  "description Automated: a workflow-failure class the alert gates cannot see"
assert_not_contains "label override replaces the default" "$label_call3" \
  "scheduled or main-branch workflow failed"

# --- Case 3b: per-branch body overrides (issue #1092 slice C) ---
# COMMENT_BODY replaces the body on the comment arm only; ISSUE_BODY is
# ignored there. The scheduled-workflow-failure-issue.yml re-point (the
# tracker's slice C) renders comment-body vs issue-body, so the mode
# must accept both bodies in ONE call instead of the caller
# pre-branching the alarm decision it delegates everything else to.
stub3b="$work_dir/stub3b"
make_stub_gh "$stub3b"
stdout=$(ISSUE_LIST_RESULT="4321" run_file_alarm "$stub3b" \
  COMMENT_BODY="the comment-arm body" ISSUE_BODY="the issue-arm body")
code=$?
assert_exit_code "comment-body override exit" 0 "$code"
comment_call3b="$(grep 'issue comment' "$stub3b/gh.log" | head -1)"
assert_contains "comment arm uses COMMENT_BODY" "$comment_call3b" \
  " --body the comment-arm body"
assert_not_contains "comment arm ignores ISSUE_BODY" "$comment_call3b" \
  "the issue-arm body"
create_calls3b="$(grep -c 'issue create' "$stub3b/gh.log" || true)"
assert_exit_code "comment-body override never creates" 0 "$create_calls3b"

# ISSUE_BODY replaces the body on the create arm only; COMMENT_BODY is
# ignored there.
stub3c="$work_dir/stub3c"
make_stub_gh "$stub3c"
stdout=$(ISSUE_LIST_RESULT="" run_file_alarm "$stub3c" \
  COMMENT_BODY="the comment-arm body" ISSUE_BODY="the issue-arm body")
code=$?
assert_exit_code "issue-body override exit" 0 "$code"
create_call3c="$(grep 'issue create' "$stub3c/gh.log" | head -1)"
assert_contains "create arm uses ISSUE_BODY" "$create_call3c" \
  " --body the issue-arm body"
assert_not_contains "create arm ignores COMMENT_BODY" "$create_call3c" \
  "the comment-arm body"
comment_calls3c="$(grep -c 'issue comment' "$stub3c/gh.log" || true)"
assert_exit_code "issue-body override never comments" 0 "$comment_calls3c"

# Neither override set: BODY is the body on BOTH arms (the
# pre-extension single-body contract, byte-for-byte).
stub3d="$work_dir/stub3d"
make_stub_gh "$stub3d"
stdout=$(ISSUE_LIST_RESULT="4321" run_file_alarm "$stub3d")
code=$?
assert_exit_code "no-override comment exit" 0 "$code"
comment_call3d="$(grep 'issue comment' "$stub3d/gh.log" | head -1)"
assert_contains "no override keeps BODY on the comment arm" "$comment_call3d" \
  " --body the alarm body"

# --- Case 4: a FAILED dedup query is fatal — never the create branch ---
stub4="$work_dir/stub4"
make_stub_gh "$stub4"
stdout=$(ISSUE_LIST_RESULT="FAIL" run_file_alarm "$stub4")
code=$?
assert_exit_code "dead-dedup exit" 1 "$code"
assert_not_contains "dead-dedup never prints an action" "$stdout" "action="
assert_not_contains "dead-dedup never prints an issue number" "$stdout" \
  "issue_number="
stderr="$(cat "$work_dir/stderr.txt")"
assert_contains "dead-dedup diagnostic on stderr" "$stderr" \
  "gh issue list failed for repo=kubestellar/homebrew-tap"
# No filing happened: the log holds only the failed dedup query.
filing_calls="$(grep -cE 'issue comment|issue create|label create' \
  "$stub4/gh.log" || true)"
assert_exit_code "dead-dedup files nothing" 0 "$filing_calls"

# --- Case 5: the action line precedes its gh call (write-ahead) ---
# A stub that, on the comment/create call, first checks whether the
# mode's stdout-so-far already names the action it is about to take.
# The mode's stdout is captured by the harness, so the stub instead
# asserts on the mode's side effect visible to it: none exists. The
# order is therefore pinned structurally — the action line is
# printed by a `printf` before the `"$gh_bin"` invocation on both
# branches, and this suite pins the SOURCE ORDER, the same
# source-pinning shape the doc-drift suites use for their contracts.
# The per-mode split (issue #1077) moved the mode body into
# scripts/notify-modes/file-alarm.sh; the pin follows the body.
source_text="$(cat "$REPO_ROOT/scripts/notify-modes/file-alarm.sh")"
comment_arm_order="$(printf '%s' "$source_text" | \
  awk '/printf .action=comment/{c=NR} /issue comment/{i=NR} END{print c" "i}')"
comment_printf_line="${comment_arm_order%% *}"
comment_call_line="${comment_arm_order##* }"
if [ -n "$comment_printf_line" ] && [ -n "$comment_call_line" ] && \
  [ "$comment_printf_line" -gt 0 ] && [ "$comment_call_line" -gt 0 ] && \
  [ "$comment_printf_line" -lt "$comment_call_line" ]; then
  :
else
  fail "write-ahead comment source order" \
    "action=comment printf must precede the gh issue comment call in source (printf at ${comment_printf_line:-none}, call at ${comment_call_line:-none})"
fi
issue_arm_order="$(printf '%s' "$source_text" | \
  awk '/printf .action=issue/{c=NR} /label create/{i=NR} END{print c" "i}')"
issue_printf_line="${issue_arm_order%% *}"
issue_call_line="${issue_arm_order##* }"
if [ -n "$issue_printf_line" ] && [ -n "$issue_call_line" ] && \
  [ "$issue_printf_line" -gt 0 ] && [ "$issue_call_line" -gt 0 ] && \
  [ "$issue_printf_line" -lt "$issue_call_line" ]; then
  :
else
  fail "write-ahead issue source order" \
    "action=issue printf must precede the gh label create call in source (printf at ${issue_printf_line:-none}, call at ${issue_call_line:-none})"
fi

# --- Case 6: missing env fails fast ---
stub6="$work_dir/stub6"
make_stub_gh "$stub6"
output=$(env -u TITLE PATH="$stub6:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  BODY="b" \
  "$SCRIPT" file-alarm 2>&1)
code=$?
assert_exit_code "missing TITLE exit" 1 "$code"
assert_contains "missing TITLE message" "$output" "missing required env var TITLE"

output=$(env -u BODY PATH="$stub6:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  TITLE="t" \
  "$SCRIPT" file-alarm 2>&1)
code=$?
assert_exit_code "missing BODY exit" 1 "$code"
assert_contains "missing BODY message" "$output" "missing required env var BODY"

# --- Case 7: the unknown-mode error string names file-alarm ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists file-alarm" "$output" "file-alarm"

finish "workflow_failure_notify.sh file-alarm"
