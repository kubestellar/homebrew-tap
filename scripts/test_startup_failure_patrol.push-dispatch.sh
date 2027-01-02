#!/usr/bin/env bash
# test_startup_failure_patrol.push-dispatch.sh - the push-dispatch family's
# slice of the startup-failure-patrol regression suite (issue #1213's
# per-family split shape; this part is issue #1294's script half). The
# push-dispatch-failure-count mode (the push/dispatch startup_failure
# class: runs event=push or event=workflow_dispatch that concluded
# startup_failure, the arms no other detector scopes to), pd1-pd10 plus
# the pd9a warn-arm case.
#
# Usage: scripts/test_startup_failure_patrol.push-dispatch.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- push-dispatch-failure-count: the push/dispatch startup_failure
# class (issue #1294's script half; the 14-run OpenSSF Scorecard push
# streak of 2026-06-24..27 is the recorded live instance, and the
# dispatched copilot-automation run is the preventive sibling member) ---
#

# --- pd1: the query shape: repository-wide runs endpoint,
# status=startup_failure, BOTH window bounds server-side,
# per_page=100, the push/workflow_dispatch event filter riding the
# --jq projection, and the raw-count marker for pagination ---
pd_dir="$work_dir/pd_detected"
mkdir -p "$pd_dir"
printf '# page_runs 100\n' > "$pd_dir/p0"
for i in $(seq 1 66); do printf '%s\n' "$(( 28124166100 + i ))" >> "$pd_dir/p0"; done
printf '# page_runs 30\n28281451972\n28281001544\n' > "$pd_dir/p1"
make_event_caller_stub_gh "$pd_dir" "$pd_dir/p0" "$pd_dir/p1"
output=$(GH="$pd_dir/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch detected-window exit" 0 "$code"
assert_contains "push-dispatch detected count line" "$output" "run_count=68"
pd_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$pd_line_count" -ne 1 ]; then
  fail "push-dispatch single-line contract" "expected exactly one output line, got $pd_line_count"
fi
pd_argv="$(cat "$pd_dir/gh.argv")"
assert_contains "push-dispatch argv repository-wide runs endpoint" "$pd_argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?status=startup_failure"
assert_contains "push-dispatch argv both window bounds server-side" "$pd_argv" \
  "created=2026-12-30T10:00:00Z..2026-12-31T12:00:00Z"
assert_contains "push-dispatch argv page size" "$pd_argv" "per_page=100"
assert_contains "push-dispatch argv event filter selects push" "$pd_argv" \
  '.event == "push"'
assert_contains "push-dispatch argv event filter selects workflow_dispatch" "$pd_argv" \
  '.event == "workflow_dispatch"'
assert_contains "push-dispatch argv raw-count marker" "$pd_argv" '# page_runs'
assert_contains "push-dispatch argv id projection" "$pd_argv" '(.id | tostring)'
pd_calls="$(cat "$pd_dir/gh.calls")"
if [ "$pd_calls" -lt 2 ]; then
  fail "push-dispatch pages on a full mixed page" \
    "the walk must page past a full raw page (100 raw runs, 66 push/dispatch); made $pd_calls call(s)"
fi

# --- pd2: a full mixed page pages on its RAW count even when the
# push/dispatch subset is small (the pagination trap the marker exists
# for): page 1 holds 100 raw runs of which ONE is push/dispatch;
# keying pagination on the filtered count would read the full page as
# partial and silently drop page 2's 40 push/dispatch runs ---
pd_dir2="$work_dir/pd_mixed"
mkdir -p "$pd_dir2"
{ printf '# page_runs 100\n28124166120\n'; } > "$pd_dir2/p0"
{ printf '# page_runs 100\n'; for i in $(seq 1 40); do printf '%s\n' "$(( 28221469500 + i ))"; done; } > "$pd_dir2/p1"
printf '# page_runs 5\n' > "$pd_dir2/p2"
make_event_caller_stub_gh "$pd_dir2" "$pd_dir2/p0" "$pd_dir2/p1" "$pd_dir2/p2"
output=$(GH="$pd_dir2/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch mixed-page exit" 0 "$code"
assert_contains "push-dispatch mixed-page count line" "$output" "run_count=41"
pd_calls2="$(cat "$pd_dir2/gh.calls")"
if [ "$pd_calls2" -lt 3 ]; then
  fail "push-dispatch pages past full mixed pages" \
    "the walk must page past full mixed pages to the partial one; made $pd_calls2 call(s)"
fi

# --- pd3: a clean window (zero push/dispatch runs) prints run_count=0
# and exits 0 (a non-zero count is the detected state, not a failure) ---
pd_dir3="$work_dir/pd_clean"
mkdir -p "$pd_dir3"
printf '# page_runs 0\n' > "$pd_dir3/p0"
make_event_caller_stub_gh "$pd_dir3" "$pd_dir3/p0"
output=$(GH="$pd_dir3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch clean-window exit" 0 "$code"
assert_contains "push-dispatch clean-window count line" "$output" "run_count=0"

# --- pd4: a failed query is fatal, prints NO count line, and the
# diagnostic names the repo, the page and the window ---
pd_dir4="$work_dir/pd_dead"
mkdir -p "$pd_dir4"
cat > "$pd_dir4/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
echo "gh: authentication failed" >&2
exit 1
STUB
chmod +x "$pd_dir4/gh"
output=$(GH="$pd_dir4/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch failed-query exit" 1 "$code"
assert_contains "push-dispatch failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "push-dispatch failed-query diagnostic names the page" "$output" "page=1"
assert_contains "push-dispatch failed-query diagnostic names the window" "$output" \
  "window=2026-12-30T10:00:00Z..2026-12-31T12:00:00Z"
assert_not_contains "push-dispatch failed-query prints no count line" "$output" "run_count="

# --- pd5: an unparsable run id is fatal rather than an undercount ---
pd_dir5="$work_dir/pd_badid"
mkdir -p "$pd_dir5"
printf '# page_runs 2\nnot-an-id\n' > "$pd_dir5/p0"
make_event_caller_stub_gh "$pd_dir5" "$pd_dir5/p0"
output=$(GH="$pd_dir5/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch unparsable-id exit" 1 "$code"
assert_contains "push-dispatch unparsable-id diagnostic" "$output" "unparsable run id 'not-an-id'"
assert_contains "push-dispatch unparsable-id diagnostic names the page" "$output" "page=1"
assert_not_contains "push-dispatch unparsable-id prints no count line" "$output" "run_count="

# --- pd6: an unparsable page_runs marker is fatal (a corrupt or
# stub-drifted response must not read as a partial page of zero) ---
pd_dir6="$work_dir/pd_badmarker"
mkdir -p "$pd_dir6"
printf 'no marker at all\n' > "$pd_dir6/p0"
make_event_caller_stub_gh "$pd_dir6" "$pd_dir6/p0"
output=$(GH="$pd_dir6/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch unparsable-marker exit" 1 "$code"
assert_contains "push-dispatch unparsable-marker diagnostic" "$output" "unparsable page_runs"
assert_not_contains "push-dispatch unparsable-marker prints no count line" "$output" "run_count="

# --- pd7: a non-numeric PUSH_DISPATCH_WINDOW_HOURS fails loudly (the
# LOOKBACK_HOURS / EVENT_CALLER_WINDOW_HOURS refusal shape) ---
output=$(GH="$pd_dir3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  PUSH_DISPATCH_WINDOW_HOURS="twenty-six" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch non-numeric-window exit" 1 "$code"
assert_contains "push-dispatch non-numeric-window message" "$output" \
  "PUSH_DISPATCH_WINDOW_HOURS must be a positive integer"
assert_not_contains "push-dispatch non-numeric-window prints no count line" "$output" "run_count="

# --- pd7b: an octal-SHAPED PUSH_DISPATCH_WINDOW_HOURS (digit-only,
# leading zero) and a zero window are refused the same way (the
# stranded mode's sc18 contract, ported): bash's arithmetic reads
# '08' as an octal literal and fails, leaving since_epoch unset and
# the query going out with no lower bound; '0' is a zero-width
# window that measures nothing - both are false all-clears ---
pd_dir3b="$work_dir/pd_octal"
mkdir -p "$pd_dir3b"
printf '# page_runs 0\n' > "$pd_dir3b/p0"
make_event_caller_stub_gh "$pd_dir3b" "$pd_dir3b/p0"
for pd_octal_value in 08 09 010 0; do
  output=$(GH="$pd_dir3b/gh" REPOSITORY="kubestellar/homebrew-tap" \
    PUSH_DISPATCH_WINDOW_HOURS="$pd_octal_value" \
    "$SCRIPT" push-dispatch-failure-count 2>&1)
  code=$?
  assert_exit_code "push-dispatch octal-window exit ($pd_octal_value)" 1 "$code"
  assert_contains "push-dispatch octal-window message ($pd_octal_value)" "$output" \
    "PUSH_DISPATCH_WINDOW_HOURS must be a positive integer"
  assert_not_contains "push-dispatch octal-window prints no count line ($pd_octal_value)" \
    "$output" "run_count="
done

# --- pd7c: a value that reaches the arithmetic still parses base 10
# (the 10# belt under the guard's braces, the stranded mode's sc19
# shape): a plain two-digit window moves the created= bound by
# exactly that many hours ---
pd_dir3c="$work_dir/pd_base10"
mkdir -p "$pd_dir3c"
printf '# page_runs 0\n' > "$pd_dir3c/p0"
make_event_caller_stub_gh "$pd_dir3c" "$pd_dir3c/p0"
output=$(GH="$pd_dir3c/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" PUSH_DISPATCH_WINDOW_HOURS=13 \
  "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch base-10 window exit" 0 "$code"
assert_contains "push-dispatch base-10 window bound reaches the query" \
  "$(cat "$pd_dir3c/gh.argv")" \
  "created=2026-12-30T23:00:00Z..2026-12-31T12:00:00Z"

# --- pd8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$pd_dir3/gh" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch missing-env exit" 1 "$code"
assert_contains "push-dispatch missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- pd9: a page-cap-exhausted walk is FATAL, naming the cap and the
# fetched total, never printing the walked-so-far count (a truncated
# window must never read as a clean one - the #846 class's contract;
# a small push/dispatch subset on those pages would read as CLEAN) ---
pd_dir8="$work_dir/pd_cap"
mkdir -p "$pd_dir8"
printf '# page_runs 100\n28124166120\n' > "$pd_dir8/full"
pd_pages=()
for _ in $(seq 1 10); do pd_pages+=("$pd_dir8/full"); done
make_event_caller_stub_gh "$pd_dir8" "${pd_pages[@]}"
output=$(GH="$pd_dir8/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch page-cap exit" 1 "$code"
assert_contains "push-dispatch page-cap diagnostic" "$output" "page cap exhausted"
assert_contains "push-dispatch page-cap diagnostic names the cap" "$output" \
  "raise PUSH_DISPATCH_MAX_PAGES (currently 10 pages x 100 runs)"
assert_not_contains "push-dispatch page-cap prints no count line" "$output" "run_count="

# --- pd9a: a gh that succeeds while warning on stderr keeps the
# single-line stdout contract for the walk (the #1538 shape, the
# event-caller mode's e10a twin for this arm): the warning passes
# through to stderr while the page still parses, so a rate-limit
# notice cannot read as an unparsable page and red a healthy window ---
pd_dir9a="$work_dir/pd_warn"
mkdir -p "$pd_dir9a"
cat > "$pd_dir9a/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
if [ "$1" != "api" ]; then
  echo "unexpected gh invocation: $*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
printf '# page_runs 1\n28124166120\n'
exit 0
STUB
chmod +x "$pd_dir9a/gh"
output=$(GH="$pd_dir9a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch warn-on-stderr exit" 0 "$code"
assert_contains "push-dispatch warn-on-stderr count line" "$output" "run_count=1"
assert_contains "push-dispatch warn-on-stderr warning passes through" "$output" \
  "gh: warning: rate limit approaching"
assert_not_contains "push-dispatch warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable page_runs"
pd_warn_stdout_only=$(GH="$pd_dir9a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>/dev/null)
code=$?
assert_exit_code "push-dispatch warn-on-stderr stdout-only exit" 0 "$code"
if [ "$pd_warn_stdout_only" != "run_count=1" ]; then
  fail "push-dispatch warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=1' on stdout alone, got '$pd_warn_stdout_only'"
fi

# --- pd10: the push and dispatch arms partition the burst arm's
# space: the projection selects push and workflow_dispatch only, so a
# pull_request_target run the burst arm owns is never double-counted
# here (the partition property the watch-table widening rides on) ---
pd_dir10="$work_dir/pd_partition"
mkdir -p "$pd_dir10"
printf '# page_runs 3\n28124166120\n28138928457\n28194799734\n' > "$pd_dir10/p0"
make_event_caller_stub_gh "$pd_dir10" "$pd_dir10/p0"
output=$(GH="$pd_dir10/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-31 12:00 UTC" "$SCRIPT" push-dispatch-failure-count 2>&1)
code=$?
assert_exit_code "push-dispatch partition exit" 0 "$code"
pd_partition_argv="$(cat "$pd_dir10/gh.argv")"
if printf '%s\n' "$pd_partition_argv" | grep -q 'pull_request_target'; then
  fail "push-dispatch projection never selects the burst arm's event" \
    "the projection must select push and workflow_dispatch only; argv carried pull_request_target"
fi

finish "push-dispatch"
