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
#   1. the mode calls `gh api repos/<REPOSITORY>/actions/workflows/
#      <ALERT_FILE>/runs?created=<ISO>..*&per_page=1 --jq
#      '.total_count'` — dropping the workflow path segment would count
#      every workflow's runs, dropping `created=` would count runs of
#      any age, and counting a fetched page instead of `.total_count`
#      would re-open the #846 page-ceiling class (twice over: the
#      pre-#899 shape spent its page on runs of any age, and #899's
#      window-bounded `--limit 100` page still reported `min(
#      runs_in_window, 100)` — 2026-12-08 verified the window at 116+
#      runs while the mode printed exactly `100`);
#   2. the `created=` value is a UTC ISO timestamp starting an
#      open-ended `..*` range, and `per_page=1` keeps the query to one
#      run body (the total, not a run list, is the count);
#   3. a successful query prints exactly one `run_count=<N>` line
#      (the `sed -n 's/^run_count=//p'` contract the workflow uses,
#      mirroring check-existing-issue's issue_number line);
#   3b. a window holding more runs than any gh page (150) prints its
#      exact count (`run_count=150`) — the pre-total_count mode cannot
#      produce a count above 100, so this is the red-first case for
#      the ceiling defect;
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
# deprecation notices) and exits <exit_code>. Only a `gh api`
# invocation is expected; anything else is an error so a regression
# that starts calling `gh` from an unexpected code path is caught here
# (the same stub contract startup_failure_patrol-helpers.sh's
# make_stub_gh uses). The
# count query moved from `gh run list` to `gh api` when it started
# reading the API's server-computed `.total_count`: a run-list page
# can only ever be counted, and counting a page is what capped the
# window at gh's --limit.
make_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
if [ "\$1" != "api" ]; then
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

# The argv the query must keep: the endpoint scopes the count to the
# watched alert workflow's own runs, the created= range parameter
# bounds the count to the window at the API, per_page=1 keeps the
# query to one run body (total_count carries the total; the run body
# is not the count), and the jq filter projects the server-computed
# total, not a count of fetched runs.
argv="$(cat "$stub1/gh.argv")"
assert_contains "run-count argv subcommand" "$argv" "api"
assert_contains "run-count argv workflow endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/workflows/scheduled-workflow-failure-issue.yml/runs"
assert_contains "run-count argv total_count projection" "$argv" ".total_count"
assert_contains "run-count argv per_page=1" "$argv" "per_page=1"

# --- Case 1b: the window is passed server-side, and the count is the
# API's own total, not a count of fetched runs ---
# The endpoint must carry the lookback as the `created=<ISO>..*` range
# parameter (the same server-side window mechanism
# startup_failure_patrol.sh list-runs uses for its lookback, #846), and
# the count must come from `.total_count`, the server-computed window
# total. Counting a fetched page cannot produce a window count no
# matter how the page is bounded: gh's --limit caps what is fetched,
# so `--limit 100` plus a jq `length` reports `min(runs_in_window,
# 100)`. The 2026-12-07 state saw 182 alert-workflow runs in 24h
# (every completed run of a watched workflow spawns one), and the
# 2026-12-08 state verified the residual live: the window held 116+
# runs and the mode (post-#899, window-bounded page) still printed
# exactly `100`, while the runbook and the pending CANARY_SUMMARY
# record's spec taught that number as the measured window. The `-gt 0`
# alarm decision survives any ceiling, but the count is the number the
# runbook teaches as "runs since" and the future CANARY_SUMMARY record
# reports.
assert_contains "run-count argv server-side window" "$argv" "created="
assert_contains "run-count argv window is open-ended" "$argv" "..*"
# The created= value must be a UTC ISO timestamp starting the range.
if printf '%s' "$argv" | grep -qE -- 'created=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\.\.\*'; then
  echo "OK (run-count argv created ISO shape)"
else
  echo "FAIL (run-count argv created ISO shape): created= value is not a UTC ISO timestamp followed by ..*: $argv"
  fail_count=$((fail_count + 1))
fi

# --- Case 1c: a window with more runs than any page counts exactly ---
# The defect this mode's fix exists for, red-first: a window holding
# 150 runs must print `run_count=150`. The pre-fix mode (gh run list
# --limit 100 + jq length) cannot produce a count above 100, so this
# case fails there and passes only when the count is the server's
# total_count.
stub1c="$work_dir/stub1c"
make_stub_gh "$stub1c" "150" 0
output=$(GH="$stub1c/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-run-count 2>&1)
code=$?
assert_exit_code "run-count over-page exit" 0 "$code"
assert_contains "run-count over-page line" "$output" "run_count=150"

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
  "canary-run-count: gh api failed"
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

# --- Case 5b: a malformed WINDOW_HOURS (non-numeric, zero, or
# leading-zero) exits 1 with the refusal message and never prints a
# count (the #1164 contract): `date -u -d` fails, since_iso expands
# empty, the query goes out as created=..*, and the live API answers
# total_count 0 for the malformed range - a false all-clear over an
# unmeasured window the mode must refuse instead ---
stub5b="$work_dir/stub5b"
make_stub_gh "$stub5b" "3" 0
for rc_bad_window in abc 0 08; do
  output=$(GH="$stub5b/gh" \
    REPOSITORY="kubestellar/homebrew-tap" \
    ALERT_FILE="scheduled-workflow-failure-issue.yml" \
    WINDOW_HOURS="$rc_bad_window" \
    "$SCRIPT" canary-run-count 2>&1)
  code=$?
  assert_exit_code "run-count bad WINDOW_HOURS exit ($rc_bad_window)" 1 "$code"
  assert_contains "run-count bad WINDOW_HOURS message ($rc_bad_window)" "$output" \
    "WINDOW_HOURS must be a positive integer"
  assert_not_contains "run-count bad WINDOW_HOURS prints no count ($rc_bad_window)" \
    "$output" "run_count="
done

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
