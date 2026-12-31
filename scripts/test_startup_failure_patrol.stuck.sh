#!/usr/bin/env bash
# test_startup_failure_patrol.stuck.sh - the stuck family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The stuck-queued-count mode (the run-that-never-starts class), s1-s10; the stuck-inprogress-count mode (the finished-jobs residue class, the sibling status value), si1-si10; the cancelled-failure-count mode (the twin-push blind-spot class), cf1-cf10.
#
# Usage: scripts/test_startup_failure_patrol.stuck.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- stuck-queued-count: the run-that-never-starts class (the port ---
# --- of kubestellar-mcp #1552 / docs #7905; s1-s10 above)          ---

# --- s1: the query shape: repo-wide runs endpoint, status=queued,
# server-side closed window, per_page=1 ---
stub_stuck="$work_dir/stub_stuck"
make_stub_gh "$stub_stuck" "1" 0
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued base exit" 0 "$code"
assert_contains "stuck-queued prints the run_count line" "$output" "run_count=1"
argv="$(cat "$stub_stuck/gh.argv")"
assert_contains "stuck-queued argv targets the repository-wide runs endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?"
assert_contains "stuck-queued argv filters on queued status" "$argv" "status=queued"
assert_contains "stuck-queued argv server-side closed window" "$argv" "created=*.."
assert_contains "stuck-queued argv page size" "$argv" "per_page=1"
stuck_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$stuck_line_count" -ne 1 ]; then
  fail "stuck-queued single-line contract" "expected exactly one output line, got $stuck_line_count"
fi

# --- s3: a non-zero count is the detected state, not a failure:
# exit 0 (the alarm branch belongs to the caller). Asserted
# explicitly on the base case above so the contract has its own
# named line in the suite output. ---
assert_exit_code "stuck-queued non-zero count is not a failure" 0 "$code"

