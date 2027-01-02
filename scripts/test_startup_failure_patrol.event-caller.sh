#!/usr/bin/env bash
# test_startup_failure_patrol.event-caller.sh - the event-caller family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The event-caller-failure-count mode (the reusable-caller watch table), e1-e11 plus the e10a warn-arm case.
#
# Usage: scripts/test_startup_failure_patrol.event-caller.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- event-caller-failure-count: the event-triggered reusable-caller
# class (the tap port of console-kb#4311 / console#26039; the seven
# watch-table workflows after the #1132 widening added the two
# dual-trigger callers) ---
#

# --- e1: the query shape: repository-wide runs endpoint,
# status=startup_failure, BOTH window bounds server-side,
# per_page=100, the watch-table name filter riding the --jq
# projection, and the raw-count marker for pagination ---
ec_dir="$work_dir/ec_detected"
mkdir -p "$ec_dir"
printf '# page_runs 100\n' > "$ec_dir/p0"
for i in $(seq 1 66); do printf '%s\n' "$(( 27312737000 + i ))" >> "$ec_dir/p0"; done
printf '# page_runs 30\n27312738000\n27312738001\n' > "$ec_dir/p1"
make_event_caller_stub_gh "$ec_dir" "$ec_dir/p0" "$ec_dir/p1"
output=$(GH="$ec_dir/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller detected-window exit" 0 "$code"
assert_contains "event-caller detected count line" "$output" "run_count=68"
ec_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$ec_line_count" -ne 1 ]; then
  fail "event-caller single-line contract" "expected exactly one output line, got $ec_line_count"
fi
ec_argv="$(cat "$ec_dir/gh.argv")"
assert_contains "event-caller argv repository-wide runs endpoint" "$ec_argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?status=startup_failure"
assert_contains "event-caller argv both window bounds server-side" "$ec_argv" \
  "created=2026-12-07T10:00:00Z..2026-12-08T12:00:00Z"
assert_contains "event-caller argv page size" "$ec_argv" "per_page=100"
assert_contains "event-caller argv watch-table name filter rides the projection" "$ec_argv" \
  '.name == "Label Helper"'
# The #1132 widening's projection pin: a dual-trigger member's name
# rides the same membership set (the table is derived, so this trips
# if the widening is reverted while the table keeps its rows).
assert_contains "event-caller argv carries the dual-trigger members' names" "$ec_argv" \
  '.name == "Greetings"'
assert_contains "event-caller argv carries ai-fix's name" "$ec_argv" \
  '.name == "AI Fix with Copilot"'
assert_contains "event-caller argv raw-count marker" "$ec_argv" '# page_runs'
assert_contains "event-caller argv id projection" "$ec_argv" '(.id | tostring)'
ec_calls="$(cat "$ec_dir/gh.calls")"
if [ "$ec_calls" -lt 2 ]; then
  fail "event-caller pages on a full mixed page" \
    "the walk must page past a full raw page (100 raw runs, 66 watched); made $ec_calls call(s)"
fi

# --- e2: a full mixed page pages on its RAW count even when the
# watched subset is small (the pagination trap the marker exists
# for): page 1 holds 100 raw runs of which ONE is watched; keying
# pagination on the watched count would read the full page as
# partial and silently drop page 2's 40 watched runs ---
ec_dir2="$work_dir/ec_mixed"
mkdir -p "$ec_dir2"
{ printf '# page_runs 100\n27312737509\n'; } > "$ec_dir2/p0"
{ printf '# page_runs 100\n'; for i in $(seq 1 40); do printf '%s\n' "$(( 27312739000 + i ))"; done; } > "$ec_dir2/p1"
printf '# page_runs 5\n' > "$ec_dir2/p2"
make_event_caller_stub_gh "$ec_dir2" "$ec_dir2/p0" "$ec_dir2/p1" "$ec_dir2/p2"
output=$(GH="$ec_dir2/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller mixed-page exit" 0 "$code"
assert_contains "event-caller mixed-page count line" "$output" "run_count=41"
ec_calls2="$(cat "$ec_dir2/gh.calls")"
if [ "$ec_calls2" -lt 3 ]; then
  fail "event-caller pages past full mixed pages" \
    "the walk must page past full mixed pages to the partial one; made $ec_calls2 call(s)"
fi

# --- e3: a clean window (zero watched runs) prints run_count=0 and
# exits 0 (a non-zero count is the detected state, not a failure) ---
ec_dir3="$work_dir/ec_clean"
mkdir -p "$ec_dir3"
printf '# page_runs 0\n' > "$ec_dir3/p0"
make_event_caller_stub_gh "$ec_dir3" "$ec_dir3/p0"
output=$(GH="$ec_dir3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller clean-window exit" 0 "$code"
assert_contains "event-caller clean-window count line" "$output" "run_count=0"
assert_exit_code "event-caller non-zero count is not a failure" 0 "$code"

# --- e4: a failed query is fatal, prints NO count line, and the
# diagnostic names the repo, the page and the window ---
ec_dir4="$work_dir/ec_dead"
mkdir -p "$ec_dir4"
cat > "$ec_dir4/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$PWD/ec_dead.argv"
echo "gh: authentication failed" >&2
exit 1
STUB
chmod +x "$ec_dir4/gh"
# The stub writes its argv beside itself, not into its own dir (PWD is
# the caller's); use a wrapper that cds first.
cat > "$ec_dir4/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
echo "gh: authentication failed" >&2
exit 1
STUB
chmod +x "$ec_dir4/gh"
output=$(GH="$ec_dir4/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller failed-query exit" 1 "$code"
assert_contains "event-caller failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "event-caller failed-query diagnostic names the page" "$output" "page=1"
assert_contains "event-caller failed-query diagnostic names the window" "$output" \
  "window=2026-12-07T10:00:00Z..2026-12-08T12:00:00Z"
assert_not_contains "event-caller failed-query prints no count line" "$output" "run_count="

# --- e5: an unparsable run id is fatal rather than an undercount ---
ec_dir5="$work_dir/ec_badid"
mkdir -p "$ec_dir5"
printf '# page_runs 2\nnot-an-id\n' > "$ec_dir5/p0"
make_event_caller_stub_gh "$ec_dir5" "$ec_dir5/p0"
output=$(GH="$ec_dir5/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller unparsable-id exit" 1 "$code"
assert_contains "event-caller unparsable-id diagnostic" "$output" "unparsable run id 'not-an-id'"
assert_contains "event-caller unparsable-id diagnostic names the page" "$output" "page=1"
assert_not_contains "event-caller unparsable-id prints no count line" "$output" "run_count="

# --- e6: an unparsable page_runs marker is fatal (a corrupt or
# stub-drifted response must not read as a partial page of zero) ---
ec_dir6="$work_dir/ec_badmarker"
mkdir -p "$ec_dir6"
printf 'no marker at all\n' > "$ec_dir6/p0"
make_event_caller_stub_gh "$ec_dir6" "$ec_dir6/p0"
output=$(GH="$ec_dir6/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller unparsable-marker exit" 1 "$code"
assert_contains "event-caller unparsable-marker diagnostic" "$output" "unparsable page_runs"
assert_not_contains "event-caller unparsable-marker prints no count line" "$output" "run_count="

# --- e7: a non-numeric EVENT_CALLER_WINDOW_HOURS fails loudly (the
# LOOKBACK_HOURS / STUCK_THRESHOLD_HOURS refusal shape) ---
output=$(GH="$ec_dir3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  EVENT_CALLER_WINDOW_HOURS="twenty-six" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller non-numeric-window exit" 1 "$code"
assert_contains "event-caller non-numeric-window message" "$output" \
  "EVENT_CALLER_WINDOW_HOURS must be a positive integer"
assert_not_contains "event-caller non-numeric-window prints no count line" "$output" "run_count="

# --- e7b: an octal-SHAPED EVENT_CALLER_WINDOW_HOURS (digit-only,
# leading zero) and a zero window are refused the same way (the
# stranded mode's sc18 contract, ported): bash's arithmetic reads
# '08' as an octal literal and fails, leaving since_epoch unset and
# the query going out with no lower bound; '0' is a zero-width
# window that measures nothing - both are false all-clears ---
ec_dir3b="$work_dir/ec_octal"
mkdir -p "$ec_dir3b"
printf '# page_runs 0\n' > "$ec_dir3b/p0"
make_event_caller_stub_gh "$ec_dir3b" "$ec_dir3b/p0"
for ec_octal_value in 08 09 010 0; do
  output=$(GH="$ec_dir3b/gh" REPOSITORY="kubestellar/homebrew-tap" \
    EVENT_CALLER_WINDOW_HOURS="$ec_octal_value" \
    "$SCRIPT" event-caller-failure-count 2>&1)
  code=$?
  assert_exit_code "event-caller octal-window exit ($ec_octal_value)" 1 "$code"
  assert_contains "event-caller octal-window message ($ec_octal_value)" "$output" \
    "EVENT_CALLER_WINDOW_HOURS must be a positive integer"
  assert_not_contains "event-caller octal-window prints no count line ($ec_octal_value)" \
    "$output" "run_count="
done

# --- e7c: a value that reaches the arithmetic still parses base 10
# (the 10# belt under the guard's braces, the stranded mode's sc19
# shape): a plain two-digit window moves the created= bound by
# exactly that many hours ---
ec_dir3c="$work_dir/ec_base10"
mkdir -p "$ec_dir3c"
printf '# page_runs 0\n' > "$ec_dir3c/p0"
make_event_caller_stub_gh "$ec_dir3c" "$ec_dir3c/p0"
output=$(GH="$ec_dir3c/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" EVENT_CALLER_WINDOW_HOURS=13 \
  "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller base-10 window exit" 0 "$code"
assert_contains "event-caller base-10 window bound reaches the query" \
  "$(cat "$ec_dir3c/gh.argv")" \
  "created=2026-12-07T23:00:00Z..2026-12-08T12:00:00Z"

# --- e8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$ec_dir3/gh" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller missing-env exit" 1 "$code"
assert_contains "event-caller missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- e9: the window override reaches the query (the default is 26h);
# a window of 48h must move the created= bound earlier, and NOW
# overrides the walk's own clock so both bounds are testable ---
ec_dir7="$work_dir/ec_window"
mkdir -p "$ec_dir7"
printf '# page_runs 0\n' > "$ec_dir7/p0"
make_event_caller_stub_gh "$ec_dir7" "$ec_dir7/p0"
output=$(GH="$ec_dir7/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" EVENT_CALLER_WINDOW_HOURS=48 \
  "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller window-override exit" 0 "$code"
assert_contains "event-caller window override reaches the query" \
  "$(cat "$ec_dir7/gh.argv")" \
  "created=2026-12-06T12:00:00Z..2026-12-08T12:00:00Z"
ec_win_default="$(sed -n 's/.*created=\([^ ]*\)\.\.\([^ &]*\).*/\1..\2/p' "$ec_dir/gh.argv")"
ec_win_overridden="$(sed -n 's/.*created=\([^ ]*\)\.\.\([^ &]*\).*/\1..\2/p' "$ec_dir7/gh.argv")"
if [ "$ec_win_default" = "$ec_win_overridden" ]; then
  fail "event-caller window override changes the window" \
    "EVENT_CALLER_WINDOW_HOURS=48 must move the created=.. window (default 26h); read default=$ec_win_default overridden=$ec_win_overridden"
fi

# --- e10: a page-cap-exhausted walk is FATAL, naming the cap and the
# fetched total, never printing the walked-so-far count (a truncated
# window must never read as a clean one - the #846 class's contract;
# a small watched subset on those pages would read as CLEAN) ---
ec_dir8="$work_dir/ec_cap"
mkdir -p "$ec_dir8"
printf '# page_runs 100\n27312737000\n' > "$ec_dir8/full"
ec_pages=()
for _ in $(seq 1 10); do ec_pages+=("$ec_dir8/full"); done
make_event_caller_stub_gh "$ec_dir8" "${ec_pages[@]}"
output=$(GH="$ec_dir8/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller page-cap exit" 1 "$code"
assert_contains "event-caller page-cap diagnostic" "$output" "page cap exhausted"
assert_contains "event-caller page-cap diagnostic names the cap" "$output" \
  "raise EVENT_CALLER_MAX_PAGES (currently 10 pages x 100 runs)"
assert_not_contains "event-caller page-cap prints no count line" "$output" "run_count="

# --- e10a: a gh that succeeds while warning on stderr keeps the
# single-line stdout contract for the walk (the #1538 shape, the
# stuck mode's s10 twin for this arm - #1162 measured this arm
# unexecuted at event-caller-failure-count.sh's stderr-passthrough
# on main b1408ea, and the newest merged kcov report on main
# e016b0c still records it lineNoCov hits 0 while every sibling
# fatal arm carries its case): the warning passes through to stderr
# while the page still parses, so a rate-limit notice cannot read
# as an unparsable page and red a healthy window ---
ec_dir10a="$work_dir/ec_warn"
mkdir -p "$ec_dir10a"
cat > "$ec_dir10a/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
if [ "$1" != "api" ]; then
  echo "unexpected gh invocation: $*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
printf '# page_runs 1\n27312737000\n'
exit 0
STUB
chmod +x "$ec_dir10a/gh"
output=$(GH="$ec_dir10a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>&1)
code=$?
assert_exit_code "event-caller warn-on-stderr exit" 0 "$code"
assert_contains "event-caller warn-on-stderr count line" "$output" "run_count=1"
assert_contains "event-caller warn-on-stderr warning passes through" "$output" \
  "gh: warning: rate limit approaching"
assert_not_contains "event-caller warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable page_runs"
ec_warn_stdout_only=$(GH="$ec_dir10a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-08 12:00 UTC" "$SCRIPT" event-caller-failure-count 2>/dev/null)
code=$?
assert_exit_code "event-caller warn-on-stderr stdout-only exit" 0 "$code"
if [ "$ec_warn_stdout_only" != "run_count=1" ]; then
  fail "event-caller warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=1' on stdout alone, got '$ec_warn_stdout_only'"
fi

# --- e11: the watch table carries exactly the eight event-triggered
# infra callers (five pure event callers, the two dual-trigger
# callers the #1132 widening added, and the prt-plus-dispatch caller
# the #1294 widening added), file and name both (the projection keys
# on names, the drift suite keys on files; both must stay present
# per entry) ---
# The per-mode split moved the watch table into
# scripts/patrol-modes/patrol_lib.sh; the pin follows the table.
ec_table="$(grep '^EVENT_CALLER_WATCH_TABLE=' -A 20 "$REPO_ROOT/scripts/patrol-modes/patrol_lib.sh" | sed -n "/^EVENT_CALLER_WATCH_TABLE='/,/'$/p" | sed "1s/^EVENT_CALLER_WATCH_TABLE='//; \$s/'$//")"
if [ "$(printf '%s\n' "$ec_table" | grep -c .)" -ne 8 ]; then
  fail "event-caller watch table carries eight entries" \
    "the class is the eight event-triggered reusable callers (five pure event callers, greetings and ai-fix, and copilot-automation); found $(printf '%s\n' "$ec_table" | grep -c .)"
fi
while IFS='|' read -r ec_file ec_name; do
  [ -n "$ec_file" ] || continue
  if [ -z "$ec_name" ]; then
    fail "event-caller watch entry $ec_file carries a name" \
      "the --jq projection counts API names; an entry without one cannot count"
  fi
  if [ ! -f "$REPO_ROOT/.github/workflows/$ec_file" ]; then
    fail "event-caller watch entry $ec_file names a workflow file that no longer exists" \
      "a deleted workflow file leaves a stale entry: the projection counts a name nothing in this repository can produce"
  fi
done <<EOFEC2
$ec_table
EOFEC2

finish "event-caller"
