#!/usr/bin/env bash
# test_startup_failure_patrol.list-runs.sh - the list-runs family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The Actions-API query, the lookback window, the burst cutoff, pagination and the page-cap verification.
#
# Usage: scripts/test_startup_failure_patrol.list-runs.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- list-runs: query shape ---
stub_query="$work_dir/stub_query"
# Two fresh runs (relative to any date the test runs at, via a very
# large lookback) and one old run (lookback 0 excludes everything).
# The leading `# page_runs 3` line mirrors the first line the real
# `gh api --jq` emits (the page's raw run count, before the
# pull_request_target filter): list-runs must consume it for its stop
# condition and strip it from stdout, where the workflow greps for the
# run count.
make_stub_gh "$stub_query" "# page_runs 3
111	PR Verifier	2026-12-05T02:01:12Z	branch-a
112	Greetings	2026-12-05T02:01:11Z	branch-a
113	AI Fix with Copilot	2026-10-01T00:00:00Z	branch-old
" 0
output=$(GH="$stub_query/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs base exit" 0 "$code"
assert_contains "list-runs fresh run kept" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'
assert_contains "list-runs second run kept" "$output" \
  $'112\tGreetings\t2026-12-05T02:01:11Z\tbranch-a'
assert_not_contains "list-runs strips page-count marker" "$output" \
  "# page_runs"

argv="$(cat "$stub_query/gh.argv")"
# The endpoint must keep the status filter and the page size; the
# created= window parameter and page numbering are asserted by the
# pagination cases below (#846).
assert_contains "list-runs argv api endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?status=startup_failure&created="
assert_contains "list-runs argv keeps page size" "$argv" "per_page=100"
assert_contains "list-runs argv event filter" "$argv" \
  'select(.event == "pull_request_target")'
assert_contains "list-runs argv tsv projection" "$argv" '@tsv'
assert_contains "list-runs argv emits page run count" "$argv" '# page_runs'

# --- list-runs: lookback filter drops old runs ---
# A narrow positive window (500h) drops the old run while keeping
# the fresh ones. NOW pins the walk's clock beside its fixtures (the
# env-clock contract patrol-body's tests already use): the 2026-10-01
# fixture is ~1636h before the pinned clock (outside 500h) while the
# 2026-12-05 fixtures sit 74h inside it, so the case cannot age out
# the way the unpinned pre-#1232 shape did on 2026-12-26. POLICY_CUTOFF
# at epoch 0 keeps the cutoff from masking the filter's own drop.
# (Pre-#1164 used LOOKBACK_HOURS=0; the zero window refuses by
# contract, so a positive window replaces it.)
output=$(GH="$stub_query/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 04:00 UTC" \
  LOOKBACK_HOURS=500 POLICY_CUTOFF=1970-01-01T00:00:00Z \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs lookback-drop exit" 0 "$code"
assert_not_contains "list-runs lookback-drop drops old" "$output" "branch-old"
assert_contains "list-runs lookback-drop keeps fresh" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'

# --- list-runs: the window bound derives from NOW, not the wall ---
# --- clock (the #1232 anchoring contract)                        ---
# A pinned clock in the PAST with a narrow window whose bound sits
# BETWEEN the two fixture timestamps: the 2026-12-05T02:01 run is
# ~2h before the pinned 04:00 clock (inside a 26h window), the
# 2026-10-01 run is ~1636h before it (outside), and the 2026-12-05
# fixtures are years before any wall clock the suite runs at after
# 2026 - so a mode that quietly reverts to a bare wall-clock
# `date -u -d "26 hours ago"` (the pre-#1232 shape, one bound
# re-introduction away) drops BOTH fresh-pinned fixtures and fails
# the kept assertion on the FIRST post-revert run at any wall clock,
# not on a fuse date. The dropped assertion (branch-old must stay
# dropped) pins the same bound from the other side, so a bound that
# wanders either way fails one of the two.
output=$(GH="$stub_query/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=26 POLICY_CUTOFF=1970-01-01T00:00:00Z \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs now-anchored-window exit" 0 "$code"
assert_contains "list-runs now-anchored-window keeps the pinned day's fresh run" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'
assert_not_contains "list-runs now-anchored-window drops the pinned day's old run" "$output" \
  "branch-old"

# --- list-runs: LOOKBACK_HOURS refusal (the #1164 contract) - a
# non-numeric, zero, or leading-zero value must fail loudly
# (exit 1, the refusal message, no run lines), never walk with an
# empty lower bound or a zero-width window that reads as a clean
# burst window. An UNSET or empty value is the var's 26h default
# via ${VAR:-26}, which is why no refusal case pins the empty
# shape ---
for lr_bad_value in abc 0 08 010; do
  output=$(GH="$stub_query/gh" REPOSITORY="kubestellar/homebrew-tap" \
    LOOKBACK_HOURS="$lr_bad_value" "$SCRIPT" list-runs 2>&1)
  code=$?
  assert_exit_code "list-runs bad-window exit ($lr_bad_value)" 1 "$code"
  assert_contains "list-runs bad-window message ($lr_bad_value)" "$output" \
    "LOOKBACK_HOURS must be a positive integer"
  assert_not_contains "list-runs bad-window prints no run line ($lr_bad_value)" \
    "$output" "branch-a"
done


# --- list-runs: pagination concatenates pages past the 100-run cap ---
# The 2026-12-04/05 burst produced 107 in-window pull_request_target
# startup_failure runs in this repository; a single per_page=100 page
# silently truncates the window (#846). A stubbed gh serving two pages
# (a full page of 100, then a partial page of 7) must yield all 107
# runs: the burst report's count and its oldest runs (which establish
# burst duration) both come from the tail of the window.
make_page_stub_gh() {
  # make_page_stub_gh <dir> <page1_tsv_file> [<page2_tsv_file> ...]
  # Serves <page1_tsv_file> for the first gh api call, <page2_tsv_file>
  # for the second (page=2), and so on for each further page file
  # given, recording each argv to $dir/gh.argv.<n>. Calls beyond the
  # last page file fail the stub so a runaway loop is caught rather
  # than silently served empty pages.
  local dir="$1"
  shift
  mkdir -p "$dir"
  {
    printf '#!/usr/bin/env bash\n'
    # dir and the page list are the only generated parts; the quoted
    # heredoc below needs no escaping because it reads them at run
    # time rather than expanding them at generation time.
    printf "dir='%s'\n" "$dir"
    printf 'pages=('
    printf " '%s'" "$@"
    printf ')\n'
    # The shared 403 arm (emit_policies_403_arm above): the page
    # stub's numbered-page bookkeeping must stay keyed on run-page
    # requests only.
    emit_policies_403_arm
    cat <<'STUB'
printf '%s\n' "$*" > "$dir/gh.argv.$(ls "$dir" | grep -c '^gh\.argv\.' | xargs -I{} expr {} + 1)"
if [ "$1" != "api" ]; then
  echo "unexpected gh invocation: $*" >&2
  exit 99
fi
calls=$(ls "$dir" | grep -c '^gh\.argv\.' || true)
if [ "$calls" -ge 1 ] && [ "$calls" -le "${#pages[@]}" ]; then
  cat "${pages[$((calls - 1))]}"
  exit 0
fi
echo "unexpected extra gh api call #${calls}: $*" >&2
exit 99
STUB
  } > "$dir/gh"
  chmod +x "$dir/gh"
}

stub_pages="$work_dir/stub_pages"
mkdir -p "$stub_pages"
# 100 runs on page 1 (ids 1..100), 7 on page 2 (ids 101..107), all
# fresh relative to the huge lookback the test passes. Each page's
# leading `# page_runs <n>` marker carries the page's raw run count
# (what the real --jq emits first), so page 1 reads as full and page 2
# as partial.
{
  printf '# page_runs 100\n'
  for i in $(seq 1 100); do
    printf '%s\tPR Verifier\t2026-12-05T02:00:00Z\tbranch-a\n' "$i"
  done
} > "$stub_pages/page1.tsv"
{
  printf '# page_runs 7\n'
  for i in $(seq 101 107); do
    printf '%s\tGreetings\t2026-12-04T13:00:00Z\tbranch-b\n' "$i"
  done
} > "$stub_pages/page2.tsv"
make_page_stub_gh "$stub_pages" "$stub_pages/page1.tsv" "$stub_pages/page2.tsv"
output=$(GH="$stub_pages/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs pagination exit" 0 "$code"
assert_contains "list-runs pagination keeps page-1 tail" "$output" \
  $'100\tPR Verifier\t2026-12-05T02:00:00Z\tbranch-a'
assert_contains "list-runs pagination keeps page-2 head" "$output" \
  $'101\tGreetings\t2026-12-04T13:00:00Z\tbranch-b'
assert_contains "list-runs pagination keeps page-2 tail" "$output" \
  $'107\tGreetings\t2026-12-04T13:00:00Z\tbranch-b'
assert_not_contains "list-runs pagination strips marker" "$output" \
  "# page_runs"
# Count TSV run lines, not every output line: the loud
# policy-lookup fallback warning is part of the contract now (the
# policies endpoint answers the 403 shape live), and it must not
# read as an extra run.
run_total="$(printf '%s\n' "$output" | grep -c "$(printf '\t')" || true)"
if [ "$run_total" -ne 107 ]; then
  fail "list-runs pagination total count" \
    "expected 107 runs across both pages, got $run_total (the patrol is capped at one page of 100 - #846)"
fi

# page=2 must have been requested (the pagination contract itself)
second_argv="$(cat "$stub_pages/gh.argv.2")"
assert_contains "list-runs pagination requests page 2" "$second_argv" "page=2"
# the first page request must carry the server-side window filter so
# page 1 is bounded to the lookback by the API rather than by luck of
# newest-first ordering (#846): a created=<timestamp>..* parameter.
first_argv="$(cat "$stub_pages/gh.argv.1")"
assert_contains "list-runs first page carries created filter" "$first_argv" "created="
assert_contains "list-runs created filter is open-ended" "$first_argv" "..*"

# --- list-runs: a partial first page stops pagination (no page=2) ---
stub_partial="$work_dir/stub_partial"
mkdir -p "$stub_partial"
printf '# page_runs 1\n111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a\n' > "$stub_partial/page1.tsv"
: > "$stub_partial/page2.tsv"
make_page_stub_gh "$stub_partial" "$stub_partial/page1.tsv" "$stub_partial/page2.tsv"
output=$(GH="$stub_partial/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs partial-page exit" 0 "$code"
assert_contains "list-runs partial-page keeps run" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'
if [ -e "$stub_partial/gh.argv.2" ]; then
  fail "list-runs partial-page stops paginating" \
    "a page with fewer than per_page results is the last page; a second gh api call was made anyway"
fi

# --- list-runs: a mixed-event full page keeps paginating ---
# The stop condition must compare the page's RAW run count (all
# startup_failure runs the API returned, before the pull_request_target
# filter) against per_page, not the filtered TSV line count: a full
# page whose 100 raw runs include non-PR-triggered ones (schedule,
# push) drops below 100 after the jq event filter, and comparing the
# filtered count reads it as partial and silently re-truncates the
# window #846 opened up, oldest runs first. During the org-wide burst,
# mixed-event pages are the expected case. The stub serves two full
# raw pages (100 raw runs each, 80 pull_request_target each) and a
# genuinely partial third page: the patrol must reach page 3 and
# report all 167 in-window runs.
stub_mixed="$work_dir/stub_mixed"
mkdir -p "$stub_mixed"
{
  printf '# page_runs 100\n'
  for i in $(seq 1 80); do
    printf '%s\tPR Verifier\t2026-12-05T02:00:00Z\tbranch-a\n' "$i"
  done
} > "$stub_mixed/page1.tsv"
{
  printf '# page_runs 100\n'
  for i in $(seq 81 160); do
    printf '%s\tPR Verifier\t2026-12-05T01:30:00Z\tbranch-c\n' "$i"
  done
} > "$stub_mixed/page2.tsv"
{
  printf '# page_runs 20\n'
  for i in $(seq 161 167); do
    printf '%s\tGreetings\t2026-12-04T13:00:00Z\tbranch-b\n' "$i"
  done
} > "$stub_mixed/page3.tsv"
# Three pages, so the two mixed-event full pages do not exhaust the
# stub before the partial one: a stub that only served two pages
# cannot distinguish "kept paginating" from "ran out of stub".
make_page_stub_gh "$stub_mixed" "$stub_mixed/page1.tsv" \
  "$stub_mixed/page2.tsv" "$stub_mixed/page3.tsv"
output=$(GH="$stub_mixed/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs mixed-event exit" 0 "$code"
assert_contains "list-runs mixed-event keeps page-1 tail" "$output" \
  $'80\tPR Verifier\t2026-12-05T02:00:00Z\tbranch-a'
assert_contains "list-runs mixed-event keeps page-2 head" "$output" \
  $'81\tPR Verifier\t2026-12-05T01:30:00Z\tbranch-c'
assert_contains "list-runs mixed-event keeps page-2 tail" "$output" \
  $'160\tPR Verifier\t2026-12-05T01:30:00Z\tbranch-c'
assert_contains "list-runs mixed-event keeps page-3 run" "$output" \
  $'167\tGreetings\t2026-12-04T13:00:00Z\tbranch-b'
# TSV run lines only (the loud 403-fallback warning must not read
# as an extra run - the same rule as the pagination total above).
mixed_total="$(printf '%s\n' "$output" | grep -c "$(printf '\t')" || true)"
if [ "$mixed_total" -ne 167 ]; then
  fail "list-runs mixed-event total count" \
    "expected 167 runs across three pages, got $mixed_total (a mixed-event full page reads as partial and stops pagination early - the #846 regression the reviewer flagged)"
fi
# page=3 must have been requested: the mixed-event full pages must not
# stop pagination at page 1 or 2.
if [ ! -e "$stub_mixed/gh.argv.3" ]; then
  fail "list-runs mixed-event requests page 3" \
    "a full page whose raw count is per_page must page on even when its event-filtered count is below per_page; page 3 was never requested"
fi
third_argv="$(cat "$stub_mixed/gh.argv.3")"
assert_contains "list-runs mixed-event page-3 argv" "$third_argv" "page=3"

# --- list-runs: a window the page cap cannot cover is exit 1, never a ---
# --- silent truncated report (the #846 class, one tier up)            ---
# MAX_PAGES is 10 pages x 100 raw runs; the 2026-12-04/05 burst put 107
# in-window runs in this repository and the org-wide class scales with
# PR traffic, so a window of 1000+ raw runs is the "big day" case the
# cap exists for. Before this guard, such a window stopped at 10 full
# pages with exit 0 and no signal anywhere: the workflow's run_count,
# the burst body's counts and the PATROL_SUMMARY record all carried
# 1000 (a ceiling) as if it were the window, and the dropped runs were
# the oldest ones - the half that establishes burst duration. The stub
# serves 10 full pages (100 raw runs each) with the API's own
# total_count for the window (1200) carried on every page as the
# `# window_total` marker: the mode must fail loudly with both numbers
# instead of reporting 1000 of 1200 runs.
make_capped_stub_gh() {
  # make_capped_stub_gh <dir> <window_total_or_empty>
  # Serves MAX_PAGES full pages of 100 raw runs each, recording each
  # argv. When <window_total_or_empty> is non-empty, every page also
  # carries the `# window_total <n>` marker the real --jq projection
  # emits from the API response's total_count field; when empty, the
  # pages carry no total to verify against (the unverified-capped
  # case below).
  local dir="$1" window_total="$2"
  mkdir -p "$dir"
  {
    printf '#!/usr/bin/env bash\n'
    printf "dir='%s'\n" "$dir"
    printf "window_total='%s'\n" "$window_total"
    # The shared 403 arm (emit_policies_403_arm above): the capped
    # stub serves run pages only, and its numbering must stay keyed
    # on run-page requests.
    emit_policies_403_arm
    cat <<'STUB'
printf '%s\n' "$*" > "$dir/gh.argv.$(ls "$dir" | grep -c '^gh\.argv\.' | xargs -I{} expr {} + 1)"
if [ "$1" != "api" ]; then
  echo "unexpected gh invocation: $*" >&2
  exit 99
fi
calls=$(ls "$dir" | grep -c '^gh\.argv\.' || true)
if [ -n "$window_total" ]; then
  printf '# window_total %s\n' "$window_total"
fi
printf '# page_runs 100\n'
start=$(( (calls - 1) * 100 + 1 ))
end=$(( calls * 100 ))
for i in $(seq "$start" "$end"); do
  printf '%s\tPR Verifier\t2026-12-05T02:00:00Z\tbranch-cap\n' "$i"
done
STUB
  } > "$dir/gh"
  chmod +x "$dir/gh"
}

stub_capped="$work_dir/stub_capped"
make_capped_stub_gh "$stub_capped" "1200"
output=$(GH="$stub_capped/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs capped-window exit" 1 "$code"
assert_contains "list-runs capped-window diagnostic" "$output" \
  "page cap truncated the window"
assert_contains "list-runs capped-window names API total" "$output" \
  "the API reports 1200 startup_failure runs"
assert_contains "list-runs capped-window names fetched total" "$output" \
  "fetched only 1000"
assert_contains "list-runs capped-window names the remedy" "$output" \
  "raise MAX_PAGES"
# The run lines themselves stay off stdout: the failure is the
# diagnostic on stderr, not a partial report an operator could mistake
# for the whole window (2>&1 in the test harness merges the streams,
# so assert the diagnostic appears exactly once and no TSV row leaks
# past the failure).
if [ "$(printf '%s\n' "$output" | grep -c 'branch-cap')" -ne 0 ]; then
  fail "list-runs capped-window emits no partial report" \
    "the capped window must fail with the diagnostic alone, not emit the 1000 fetched runs as a report"
fi

# --- list-runs: a capped window fully covered by the fetched pages ---
# --- stays exit 0 (the cap check must not false-alarm)              ---
# total_count equal to the fetched total means the window held exactly
# the runs the walk collected: the report is complete and the mode
# must not fail. This is the boundary case between "capped and
# truncated" and "capped and complete"; a guard that only keyed on
# page-count would fail here and red a healthy patrol every day the
# window happens to land on exactly MAX_PAGES x PER_PAGE runs.
stub_exact="$work_dir/stub_exact"
make_capped_stub_gh "$stub_exact" "1000"
output=$(GH="$stub_exact/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs capped-exact exit" 0 "$code"
exact_total="$(printf '%s\n' "$output" | grep -c 'branch-cap' || true)"
if [ "$exact_total" -ne 1000 ]; then
  fail "list-runs capped-exact total count" \
    "expected the complete 1000-run window on stdout, got $exact_total (a fully covered capped window must report in full, not fail or truncate)"
fi

# --- list-runs: a capped window with no total_count to verify ---
# --- against is exit 1 (unverified, not assumed complete)       ---
# The total_count cross-check needs the API response to carry the
# field. A stub (or an API variant) that omits it cannot be verified
# either way; the walk must say so and fail rather than treat the
# silence as "the window was complete" - that assumption is exactly
# the silent truncation this guard exists to close.
stub_nototal="$work_dir/stub_nototal"
make_capped_stub_gh "$stub_nototal" ""
output=$(GH="$stub_nototal/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs capped-nototal exit" 1 "$code"
assert_contains "list-runs capped-nototal diagnostic" "$output" \
  "carried no total_count to verify the window against"

# --- list-runs: a non-numeric window_total marker reads as absent ---
# A corrupt marker (`NaN`, empty digits) must not crash the -gt
# comparison mid-diagnostic: the guard treats it as absent and falls
# into the unverified-capped branch, so the failure mode stays the
# documented one instead of a bash arithmetic error with the exit
# status of the comparison (0) leaking a truncated window as success.
stub_badtotal="$work_dir/stub_badtotal"
make_capped_stub_gh "$stub_badtotal" "NaN"
output=$(GH="$stub_badtotal/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs capped-badtotal exit" 1 "$code"
assert_contains "list-runs capped-badtotal diagnostic" "$output" \
  "carried no total_count to verify the window against"
assert_not_contains "list-runs capped-badtotal no arithmetic error" \
  "$output" "integer expression expected"

# --- list-runs: the window_total marker never reaches stdout ---
# The `# window_total <n>` marker is pagination bookkeeping like
# `# page_runs`: the workflow greps list-runs output for the run count
# and pipes it to patrol-body, so a stray marker line would corrupt
# run_count and render as a broken table row. A window small enough to
# fit one partial page (which carries the marker from the same --jq
# projection) must come back marker-free.
stub_marker="$work_dir/stub_marker"
make_stub_gh "$stub_marker" "# window_total 3
# page_runs 3
111	PR Verifier	2026-12-05T02:01:12Z	branch-a
112	Greetings	2026-12-05T02:01:11Z	branch-a
113	AI Fix with Copilot	2026-12-05T01:30:58Z	branch-b
" 0
output=$(GH="$stub_marker/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs marker-strip exit" 0 "$code"
assert_not_contains "list-runs strips window-total marker" "$output" \
  "# window_total"
assert_not_contains "list-runs strips page-count marker" "$output" \
  "# page_runs"
assert_contains "list-runs marker-strip keeps runs" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'

# --- list-runs: the window_total check needs the created filter on ---
# --- every page's argv (the query shape the total describes)       ---
# The total_count the cap check compares against is the API's count
# for the SAME query the walk issues - status, created window and
# per_page all bound - so the pages whose sum it is checked against
# must keep the created= window parameter. This is the same argv pin
# the canary's run-count modes carry since #903.
capped_argv="$(cat "$stub_capped/gh.argv.1")"
assert_contains "list-runs capped page argv keeps created filter" \
  "$capped_argv" "created="
assert_contains "list-runs capped page argv keeps status filter" \
  "$capped_argv" "status=startup_failure"
assert_contains "list-runs capped page argv keeps page size" \
  "$capped_argv" "per_page=100"

# --- list-runs: the burst cutoff drops settled pre-policy history ---
# --- (the console #25668 canonical fix, ported): a run created    ---
# --- before the repository Actions policy allowing               ---
# --- pull_request_target existed cannot evidence a current        ---
# --- failure. The earliest enabling policy starts at 15:15Z. Its ---
# --- 15:20Z run would be lost with the default or later policy.  ---
make_policy_stub_gh() {
  # make_policy_stub_gh <dir> <runs_tsv> <policy_created> <allow_event>
  # Serves two active policies, later one first. For both the list and
  # detail endpoints, evaluate the caller's --jq projection as gh does.
  local dir="$1" runs_tsv="$2" policy_created="$3" allow_event="$4"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
url=""
projection=""
while [ "\$#" -gt 0 ]; do
  case "\$1" in
    repos/*) url="\$1" ;;
    --jq) projection="\$2"; shift ;;
  esac
  shift
done
case "\$url" in
  repos/kubestellar/homebrew-tap/actions/policies)
    payload='{"total_count":2,"policies":[
      {"id":28098,"created_at":"2026-12-09T15:40:00Z","enforcement":"active"},
      {"id":28097,"created_at":"$policy_created","enforcement":"active"}
    ]}' ;;
  repos/kubestellar/homebrew-tap/actions/policies/28097|repos/kubestellar/homebrew-tap/actions/policies/28098)
    id="\${url##*/}"
    created_at="$policy_created"
    if [ "\$id" = "28098" ]; then
      created_at="2026-12-09T15:40:00Z"
    fi
    printf -v payload '{"id":%s,"created_at":"%s","enforcement":"active","rules":[{"type":"restrict_action_events","parameters":{"allowed_events":["issues","$allow_event","workflow_dispatch"]}}]}' \
      "\$id" "\$created_at" ;;
  *"actions/runs"*)
    printf '%s' "$runs_tsv"
    exit 0 ;;
  *)
    echo "unexpected gh invocation for URL: \$url" >&2
    exit 99 ;;
esac
if [ -n "\$projection" ]; then
  jq -r "\$projection" <<< "\$payload" || exit 98
else
  printf '%s' "\$payload"
fi
STUB
  chmod +x "$dir/gh"
}

stub_cutoff="$work_dir/stub_cutoff"
make_policy_stub_gh "$stub_cutoff" \
"# window_total 2
# page_runs 2
111	PR Verifier	2026-12-09T15:01:24Z	br-old
222	Greetings	2026-12-09T15:20:00Z	br-new
" "2026-12-09T15:15:00Z" "pull_request_target"
output=$(GH="$stub_cutoff/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs cutoff exit" 0 "$code"
assert_not_contains "list-runs cutoff drops pre-policy run" "$output" \
  $'111\tPR Verifier\t2026-12-09T15:01:24Z\tbr-old'
assert_contains "list-runs cutoff keeps runs between policy and default" "$output" \
  $'222\tGreetings\t2026-12-09T15:20:00Z\tbr-new'
assert_not_contains "list-runs cutoff uses the policy without falling back" "$output" \
  "no active policy allows pull_request_target"

# --- list-runs: a window holding ONLY pre-policy runs reads as ---
# --- clean (the re-filing bug's exact live shape: the 2026-12-10 ---
# --- patrol filed #945 over 22 pre-policy runs whose 26-hour    ---
# --- lookback still reached the 14:54:44Z Dec-9 tail against a  ---
# --- policy created ~15:38 UTC).                               ---
stub_allpre="$work_dir/stub_allpre"
make_policy_stub_gh "$stub_allpre" \
"# window_total 2
# page_runs 2
111	PR Verifier	2026-12-09T15:01:24Z	ops/dec9
112	PR Verifier	2026-12-09T15:14:28Z	scanner/fix
" "2026-12-09T15:27:20Z" "pull_request_target"
output=$(GH="$stub_allpre/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs all-pre-policy exit" 0 "$code"
assert_not_contains "list-runs all-pre-policy window reads clean" "$output" \
  $'111\t'
assert_not_contains "list-runs all-pre-policy no second run either" "$output" \
  $'112\t'

# --- list-runs: a DISALLOWING policy sets no cutoff from the API ---
# --- (the event must be in the policy's allowed_events allow-list; ---
# --- a policy without it contributes nothing and the fallbacks    ---
# --- carry the window).                                          ---
stub_disallow="$work_dir/stub_disallow"
make_policy_stub_gh "$stub_disallow" \
"# window_total 1
# page_runs 1
111	PR Verifier	2026-12-09T15:01:24Z	br-old
" "2026-12-09T15:27:20Z" "issues"
output=$(GH="$stub_disallow/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 POLICY_CUTOFF=2026-12-09T15:27:20Z "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs disallowing-policy exit" 0 "$code"
assert_not_contains "list-runs disallowing policy falls back to POLICY_CUTOFF" "$output" \
  $'111\tPR Verifier'
assert_contains "list-runs disallowing policy fallback is loud" "$output" \
  "no active policy allows pull_request_target"

# --- list-runs: an unreadable policies endpoint (the 403 shape the ---
# --- repository token gets live) falls back to POLICY_CUTOFF       ---
# --- loudly, and the default cutoff drops settled history with no  ---
# --- env set.                                                     ---
stub_403="$work_dir/stub_403"
make_stub_gh "$stub_403" \
"# window_total 1
# page_runs 1
111	PR Verifier	2026-12-09T15:01:24Z	br-old
" 0
output=$(GH="$stub_403/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 POLICY_CUTOFF=2026-12-09T15:27:20Z "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs 403-fallback exit" 0 "$code"
assert_not_contains "list-runs 403 fallback still drops settled history" "$output" \
  $'111\tPR Verifier'
assert_contains "list-runs 403 fallback is loud" "$output" \
  "policy lookup failed"
output=$(GH="$stub_403/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs default-cutoff exit" 0 "$code"
assert_not_contains "list-runs default cutoff drops settled history" "$output" \
  $'111\tPR Verifier'
assert_contains "list-runs default cutoff names the recorded instant" "$output" \
  "using the recorded activation instant 2026-12-09T15:27:20Z"

# --- list-runs: a malformed POLICY_CUTOFF exits 1 instead of ---
# --- widening the window (the same refusal contract a malformed ---
# --- LOOKBACK_HOURS would break).                              ---
output=$(GH="$stub_403/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-09 16:00 UTC" LOOKBACK_HOURS=20000 POLICY_CUTOFF="not-a-date" "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs malformed-cutoff exit" 1 "$code"
assert_contains "list-runs malformed-cutoff diagnostic" "$output" \
  "invalid POLICY_CUTOFF 'not-a-date'"

# --- list-runs: clean window is exit 0 with empty stdout ---
stub_empty="$work_dir/stub_empty"
make_stub_gh "$stub_empty" "" 0
output=$(GH="$stub_empty/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs clean-window exit" 0 "$code"
assert_not_contains "list-runs clean-window empty stdout" "$output" $'\t'

# --- list-runs: malformed created_at line is skipped, not fatal ---
stub_bad_date="$work_dir/stub_bad_date"
make_stub_gh "$stub_bad_date" "111	PR Verifier	not-a-date	branch-a
222	Greetings	2026-12-05T02:01:11Z	branch-b
" 0
output=$(GH="$stub_bad_date/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=1970-01-01T00:00:00Z \
    "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs bad-date exit" 0 "$code"
assert_not_contains "list-runs bad-date skipped" "$output" "not-a-date"
assert_contains "list-runs bad-date keeps parseable" "$output" \
  $'222\tGreetings\t2026-12-05T02:01:11Z\tbranch-b'

# --- list-runs: failed query is exit 1, never a false all-clear ---
stub_fail="$work_dir/stub_fail"
make_stub_gh "$stub_fail" "" 1
output=$(GH="$stub_fail/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs failed-query exit" 1 "$code"
assert_contains "list-runs failed-query diagnostic" "$output" \
  "gh api failed for repo=kubestellar/homebrew-tap"

# --- list-runs: missing REPOSITORY ---
output=$("$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs missing env exit" 1 "$code"
assert_contains "list-runs missing env message" "$output" \
  'missing required env var REPOSITORY'

finish "list-runs"
