#!/usr/bin/env bash
# test_workflow_failure_notify_alert_failure.sh - regression tests for
# the `alert-failure-count` / `alert-failure-body` modes of
# scripts/workflow_failure_notify.sh (the health half of the canary's
# watch on the alert workflow itself).
#
# The canary's first step (`Check alert workflow ran in last 24h`)
# answers liveness and MUST count conclusions-free: the alert's runs
# are overwhelmingly `skipped` (the if: gate rejects the vast majority
# of watched completions), so any-conclusion-counts is the only query
# that can answer "did it run". That same property is blind to health:
# an alert workflow stuck failing reads run_count=100 and the canary's
# record prints status:"pass" while every protection it owes the nine
# watched workflows is offline. No detector covered that mode before
# these two:
#
#   1. the alert's own failure path is the step that files the
#      tracker, so an alert failing at that step files nothing - this
#      repository lived exactly that shape on 2026-09-15/16 (a 12-run
#      failure burst, runs 34932285931..35148794218, all dying at the
#      `Open new issue` step, #447's missing-checkout defect: zero
#      trackers filed across two days);
#   2. the alert workflow cannot watch itself (the #708 self-listing
#      loop), so no workflow_run arm covers it either - the canary is
#      the only layer that can ask the question.
#
# Guards:
#   1. alert-failure-count calls `gh api repos/<REPOSITORY>/actions/
#      workflows/<ALERT_FILE>/runs?created=<ISO>..*&status=failure&
#      per_page=1 --jq '.total_count'` (and the same query with
#      status=startup_failure) - dropping the workflow path segment
#      would count every workflow's failures, dropping `created=`
#      would count failures of any age, dropping `status=` would count
#      every conclusion (the liveness question, not the health one),
#      and counting a fetched page instead of `.total_count` would
#      re-open the #846 page-ceiling class;
#   2. a successful query prints exactly two lines,
#      `failure_count=<N>` and `startup_failure_count=<M>` (the line
#      contract a health step captures with sed, mirroring
#      canary-run-count's single run_count line);
#   3. a non-zero count still exits 0 (a DETECTED state - the alarm
#      branch belongs to the caller, the same polarity the liveness
#      count carries), while a failed query exits 1 with a diagnostic
#      and no count lines, so a dead query can never read as a
#      healthy window;
#   4. an unparsable total_count fails loudly rather than printing as
#      a count (the stuck-queued-count rule);
#   5. a non-numeric WINDOW_HOURS exits 1 rather than silently
#      widening or narrowing the window;
#   6. a query that succeeds while warning on stderr keeps the
#      warning off stdout (the single-line-per-count contract);
#   7. missing REPOSITORY or ALERT_FILE fails fast with exit 1 and a
#      "missing required env var" message;
#   8. the unknown-mode error message lists both new modes (the
#      mode-arm lockstep, pinned here by name);
#   9. alert-failure-body renders the RUNNING-but-FAILING wording
#      (never canary-body's disabled-workflow / broken-trigger
#      wording), names both counts, the workflow file, the failed-run
#      URL, the runbook, and the canary run URL, and fails fast on
#      each missing required env var.
#
# Usage: scripts/test_workflow_failure_notify_alert_failure.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_two_answer_stub_gh <dir> <failure_total> <startup_failure_total>
# Writes a fake `gh` on PATH that records its LAST argv to
# $dir/gh.argv, answers the failure-count query with
# <failure_total>, the startup_failure-count query with
# <startup_failure_total>, and fails any other invocation. Only a
# `gh api` invocation is expected (the same stub contract the
# run-count suite uses).
make_two_answer_stub_gh() {
  local dir="$1" failure_total="$2" startup_total="$3"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
case " \$* " in
  *"status=failure"*) printf '%s' "$failure_total" ;;
  *"status=startup_failure"*) printf '%s' "$startup_total" ;;
  *)
    echo "stub gh: no canned answer for this query: \$*" >&2
    exit 98
    ;;
esac
exit 0
STUB
  chmod +x "$dir/gh"
}

# make_raw_stub_gh <dir> <stdout> <exit_code> [<stderr>]
# The plain shape the run-count suite uses: any gh api call gets
# <stdout> / <exit_code>, with <stderr> (when given) written to stderr.
make_raw_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$dir/gh.argv"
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