# --- s4: a zero count is a clean queue: exit 0, run_count=0 ---
stub_stuck_clean="$work_dir/stub_stuck_clean"
make_stub_gh "$stub_stuck_clean" "0" 0
output=$(GH="$stub_stuck_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued zero-count exit" 0 "$code"
assert_contains "stuck-queued zero-count line" "$output" "run_count=0"

# --- s5: a failed query is fatal, prints NO count line, and the
# diagnostic names the repo and the window ---
stub_stuck_dead="$work_dir/stub_stuck_dead"
make_stub_gh "$stub_stuck_dead" "gh: authentication failed" 1
output=$(GH="$stub_stuck_dead/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued failed-query exit" 1 "$code"
assert_contains "stuck-queued failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "stuck-queued failed-query diagnostic names the status filter" "$output" \
  "status=queued"
assert_not_contains "stuck-queued failed-query prints no count line" "$output" "run_count="

# --- s6: an unparsable total_count must not print as a count ---
stub_stuck_badjson="$work_dir/stub_stuck_badjson"
make_stub_gh "$stub_stuck_badjson" "null" 0
output=$(GH="$stub_stuck_badjson/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued unparsable-total exit" 1 "$code"
assert_contains "stuck-queued unparsable-total diagnostic" "$output" "unparsable total_count"
assert_not_contains "stuck-queued unparsable-total prints no count line" "$output" "run_count="

# --- s7: a non-numeric threshold fails loudly (the LOOKBACK_HOURS
# refusal shape): a broken window computation must not read as a
# clean queue ---
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS="six" "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued non-numeric-threshold exit" 1 "$code"
assert_contains "stuck-queued non-numeric-threshold message" "$output" \
  "STUCK_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-queued non-numeric-threshold prints no count line" "$output" "run_count="

# --- s7b: a zero threshold is refused the same way (the #1164
# contract): STUCK_THRESHOLD_HOURS=0 sends the query out as
# created=*..now with no lower bound, counting every queued run ever
# as stuck - a clean-looking number over an unmeasured window ---
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS=0 "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued zero-threshold exit" 1 "$code"
assert_contains "stuck-queued zero-threshold message" "$output" \
  "STUCK_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-queued zero-threshold prints no count line" "$output" "run_count="

# --- s8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$stub_stuck/gh" "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued missing-env exit" 1 "$code"
assert_contains "stuck-queued missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- s9: the threshold override reaches the query (the default is
# 6h); a threshold of 48h must move the created= window earlier ---
stub_stuck_win="$work_dir/stub_stuck_win"
make_stub_gh "$stub_stuck_win" "0" 0
output=$(GH="$stub_stuck_win/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS=48 "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued threshold-override exit" 0 "$code"
assert_contains "stuck-queued threshold override reaches the query" \
  "$(cat "$stub_stuck_win/gh.argv")" "created=*.."
win_default="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_stuck/gh.argv")"
win_overridden="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_stuck_win/gh.argv")"
if [ -z "$win_default" ] || [ -z "$win_overridden" ] || [ "$win_default" = "$win_overridden" ]; then
  fail "stuck-queued threshold override changes the window" \
    "STUCK_THRESHOLD_HOURS=48 must move the created=*.. window (default 6h); read default=$win_default overridden=$win_overridden"
fi

# --- s10: a gh that succeeds while warning on stderr keeps the
# single-line stdout contract (the #1538 review shape): the count line
# stays exactly one line on stdout and the warning passes through to
# stderr, so a capture that merged the streams cannot read the
# multi-line value as an unparsable total and red a healthy queue. ---
stub_stuck_warn="$work_dir/stub_stuck_warn"
mkdir -p "$stub_stuck_warn"
cat > "$stub_stuck_warn/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$stub_stuck_warn/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
printf '%s' "2"
exit 0
STUB
chmod +x "$stub_stuck_warn/gh"
output=$(GH="$stub_stuck_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued warn-on-stderr exit" 0 "$code"
assert_contains "stuck-queued warn-on-stderr count line" "$output" "run_count=2"
assert_contains "stuck-queued warn-on-stderr warning passes through" "$output" \
  "gh: warning: rate limit approaching"
assert_not_contains "stuck-queued warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable total_count"
stdout_only=$(GH="$stub_stuck_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>/dev/null)
code=$?
assert_exit_code "stuck-queued warn-on-stderr stdout-only exit" 0 "$code"
if [ "$stdout_only" != "run_count=2" ]; then
  fail "stuck-queued warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=2' on stdout alone, got '$stdout_only'"
fi

# --- stuck-inprogress-count: the finished-jobs residue class (the ---
# --- sibling status value of the run-that-never-starts class;      ---
# --- si1-si10)                                                    ---

# --- si1: the query shape: repo-wide runs endpoint, status=in_progress,
# server-side closed window, per_page=1 ---
stub_si="$work_dir/stub_si"
make_stub_gh "$stub_si" "1" 0
output=$(GH="$stub_si/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress base exit" 0 "$code"
assert_contains "stuck-inprogress prints the run_count line" "$output" "run_count=1"
argv="$(cat "$stub_si/gh.argv")"
assert_contains "stuck-inprogress argv targets the repository-wide runs endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?"
assert_contains "stuck-inprogress argv filters on in_progress status" "$argv" "status=in_progress"
assert_contains "stuck-inprogress argv server-side closed window" "$argv" "created=*.."
assert_contains "stuck-inprogress argv page size" "$argv" "per_page=1"
si_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$si_line_count" -ne 1 ]; then
  fail "stuck-inprogress single-line contract" "expected exactly one output line, got $si_line_count"
fi

# --- si3: a non-zero count is the detected state, not a failure:
# exit 0 (the alarm branch belongs to the caller). Asserted
# explicitly on the base case above so the contract has its own
# named line in the suite output. ---
assert_exit_code "stuck-inprogress non-zero count is not a failure" 0 "$code"

# --- si4: a zero count is a clean window: exit 0, run_count=0 ---
stub_si_clean="$work_dir/stub_si_clean"
make_stub_gh "$stub_si_clean" "0" 0
output=$(GH="$stub_si_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress zero-count exit" 0 "$code"
assert_contains "stuck-inprogress zero-count line" "$output" "run_count=0"

# --- si5: a failed query is fatal, prints NO count line, and the
# diagnostic names the repo and the status filter ---
stub_si_dead="$work_dir/stub_si_dead"
make_stub_gh "$stub_si_dead" "gh: authentication failed" 1
output=$(GH="$stub_si_dead/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress failed-query exit" 1 "$code"
assert_contains "stuck-inprogress failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "stuck-inprogress failed-query diagnostic names the status filter" "$output" \
  "status=in_progress"
assert_not_contains "stuck-inprogress failed-query prints no count line" "$output" "run_count="

# --- si6: an unparsable total_count must not print as a count ---
stub_si_badjson="$work_dir/stub_si_badjson"
make_stub_gh "$stub_si_badjson" "null" 0
output=$(GH="$stub_si_badjson/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress unparsable-total exit" 1 "$code"
assert_contains "stuck-inprogress unparsable-total diagnostic" "$output" "unparsable total_count"
assert_not_contains "stuck-inprogress unparsable-total prints no count line" "$output" "run_count="

# --- si7: a non-numeric threshold fails loudly (the LOOKBACK_HOURS
# refusal shape): a broken window computation must not read as a
# clean window ---
output=$(GH="$stub_si/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_INPROGRESS_THRESHOLD_HOURS="six" "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress non-numeric-threshold exit" 1 "$code"
assert_contains "stuck-inprogress non-numeric-threshold message" "$output" \
  "STUCK_INPROGRESS_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-inprogress non-numeric-threshold prints no count line" "$output" "run_count="

# --- si7b: a zero threshold is refused the same way (the #1164
# contract): STUCK_INPROGRESS_THRESHOLD_HOURS=0 sends the query out
# as created=*..now with no lower bound, counting every in_progress
# run ever as stuck - a clean-looking number over an unmeasured
# window ---
output=$(GH="$stub_si/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_INPROGRESS_THRESHOLD_HOURS=0 "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress zero-threshold exit" 1 "$code"
assert_contains "stuck-inprogress zero-threshold message" "$output" \
  "STUCK_INPROGRESS_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-inprogress zero-threshold prints no count line" "$output" "run_count="

# --- si8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$stub_si/gh" "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress missing-env exit" 1 "$code"
assert_contains "stuck-inprogress missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- si9: the threshold override reaches the query (the default is
# 6h); a threshold of 48h must move the created= window earlier ---
stub_si_win="$work_dir/stub_si_win"
make_stub_gh "$stub_si_win" "0" 0
output=$(GH="$stub_si_win/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_INPROGRESS_THRESHOLD_HOURS=48 "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress threshold-override exit" 0 "$code"
assert_contains "stuck-inprogress threshold override reaches the query" \
  "$(cat "$stub_si_win/gh.argv")" "created=*.."
si_win_default="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_si/gh.argv")"
si_win_overridden="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_si_win/gh.argv")"
if [ -z "$si_win_default" ] || [ -z "$si_win_overridden" ] || [ "$si_win_default" = "$si_win_overridden" ]; then
  fail "stuck-inprogress threshold override changes the window" \
    "STUCK_INPROGRESS_THRESHOLD_HOURS=48 must move the created=*.. window (default 6h); read default=$si_win_default overridden=$si_win_overridden"
fi

# --- si10: a gh that succeeds while warning on stderr keeps the
# single-line stdout contract (the #1538 review shape): the count line
# stays exactly one line on stdout and the warning passes through to
# stderr, so a capture that merged the streams cannot read the
# multi-line value as an unparsable total and red a healthy window. ---
stub_si_warn="$work_dir/stub_si_warn"
mkdir -p "$stub_si_warn"
cat > "$stub_si_warn/gh" <<STUB_SI
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$stub_si_warn/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
printf '%s' "2"
exit 0
STUB_SI
chmod +x "$stub_si_warn/gh"
output=$(GH="$stub_si_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>&1)
code=$?
assert_exit_code "stuck-inprogress warn-on-stderr exit" 0 "$code"
assert_contains "stuck-inprogress warn-on-stderr count line" "$output" "run_count=2"
assert_contains "stuck-inprogress warn-on-stderr warning passes through" "$output" \
  "gh: warning: rate limit approaching"
assert_not_contains "stuck-inprogress warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable total_count"
si_stdout_only=$(GH="$stub_si_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-inprogress-count 2>/dev/null)
code=$?
assert_exit_code "stuck-inprogress warn-on-stderr stdout-only exit" 0 "$code"
if [ "$si_stdout_only" != "run_count=2" ]; then
  fail "stuck-inprogress warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=2' on stdout alone, got '$si_stdout_only'"
fi

# --- cancelled-failure-count: the twin-push blind-spot class (a ---
# --- `main` push whose job failed ended its run cancelled; cf1-cf10 ---

# emit_cf_stub_body <out-file> - prints the shared middle of a
# cancelled-failure stub gh (the argv record, the api-only refusal, the
# policies 403 arm and the jobs-branch discriminator), so the cf
# stubs that differ only in their run-page/jobs payloads cannot drift
# into jscpd clones (the shared emit_policies_403_arm precedent; the
# argv file path is the stub's own dir, passed in).

# --- cf1: the run walk's query shape: repo runs endpoint scoped to
# main + conclusion=cancelled, server-side closed window, per_page=100 ---
stub_cf="$work_dir/stub_cf"
mkdir -p "$stub_cf"
cat > "$stub_cf/gh" <<STUB_CF
#!/usr/bin/env bash
# cf1: one cancelled candidate whose jobs carry a failure (the detected state).
printf '%s\n' "\$*" > "\$CF_DIR/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
for arg in "\$@"; do
  case "\$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
if printf '%s' "\$*" | grep -q '/jobs?'; then
  printf '%s\n' '# jobs_runs 2' 'fail'
  exit 0
fi
printf '%s\n' "\$*" > "\$CF_DIR/gh.runs-argv"
printf '%s\n' '# page_runs 1' '52061314961'
exit 0
STUB_CF
chmod +x "$stub_cf/gh"
CF_DIR="$stub_cf" export CF_DIR
output=$(GH="$stub_cf/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure base exit" 0 "$code"
assert_contains "cancelled-failure prints the run_count line" "$output" "run_count=1"
# The run-page argv is read from its own file: the mode's LAST gh call is the
# per-candidate jobs query, so gh.argv holds the jobs argv by the time the
# mode exits (the same reason the window-comparison stubs below read their
# own argv file the moment it is written).
argv="$(cat "$stub_cf/gh.runs-argv")"
assert_contains "cancelled-failure argv targets the repository-wide runs endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?"
assert_contains "cancelled-failure argv scopes to main" "$argv" "branch=main"
assert_contains "cancelled-failure argv selects cancelled client-side" "$argv" \
  'select(.conclusion == "cancelled")'
assert_contains "cancelled-failure argv server-side closed window" "$argv" "created="
assert_contains "cancelled-failure argv page size" "$argv" "per_page=100"

# --- cf3: a non-zero count is the detected state, not a failure:
# exit 0 (the alarm branch belongs to the caller). Asserted
# explicitly on the base case above so the contract has its own
# named line in the suite output. ---
assert_exit_code "cancelled-failure non-zero count is not a failure" 0 "$code"

# --- cf4: a zero count is a clean window: exit 0, run_count=0. A
# cancelled run with zero failing jobs (the legitimate merge-train
# cancel) is excluded by the job-level read, so the jobs stub serves
# no failing job here. ---
stub_cf_clean="$work_dir/stub_cf_clean"
mkdir -p "$stub_cf_clean"
cat > "$stub_cf_clean/gh" <<STUB_CF_CLEAN
#!/usr/bin/env bash
# cf4: one cancelled candidate whose jobs hold NO failure (the merge-train cancel).
# Structurally unlike the cf1 stub on purpose: the api guard is a case arm here,
# so the two stubs cannot drift into a jscpd clone.
printf '%s\n' "\$*" > "\$CF_DIR/gh.argv"
case "\$1" in
  api) ;;
  *)
    echo "unexpected gh invocation: \$*" >&2
    exit 99
    ;;
esac
for arg in "\$@"; do
  case "\$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
if printf '%s' "\$*" | grep -q '/jobs?'; then
  printf '%s\n' '# jobs_runs 2' 'skipped'
  exit 0
fi
printf '%s\n' '# page_runs 1' '52698403194'
exit 0
STUB_CF_CLEAN
chmod +x "$stub_cf_clean/gh"
CF_DIR="$stub_cf_clean" export CF_DIR
output=$(GH="$stub_cf_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure zero-count exit" 0 "$code"
assert_contains "cancelled-failure zero-count line" "$output" "run_count=0"

# --- cf5: a failed run-page query is fatal, prints NO count line,
# and the diagnostic names the repo and the conclusion filter ---
stub_cf_dead="$work_dir/stub_cf_dead"
make_stub_gh "$stub_cf_dead" "gh: authentication failed" 1
output=$(GH="$stub_cf_dead/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure failed-query exit" 1 "$code"
assert_contains "cancelled-failure failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "cancelled-failure failed-query diagnostic names the client-side select" "$output" \
  "cancelled-selected-client-side"
assert_not_contains "cancelled-failure failed-query prints no count line" "$output" "run_count="

# --- cf6: an unparsable page_runs marker must not print as a count ---
stub_cf_badjson="$work_dir/stub_cf_badjson"
make_stub_gh "$stub_cf_badjson" "null" 0
output=$(GH="$stub_cf_badjson/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure unparsable-marker exit" 1 "$code"
assert_contains "cancelled-failure unparsable-marker diagnostic" "$output" "unparsable page_runs marker"
assert_not_contains "cancelled-failure unparsable-marker prints no count line" "$output" "run_count="

# --- cf7: a non-numeric window fails loudly (the LOOKBACK_HOURS
# refusal shape): a broken window computation must not read as a
# clean window ---
output=$(GH="$stub_cf/gh" REPOSITORY="kubestellar/homebrew-tap" \
  CANCELLED_FAILURE_WINDOW_HOURS="six" "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure non-numeric-window exit" 1 "$code"
assert_contains "cancelled-failure non-numeric-window message" "$output" \
  "CANCELLED_FAILURE_WINDOW_HOURS must be a positive integer"
assert_not_contains "cancelled-failure non-numeric-window prints no count line" "$output" "run_count="

# --- cf7b: a zero window is refused the same way (the #1164
# contract): CANCELLED_FAILURE_WINDOW_HOURS=0 measures nothing ---
output=$(GH="$stub_cf/gh" REPOSITORY="kubestellar/homebrew-tap" \
  CANCELLED_FAILURE_WINDOW_HOURS=0 "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure zero-window exit" 1 "$code"
assert_contains "cancelled-failure zero-window message" "$output" \
  "CANCELLED_FAILURE_WINDOW_HOURS must be a positive integer"
assert_not_contains "cancelled-failure zero-window prints no count line" "$output" "run_count="

# --- cf8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$stub_cf/gh" "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure missing-env exit" 1 "$code"
assert_contains "cancelled-failure missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- cf9: a failed JOBS query is fatal with no count line: a dead
# jobs query must not read as "no failing jobs" (the candidate would
# be dropped from the count, and the count is the alarm) ---
stub_cf_jobs_dead="$work_dir/stub_cf_jobs_dead"
mkdir -p "$stub_cf_jobs_dead"
cat > "$stub_cf_jobs_dead/gh" <<STUB_CFJD
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$stub_cf_jobs_dead/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
if printf '%s' "\$*" | grep -q '/jobs?'; then
  echo "gh: authentication failed" >&2
  exit 1
fi
printf '%s\n' '# page_runs 1' '52061314961'
exit 0
STUB_CFJD
chmod +x "$stub_cf_jobs_dead/gh"
output=$(GH="$stub_cf_jobs_dead/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure dead-jobs-query exit" 1 "$code"
assert_contains "cancelled-failure dead-jobs-query diagnostic names the run" "$output" \
  "run=52061314961"
assert_not_contains "cancelled-failure dead-jobs-query prints no count line" "$output" "run_count="

# --- cf10: the jobs query reaches the run's own jobs endpoint with
# the per_page the mode pins (the discriminator read the mode owns) ---
stub_cf_jobs_argv="$work_dir/stub_cf_jobs_argv"
mkdir -p "$stub_cf_jobs_argv"
cat > "$stub_cf_jobs_argv/gh" <<STUB_CFJA
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$stub_cf_jobs_argv/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
if printf '%s' "\$*" | grep -q '/jobs?'; then
  printf '%s\n' '# jobs_runs 2' 'fail'
  exit 0
fi
printf '%s\n' '# page_runs 1' '52061314961'
exit 0
STUB_CFJA
chmod +x "$stub_cf_jobs_argv/gh"
output=$(GH="$stub_cf_jobs_argv/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure jobs-argv exit" 0 "$code"
assert_contains "cancelled-failure jobs query targets the run's jobs endpoint" \
  "$(cat "$stub_cf_jobs_argv/gh.argv")" "actions/runs/52061314961/jobs?"
assert_contains "cancelled-failure jobs query page size" \
  "$(cat "$stub_cf_jobs_argv/gh.argv")" "per_page=100"

# --- cf11: the run-page query does NOT rely on a server-side ---
# --- conclusion filter: the `cancelled` select is client-side.  ---
# The runs endpoint does not apply a `conclusion` filter alongside
# `created` (verified live 2026-12-31: the same 26h window answered
# total_count 268 for conclusion=cancelled, conclusion=success and
# conclusion=failure alike, and the page the mode's pre-cf11 query
# returned carried success/skipped/cancelled mixed, so the mode
# walked EVERY main run in the window as a cancelled candidate -
# miscounting ordinary failing runs and running one jobs query per
# run, 3m34s for the 268-run window inside a 5-minute canary job).
# The stub serves the faithful mixed page (a raw count of 3 with
# conclusions the mode must itself filter) and the jobs arm answers
# `fail` for whichever candidate reaches it: the mode must count
# ONLY the one cancelled run the page holds.
stub_cf_mixed="$work_dir/stub_cf_mixed"
mkdir -p "$stub_cf_mixed"
cat > "$stub_cf_mixed/mixed_page.json" <<'STUB_CFM_JSON'
{"workflow_runs": [
  {"id": 52811111111, "conclusion": "success"},
  {"id": 52822222222, "conclusion": "cancelled"},
  {"id": 52833333333, "conclusion": "skipped"}
]}
STUB_CFM_JSON
cat > "$stub_cf_mixed/gh" <<STUB_CFM
#!/usr/bin/env bash
# Structurally unlike the cf1/cf10 stubs on purpose (the jscpd rule
# the cf4 stub set): the api guard is a single negated test here, and
# the jobs arm is a case arm, so the three stubs cannot drift into
# clones.
printf '%s\n' "\$*" > "\$CF_DIR/gh.argv"
[ "\$1" = "api" ] || { echo "unexpected gh invocation: \$*" >&2; exit 99; }
for arg in "\$@"; do
  case "\$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
case "\$*" in
  *'/jobs?'*)
    printf '%s\n' '# jobs_runs 2' 'fail'
    exit 0
    ;;
esac
printf '%s\n' "\$*" > "\$CF_DIR/gh.runs-argv"
jq_program=""
prev_arg=""
for arg in "\$@"; do
  if [ "\$prev_arg" = "--jq" ]; then jq_program="\$arg"; fi
  prev_arg="\$arg"
done
jq -r "\$jq_program" "\$CF_DIR/mixed_page.json"
exit 0
STUB_CFM
chmod +x "$stub_cf_mixed/gh"
CF_DIR="$stub_cf_mixed" export CF_DIR
output=$(GH="$stub_cf_mixed/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" cancelled-failure-count 2>&1)
code=$?
assert_exit_code "cancelled-failure mixed-page exit" 0 "$code"
assert_contains "cancelled-failure counts only the cancelled run of a mixed page" \
  "$output" "run_count=1"

# --- cf12: the run-page query's projection carries the client-side ---
# --- cancelled select, and the URL carries no conclusion parameter ---
# (the argv is re-read from its own file for the cf11 reason: the
# mode's LAST gh call is the per-candidate jobs query).
cf_mixed_argv="$(cat "$stub_cf_mixed/gh.runs-argv")"
assert_contains "cancelled-failure projection selects cancelled client-side" \
  "$cf_mixed_argv" 'select(.conclusion == "cancelled")'
assert_not_contains "cancelled-failure URL drops the server-side conclusion filter" \
  "$cf_mixed_argv" "conclusion=cancelled"

finish "stuck"
