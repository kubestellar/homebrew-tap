#!/usr/bin/env bash
# test_workflow_failure_notify_run_count.sh — regression tests for the
# `canary-run-count` mode of scripts/workflow_failure_notify.sh.
#
# .github/workflows/alert-canary.yml's "Check alert workflow ran in last
# 24h" step inlines its `gh run list … --json createdAt --jq '[…]
# | length'` query — the last untested `gh` invocation left in the
# canary path (the dedup and body halves were already extracted into
# check-existing-issue and canary-body, and #727's test files cover
# those). Two failure classes were invisible before this mode:
#
#   1. a query regression (dropped --workflow, dropped --limit, a broken
#      jq filter) would change what the canary counts with nothing to
#      catch it — the canary is the alerting layer's own watchdog, so a
#      silent regression there has no other alerting layer behind it;
#   2. a failed query left COUNT empty in the workflow's inline
#      `[ "$COUNT" -gt 0 ]` guard, which bash treats as the false-alarm
#      branch: the canary then files a workflow-failure issue for a
#      healthy alert workflow instead of failing its own job. The mode
#      makes that failure fatal here (exit 1), so the workflow can key
#      its exit path on the mode's own status.
#
#   The first cut of this mode captured gh's stderr into the same
#   variable as its stdout (`2>&1` inside the command substitution),
#   which re-opened the same false-alarm branch from the other side: a
#   successful query that warned on stderr (rate-limit notices,
#   deprecation warnings) made the printed count multi-line, so the
#   workflow's `COUNT=${COUNT#run_count=}` strip left a value the
#   `-gt 0` guard rejects with "integer expression expected" — falling
#   into the false-alarm branch for a healthy workflow. The stub below
#   never wrote stderr on exit 0, so the original suite could not see
#   it; it now does.
#
# Guards:
#   1. the mode calls `gh run list --repo <REPOSITORY> --workflow
#      <ALERT_FILE> --limit 100 --json createdAt --jq '…'` — dropping
#      --workflow would count every workflow's runs, and dropping
#      --limit would cap the window check at gh's default of 20;
#   2. the jq filter's window comparison (`select(.createdAt >= …)`) and
#      `| length` projection are both present in the recorded argv;
#   3. a successful query prints exactly one `run_count=<N>` line
#      (the `sed -n 's/^run_count=//p'` contract the workflow uses,
#      mirroring check-existing-issue's issue_number line);
#   4. a failed `gh` query exits 1 with a diagnostic on stderr — never
#      a zero or empty count — so a dead canary fails its job instead
#      of filing a false alarm;
#   5. a query that succeeds while warning on stderr keeps the warning
#      off stdout: stdout is still exactly one clean `run_count=<N>`
#      line (so the workflow's prefix strip and `-gt 0` guard never see
#      the warning text) and the warning still reaches stderr, where
#      the canary job's log shows it;
#   6. missing REPOSITORY or ALERT_FILE fails fast with exit 1 and a
#      "missing required env var" message;
#   7. the unknown-mode error message now lists canary-run-count.
#
# Usage: scripts/test_workflow_failure_notify_run_count.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <stdout> <exit_code> [<stderr>]
# Writes a fake `gh` on PATH that records its argv to $dir/gh.argv,
# prints <stdout> on stdout (and <stderr> on stderr when given — the
# successful-but-warned shape real gh produces for rate-limit or
# deprecation notices) and exits <exit_code>. Only a `gh run list`
# invocation is expected; anything else is an error so a regression
# that starts calling `gh` from an unexpected code path is caught here
# (the same stub contract test_startup_failure_patrol.sh uses).
make_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
if [ "\$1" != "run" ] || [ "\$2" != "list" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
printf '%s' "$stderr" >&2
printf '%s' "$stdout"
exit $exit_code
STUB
  chmod +x "$dir/gh"
}