# make_warn_stub_gh <dir> <failure_total> <startup_failure_total>
# The two-answer stub plus a stderr warning on every successful call
# (the successful-but-warned shape real gh produces for rate-limit or
# deprecation notices), so Case 7 can pin the stdout/stderr split.
make_warn_stub_gh() {
  local dir="$1" failure_total="$2" startup_total="$3"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s
' "\$*" > "$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
printf '%s' "gh: warning rate limit 95% used
" >&2
case " \$* " in
  *"status=failure"*) printf '%s' "$failure_total" ;;
  *"status=startup_failure"*) printf '%s' "$startup_total" ;;
  *)
    echo "stub gh: no canned answer for this query: \$*" >&2
    exit 98
    ;;
esac
exit 0
STUB
  chmod +x "$dir/gh"
}

# make_split_answer_stub_gh <dir> <failure_total> <startup_stdout>
#                        <startup_exit_code> [<startup_stderr>]
# A two-query stub whose arms answer independently: the
# status=failure query always succeeds with <failure_total>, while
# the status=startup_failure query gets <startup_stdout> /
# <startup_exit_code> / <startup_stderr> (when given). The existing
# make_raw_stub_gh answers BOTH queries identically, so the first
# query's arm always fires first and the second query's own
# failed-query and unparsable guards never execute under it. The
# kcov-merged report of run 50011579361 reads exactly that hole:
# alert-failure-count.sh lines 94-98 (the startup query's failed
# arm) and 113-116 (its unparsable guard) carry zero executions in
# every per-test and child report while the failure-side twins
# (85-90, 107-112) are hit 9/3/7/3 times - the startup halves of
# both guards shipped green without a single execution.
make_split_answer_stub_gh() {
  local dir="$1" failure_total="$2" startup_stdout="$3" startup_exit_code="$4" startup_stderr="${5:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
case " \$* " in
  *"status=failure"*) printf '%s' "$failure_total"; exit 0 ;;
  *"status=startup_failure"*)
    printf '%s' "$startup_stderr" >&2
    printf '%s' "$startup_stdout"
    exit $startup_exit_code
    ;;
  *)
    echo "stub gh: no canned answer for this query: \$*" >&2
    exit 98
    ;;
esac
STUB
  chmod +x "$dir/gh"
}

# --- Case 1: successful queries print exactly the two count lines ---
stub1="$work_dir/stub1"
make_two_answer_stub_gh "$stub1" 2 1
output=$(GH="$stub1/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count base exit" 0 "$code"
assert_contains "alert-failure-count failure line" "$output" "failure_count=2"
assert_contains "alert-failure-count startup-failure line" "$output" "startup_failure_count=1"
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "2" ]; then
  echo "OK (alert-failure-count base two lines)"
else
  echo "FAIL (alert-failure-count base two lines): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# The argv each query must keep: the endpoint scopes the count to the
# alert workflow's own runs, the created= range parameter bounds the
# count to the window at the API, the status= filter selects the
# conclusion server-side, per_page=1 keeps the query to one run body,
# and the jq filter projects the server-computed total.
argv="$(cat "$stub1/gh.argv")"
assert_contains "alert-failure-count argv subcommand" "$argv" "api"
assert_contains "alert-failure-count argv workflow endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/workflows/scheduled-workflow-failure-issue.yml/runs"
assert_contains "alert-failure-count argv total_count projection" "$argv" ".total_count"
assert_contains "alert-failure-count argv per_page=1" "$argv" "per_page=1"
assert_contains "alert-failure-count argv server-side window" "$argv" "created="
assert_contains "alert-failure-count argv window is open-ended" "$argv" "..*"
assert_contains "alert-failure-count argv status filter" "$argv" "status=failure"
if printf '%s' "$argv" | grep -qE -- 'created=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\.\.\*'; then
  echo "OK (alert-failure-count argv created ISO shape)"
else
  echo "FAIL (alert-failure-count argv created ISO shape): created= value is not a UTC ISO timestamp followed by ..*: $argv"
  fail_count=$((fail_count + 1))
fi

# --- Case 2: a DETECTED window (failures > 0) still exits 0 ---
# Covered by Case 1 (failure_count=2, exit 0): the alarm branch
# belongs to the calling step. Recorded here so the intent is pinned.
assert_exit_code "alert-failure-count detected exit" 0 "$code"

# --- Case 3: a clean window (both counts 0) prints and exits 0 ---
stub3="$work_dir/stub3"
make_two_answer_stub_gh "$stub3" 0 0
output=$(GH="$stub3/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count clean exit" 0 "$code"
assert_contains "alert-failure-count clean failure line" "$output" "failure_count=0"
assert_contains "alert-failure-count clean startup line" "$output" "startup_failure_count=0"

# --- Case 4: failed query exits 1 with a diagnostic, never a count ---
stub4="$work_dir/stub4"
make_raw_stub_gh "$stub4" "gh: authentication failed" 1
output=$(GH="$stub4/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count failed-query exit" 1 "$code"
assert_contains "alert-failure-count failed-query diagnostic" "$output" \
  "alert-failure-count: gh api failed"
assert_not_contains "alert-failure-count failed-query no count line" "$output" "failure_count="

# --- Case 5: unparsable total_count fails loudly ---
stub5="$work_dir/stub5"
make_raw_stub_gh "$stub5" "not-a-number" 0
output=$(GH="$stub5/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count unparsable exit" 1 "$code"
assert_contains "alert-failure-count unparsable diagnostic" "$output" \
  "unparsable total_count"

# --- Case 5b: a failed STARTUP query exits 1 with a diagnostic that
# names status=startup_failure, never a count line. Case 4's raw stub
# answers both queries identically, so its failure always surfaces on
# the FIRST (status=failure) query; the second query's own failed arm
# (alert-failure-count.sh lines 94-98) had zero executions in every
# kcov report of run 50011579361 - the arm shipped green unexecuted. ---
stub5b="$work_dir/stub5b"
make_split_answer_stub_gh "$stub5b" "7" "gh: authentication failed" 1
output=$(GH="$stub5b/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count startup failed-query exit" 1 "$code"
assert_contains "alert-failure-count startup failed-query diagnostic" "$output" \
  "alert-failure-count: gh api failed"
assert_contains "alert-failure-count startup failed-query names the status" "$output" \
  "status=startup_failure"
assert_not_contains "alert-failure-count startup failed-query no count line" "$output" \
  "startup_failure_count="

# --- Case 5c: an unparsable STARTUP total_count fails loudly naming
# status=startup_failure rather than printing as a count. Case 5's raw
# stub feeds both queries "not-a-number", so the FIRST query's
# unparsable guard fires and exits before the second guard
# (alert-failure-count.sh lines 113-116) runs; that guard also had
# zero executions in run 50011579361's merged report. ---
stub5c="$work_dir/stub5c"
make_split_answer_stub_gh "$stub5c" "7" "not-a-number" 0
output=$(GH="$stub5c/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count startup unparsable exit" 1 "$code"
assert_contains "alert-failure-count startup unparsable diagnostic" "$output" \
  "unparsable total_count"
assert_contains "alert-failure-count startup unparsable names the status" "$output" \
  "status=startup_failure"
assert_not_contains "alert-failure-count startup unparsable no count line" "$output" \
  "startup_failure_count="

# --- Case 6: non-numeric WINDOW_HOURS exits 1 ---
stub6="$work_dir/stub6"
make_raw_stub_gh "$stub6" "0" 0
output=$(GH="$stub6/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  WINDOW_HOURS="twenty-four" \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count bad WINDOW_HOURS exit" 1 "$code"
assert_contains "alert-failure-count bad WINDOW_HOURS message" "$output" \
  "WINDOW_HOURS must be a positive integer"

# --- Case 6b: a zero WINDOW_HOURS is refused the same way (the
# #1164 contract): a zero-width window counts no failures at all and
# reports a healthy alert over a window it never measured ---
output=$(GH="$stub6/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  WINDOW_HOURS="0" \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "alert-failure-count zero WINDOW_HOURS exit" 1 "$code"
assert_contains "alert-failure-count zero WINDOW_HOURS message" "$output" \
  "WINDOW_HOURS must be a positive integer"
assert_not_contains "alert-failure-count zero WINDOW_HOURS prints no count" "$output" \
  "failure_count="

# --- Case 7: gh succeeds but warns on stderr - stdout stays the two
# clean lines, the warning passes through to stderr, exit stays 0 ---
stub7="$work_dir/stub7"
make_warn_stub_gh "$stub7" 1 0
stdout_7=$(GH="$stub7/gh" env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  "$SCRIPT" alert-failure-count 2>"$work_dir/stderr_7")
code=$?
assert_exit_code "alert-failure-count warned exit" 0 "$code"
assert_contains "alert-failure-count warned stdout lines" "$stdout_7" "failure_count=1"
assert_not_contains "alert-failure-count warned stdout clean" "$stdout_7" "warning"
stderr_7="$(cat "$work_dir/stderr_7")"
assert_contains "alert-failure-count warned stderr passthrough" "$stderr_7" \
  "gh: warning rate limit 95% used"

# --- Case 8: missing REPOSITORY -> exit 1, useful message ---
output=$(env -u REPOSITORY GH="$stub1/gh" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "missing REPOSITORY exit" 1 "$code"
assert_contains "missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

# --- Case 9: missing ALERT_FILE -> exit 1, useful message ---
output=$(env -u ALERT_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" alert-failure-count 2>&1)
code=$?
assert_exit_code "missing ALERT_FILE exit" 1 "$code"
assert_contains "missing ALERT_FILE message" "$output" \
  'missing required env var ALERT_FILE'

# --- Case 10: unknown-mode error message lists both new modes ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists alert-failure-count" "$output" \
  'alert-failure-count'
assert_contains "unknown mode message lists alert-failure-body" "$output" \
  'alert-failure-body'

# --- Case 11: alert-failure-body renders the health wording ---
output=$(env REPOSITORY=kubestellar/homebrew-tap \
  ALERT_FILE=scheduled-workflow-failure-issue.yml \
  GITHUB_SERVER_URL=https://github.com \
  GITHUB_RUN_ID=49482206148 \
  FAILURE_COUNT=2 \
  STARTUP_FAILURE_COUNT=1 \
  "$SCRIPT" alert-failure-body 2>&1)
code=$?
assert_exit_code "alert-failure-body base exit" 0 "$code"
assert_contains "alert-failure-body running-but-failing wording" "$output" \
  "RUNNING but FAILING"
assert_contains "alert-failure-body names failure count" "$output" "2 run(s) concluded"
assert_contains "alert-failure-body names startup count" "$output" "1"
assert_contains "alert-failure-body workflow file" "$output" \
  "scheduled-workflow-failure-issue.yml"
assert_contains "alert-failure-body runbook" "$output" \
  "runbooks/scheduled-workflow-failure.md"
assert_contains "alert-failure-body canary run URL" "$output" \
  "https://github.com/kubestellar/homebrew-tap/actions/runs/49482206148"
# The never-runs wording must NOT appear: the liveness step counted
# these runs, so a trigger hunt is provably the wrong response.
assert_not_contains "alert-failure-body no never-runs wording" "$output" \
  "It may be disabled"
assert_not_contains "alert-failure-body no broken-trigger wording" "$output" \
  "broken \`workflow_run.workflows\` list"

# --- Case 12: alert-failure-body fails fast on each missing env ---
# Build the full env assignment set, then strip the one variable under
# test: `env -u X ... X=val` would re-set X after unsetting it, so the
# assignment must be absent from the env command line entirely (the
# same per-variable loop the sibling suites use case by case, folded
# here because all six share one command shape). The strip alone is
# not enough under `run_shell_tests.sh` in CI: the Actions runner
# exports GITHUB_SERVER_URL and GITHUB_RUN_ID natively into every
# step, so for those two the inherited value would leak through and
# the "missing" case would never trigger (the local run passes, the
# runner fails - the exact gap this loop closed for the other vars).
# `env -u "$missing_var"` pairs with the assignment strip: the -u
# drops the inherited value and the strip keeps it from being re-set,
# so every iteration runs with exactly the stripped variable absent.
full_body_env='REPOSITORY=kubestellar/homebrew-tap
ALERT_FILE=scheduled-workflow-failure-issue.yml
GITHUB_SERVER_URL=https://github.com
GITHUB_RUN_ID=49482206148
FAILURE_COUNT=2
STARTUP_FAILURE_COUNT=1'
for missing_var in ALERT_FILE REPOSITORY GITHUB_SERVER_URL GITHUB_RUN_ID FAILURE_COUNT STARTUP_FAILURE_COUNT; do
  body_env="$(printf '%s\n' "$full_body_env" | grep -v "^${missing_var}=")"
  # shellcheck disable=SC2086  # one KEY=VALUE word per line, word-split on purpose
  output=$(env -u "$missing_var" $body_env "$SCRIPT" alert-failure-body 2>&1)
  code=$?
  assert_exit_code "alert-failure-body missing $missing_var exit" 1 "$code"
  assert_contains "alert-failure-body missing $missing_var message" "$output" \
    "missing required env var $missing_var"
done

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh alert-failure assertions passed"