# --- Case 1: successful query prints exactly one run_count=<N> line ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1" "3" 0
output=$(GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "run-count base exit" 0 "$code"
assert_contains "run-count base line" "$output" "run_count=3"
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (run-count base single line)"
else
  echo "FAIL (run-count base single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# The argv the query must keep: --workflow scopes the count to the
# watched alert workflow, --limit 100 keeps the window check honest
# past gh's 20-run default, and the jq filter must both compare
# createdAt against the window boundary and project a length.
argv="$(cat "$stub1/gh.argv")"
assert_contains "run-count argv subcommand" "$argv" "run list"
assert_contains "run-count argv --repo" "$argv" " --repo kubestellar/homebrew-tap"
assert_contains "run-count argv --workflow" "$argv" \
  " --workflow scheduled-workflow-failure-issue.yml"
assert_contains "run-count argv --limit" "$argv" " --limit 100"
assert_contains "run-count argv --json" "$argv" " --json createdAt"
assert_contains "run-count argv window select" "$argv" "select(.createdAt >="
assert_contains "run-count argv length projection" "$argv" "| length"

# --- Case 2: zero runs still prints run_count=0 and exits 0 ---
stub2="$work_dir/stub2"
make_stub_gh "$stub2" "0" 0
output=$(GH="$stub2/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "run-count zero exit" 0 "$code"
assert_contains "run-count zero line" "$output" "run_count=0"

# --- Case 2b: gh succeeds but warns on stderr — stdout stays one clean
# line, the warning passes through to stderr, exit stays 0 ---
# Real gh emits rate-limit and deprecation notices on stderr while
# exiting 0. The workflow consumes stdout with a single-line contract
# (COUNT=$(...); COUNT=${COUNT#run_count=}; [ "$COUNT" -gt 0 ]), so
# warning text merged into stdout made COUNT multi-line, bash's test
# rejected it with "integer expression expected", and the canary fell
# into its false-alarm branch (filing a workflow-failure issue for a
# healthy alert workflow) instead of exiting 0. Capture stdout and
# stderr separately to pin both halves of the contract.
stub2b="$work_dir/stub2b"
make_stub_gh "$stub2b" "3" 0 "gh: warning rate limit 95% used
"
stdout_2b=$(GH="$stub2b/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>"$work_dir/stderr_2b")
code=$?
assert_exit_code "run-count warned exit" 0 "$code"
assert_contains "run-count warned stdout line" "$stdout_2b" "run_count=3"
line_count=$(printf '%s\n' "$stdout_2b" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (run-count warned single stdout line)"
else
  echo "FAIL (run-count warned single stdout line): got $line_count lines: $stdout_2b"
  fail_count=$((fail_count + 1))
fi
assert_not_contains "run-count warned stdout clean" "$stdout_2b" "warning"
stderr_2b="$(cat "$work_dir/stderr_2b")"
assert_contains "run-count warned stderr passthrough" "$stderr_2b" \
  "gh: warning rate limit 95% used"

# --- Case 3: failed query exits 1 with a diagnostic, never a count ---
stub3="$work_dir/stub3"
make_stub_gh "$stub3" "gh: authentication failed" 1
output=$(GH="$stub3/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "run-count failed-query exit" 1 "$code"
assert_contains "run-count failed-query diagnostic" "$output" \
  "canary-run-count: gh run list failed"
assert_not_contains "run-count failed-query no count line" "$output" "run_count="

# --- Case 4: missing REPOSITORY → exit 1, useful message ---
output=$(env -u REPOSITORY GH="$stub1/gh" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "missing REPOSITORY exit" 1 "$code"
assert_contains "missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

# --- Case 5: missing ALERT_FILE → exit 1, useful message ---
output=$(env -u ALERT_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "missing ALERT_FILE exit" 1 "$code"
assert_contains "missing ALERT_FILE message" "$output" \
  'missing required env var ALERT_FILE'

# --- Case 6: unknown-mode error message lists canary-run-count ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists canary-run-count" "$output" \
  'canary-run-count'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh canary-run-count assertions passed"
