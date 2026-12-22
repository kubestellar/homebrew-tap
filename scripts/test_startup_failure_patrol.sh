#!/usr/bin/env bash
# test_startup_failure_patrol.sh - regression tests for
# scripts/startup_failure_patrol.sh, the tested half of
# .github/workflows/startup-failure-patrol.yml.
#
# The patrol is the detector the Scheduled Workflow Failure Runbook's
# response step 4 proposes for the correlated `pull_request_target`
# `startup_failure` burst class (a `workflow_run` arm can never observe a
# `startup_failure` source run - kubestellar/console-kb#3980 - so the
# scheduled Actions-API patrol is the only viable detector). The query,
# the lookback filter and the issue/comment body rendering must not
# regress silently, because the patrol is the only alerting layer for
# that class: a silent formatting or filtering regression would file a
# wrong or empty burst report with nothing else to catch it.
#
# Guards:
#   list-runs:
#     1. calls `gh api repos/<REPOSITORY>/actions/runs?status=startup_failure&created=<since>..*`
#        with a jq filter that selects `.event == "pull_request_target"`
#        - dropping either the status filter or the event filter would
#        widen or narrow the burst class the patrol reports;
#     2. filters results to the LOOKBACK_HOURS window (old runs are
#        dropped, fresh runs are kept) both server-side (created=..*) and
#        in the second-pass loop;
#     2c. (the #25668 port) the burst cutoff drops runs created before
#         the repository Actions policy allowing pull_request_target
#         existed (earliest active enabling created_at from the
#         policies API), keeping post-policy runs - the 2026-12-10
#         re-filing of #945 was pre-policy history counted as current
#         failure;
#     2d. (the #25668 port) a window holding ONLY pre-policy runs
#         reads as a clean window (empty stdout, exit 0) - the exact
#         live shape of the five-repo re-filing;
#     2e. (the #25668 port) a policy that does not allow the event
#         sets no cutoff from the API and the fallback is loud;
#     2f. (the #25668 port) an unreadable policies endpoint (the 403
#         shape the repository token gets live) falls back loudly to
#         POLICY_CUTOFF, and the recorded default cutoff drops settled
#         history with no env set;
#     2g. (the #25668 port) a malformed POLICY_CUTOFF exits 1 instead
#         of widening the window (the LOOKBACK_HOURS refusal contract);
#     2b. paginates past the 100-run page cap (#846): a burst larger
#        than one page must be reported in full (the 2026-12-04/05 burst
#        put 107 in-window runs in this repository), and a short page
#        stops pagination. The stop condition must compare the page's
#        RAW run count (emitted as a leading `# page_runs <n>` line by
#        the jq projection, then stripped from stdout) against per_page,
#        not the event-filtered line count: a full page mixing
#        non-pull_request_target startup_failure runs in must still
#        page on, and the marker line must never reach the workflow's
#        run_count grep;
#     3. prints one TSV line per run: id, workflow name, created_at,
#        head_branch;
#     4. an empty window prints nothing and exits 0 (a clean window is
#        not a failure);
#     5. a failed `gh` query exits 1 with a diagnostic on stderr, so a
#        dead patrol fails the job instead of reporting a false
#        all-clear;
#     6. missing REPOSITORY exits 1 with the required-env-var message.
#   patrol-body:
#     7. renders the detail table with the repository and the detected
#        timestamp, the optional patrol-run URL, one row per input TSV
#        line with a link to the run, the run/branch counts, and the
#        runbook incident-class link - the context an on-call reader
#        needs;
#     8. empty input renders the counts as zero rather than a broken
#        table;
#     9. missing REPOSITORY exits 1 with the required-env-var message;
#    10. workflow-name and branch cells are escaped for markdown
#        (#836): a branch name carrying backtick, pipe, brackets, & or
#        angle brackets renders as literal characters (entities / \|)
#        and cannot break out of the inline-code span, split the table
#        row, or plant live link syntax in the auto-filed issue; a
#        benign branch name renders unchanged.
#   clean-window-body:
#    10a. renders the resolution body: the clean-window heading, the
#        repository and clean-window-reported rows, the optional
#        patrol-run URL row, the close-condition sentence naming the
#        runbook's Closing the Loop section, the human-closes wording
#        (the patrol must not close the issue itself), and the footer;
#    10b. the lookback hours line carries the window (26 default,
#        LOOKBACK_HOURS override) so the all-clear is scoped to a
#        measured window, not an unqualified "burst over";
#    10c. missing REPOSITORY exits 1 with the required-env-var
#        message;
#    10d. the mode stays stdout-only (no PATROL_SUMMARY leak - the
#        workflow captures this mode's stdout into the comment body).
#   patrol-summary:
#    11. a clean window emits exactly one
#        PATROL_SUMMARY: {status,run_count,lookback_hours,action} line
#        and exits 0 - the patrol's own outcome record, without which a
#        green patrol run leaves nothing grep-able behind;
#    12. a burst keeps the detected run count and the workflow's
#        action (issue/comment) in the record;
#    13. a failed query emits run_count "unknown" (never a clean
#        zero) and exits 1, so a dead query cannot read as a clean
#        window;
#    14. an unexpected status value exits 1 after still emitting the
#        record;
#   18a. (issue #1031) an out-of-vocabulary PATROL_ACTION exits 1
#        with the vocabulary diagnostic and NO record emitted;
#   18b. status/action coherence (the broken-hand-off class): pass
#        pairs none/clean_window/unknown, burst pairs
#        issue/comment/unknown (never none), query_error pairs
#        unknown/skipped - a crossed pair exits 1 before the record;
#   18c. every pair the workflow's expression can produce still
#        emits, and the absent-binding unknown keeps every status
#        (the one-sided rule, so by-hand runs are never refused);
#    15. missing PATROL_STATUS / RUN_COUNT exits 1 with the
#        required-env-var message;
#    16. the $GITHUB_STEP_SUMMARY table is appended when that variable
#        is set (✅ pass icon on the status cell, per
#        lib_emit_summary.sh's shared icon convention);
#    17. the other two modes stay stdout-only unchanged - the summary
#        line must never leak into list-runs (whose output the workflow
#        captures in a command substitution and greps for the run
#        count) or patrol-body (whose stdout becomes the issue body).
#   stuck-queued-count (the run-that-never-starts class, the port of
#     kubestellar-mcp #1552 / docs #7905):
#    s1. calls `gh api repos/<REPOSITORY>/actions/runs?status=queued`
#        with a server-side closed `created=*..<before>` window (the
#        STUCK_THRESHOLD_HOURS threshold, default 6h) and `per_page=1`
#        reading the API's server-computed total_count - dropping the
#        status filter would count every old completed run, and a
#        client-side age filter could drift from the query;
#    s2. prints exactly one `run_count=<N>` line on stdout (gh stderr
#        stays out of the count: a gh that succeeds while warning must
#        not read as an unparsable multi-line total - the #1538
#        review shape fixed in the mcp sibling's landed copy);
#    s3. a non-zero count (the live instance's shape) is the detected
#        state, not a failure: exit 0, the alarm branch belongs to the
#        caller;
#    s4. a zero count is a clean queue: exit 0;
#    s5. a failed query is fatal (exit 1), prints NO count line, and
#        the diagnostic names the repo and the window;
#    s6. an unparsable total_count (null, non-numeric) is fatal, never
#        a count;
#    s7. a non-numeric STUCK_THRESHOLD_HOURS fails loudly (the
#        LOOKBACK_HOURS refusal shape): a broken window computation
#        must not read as a clean queue;
#    s8. missing REPOSITORY is the required-env-var refusal;
#    s9. the threshold override reaches the query: STUCK_THRESHOLD_HOURS=48
#        moves the created= window earlier than the 6h default;
#   s10. a gh that succeeds while warning on stderr keeps the
#        single-line stdout contract (stdout alone is exactly the
#        count line) and the warning passes through to stderr.
#   error contract:
#    18. an unknown or missing mode exits 1 with the expected message.
#
# Usage: scripts/test_startup_failure_patrol.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/startup_failure_patrol.sh"

make_work_dir

# make_stub_gh <dir> <tsv_or_empty> <exit_code>
# Writes a fake `gh` on PATH that records its argv to $dir/gh.argv,
# prints <tsv_or_empty> on stdout and exits <exit_code>. Only a `gh api`
# invocation is expected; anything else is an error so a regression that
# starts calling `gh` from an unexpected code path is caught here.
# emit_policies_403_arm - prints the stub-script lines every stub gh
# generator needs so the policies endpoint answers the 403 shape the
# repository token gets live (list-runs resolves its burst cutoff
# there first and falls back loudly); the arm exits BEFORE the
# numbered-page bookkeeping so the walk's page numbering stays keyed
# on run-page requests only. Shared by make_stub_gh,
# make_page_stub_gh and make_capped_stub_gh so the three generated
# stubs cannot drift apart (the jscpd ratchet would otherwise count
# the copies as clones).
emit_policies_403_arm() {
  cat <<'ARM'
# The policies endpoint answers the 403 shape the repository token
# gets live and does NOT consume a numbered page slot (list-runs
# resolves its burst cutoff there first; the walk's page numbering
# must stay keyed on run-page requests only).
for arg in "$@"; do
  case "$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
ARM
}

make_stub_gh() {
  local dir="$1" tsv="$2" exit_code="$3"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
# The policies endpoint answers the 403 shape the repository token
# gets live (list-runs resolves its burst cutoff there first and falls
# back loudly); serving the run TSV for it would make the helper parse
# run rows as policies.
for arg in "\$@"; do
  case "\$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
printf '%s' "$tsv"
exit $exit_code
STUB
  chmod +x "$dir/gh"
}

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
# the fresh ones: at any wall-clock the suite can run at after the
# fixtures were written, the 2026-10-01 timestamp is 1974h old (far
# outside 500h) while the 2026-12-05 fixtures sit within 500h for
# runs up to 2026-12-26 - and the suite's own clock cannot drift
# that far without the fixture files being rewritten. POLICY_CUTOFF
# at epoch 0 keeps the cutoff from masking the filter's own drop.
# (The pre-#1164 fixture used LOOKBACK_HOURS=0; the zero window now
# refuses by contract, so a positive window with hours-apart fixture
# timestamps replaces it.)
output=$(GH="$stub_query/gh" REPOSITORY="kubestellar/homebrew-tap" \
  LOOKBACK_HOURS=500 POLICY_CUTOFF=1970-01-01T00:00:00Z \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs lookback-drop exit" 0 "$code"
assert_not_contains "list-runs lookback-drop drops old" "$output" "branch-old"
assert_contains "list-runs lookback-drop keeps fresh" "$output" \
  $'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a'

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
  LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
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
  LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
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
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=2026-12-09T15:27:20Z "$SCRIPT" list-runs 2>&1)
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
  LOOKBACK_HOURS=20000 POLICY_CUTOFF=2026-12-09T15:27:20Z "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs 403-fallback exit" 0 "$code"
assert_not_contains "list-runs 403 fallback still drops settled history" "$output" \
  $'111\tPR Verifier'
assert_contains "list-runs 403 fallback is loud" "$output" \
  "policy lookup failed"
output=$(GH="$stub_403/gh" REPOSITORY="kubestellar/homebrew-tap" \
  LOOKBACK_HOURS=20000 "$SCRIPT" list-runs 2>&1)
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
  LOOKBACK_HOURS=20000 POLICY_CUTOFF="not-a-date" "$SCRIPT" list-runs 2>&1)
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

# --- patrol-body: base case with runs and a patrol URL ---
input=$'111\tPR Verifier\t2026-12-05T02:01:12Z\tbranch-a\n112\tGreetings\t2026-12-05T02:01:11Z\tbranch-a\n113\tAI Fix with Copilot\t2026-12-05T01:30:58Z\tbranch-b\n'
output=$(printf '%s\n' "$input" | NOW="2026-12-05 04:00 UTC" \
  LOOKBACK_HOURS=26 REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_RUN_URL="https://github.com/kubestellar/homebrew-tap/actions/runs/999" \
  "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body base exit" 0 "$code"
assert_contains "patrol-body heading" "$output" \
  '## pull_request_target startup_failure burst'
assert_contains "patrol-body lookback line" "$output" 'in the last 26 hours'
assert_contains "patrol-body repository row" "$output" \
  '| **Repository** | `kubestellar/homebrew-tap` |'
assert_contains "patrol-body detected row" "$output" '| **Detected** | 2026-12-05 04:00 UTC |'
assert_contains "patrol-body patrol-run row" "$output" \
  '| **Patrol run** | https://github.com/kubestellar/homebrew-tap/actions/runs/999 |'
assert_contains "patrol-body run link" "$output" \
  '[111](https://github.com/kubestellar/homebrew-tap/actions/runs/111)'
assert_contains "patrol-body run row branch" "$output" '`branch-a`'
assert_contains "patrol-body counts" "$output" '**3 run(s) across 2 branch(es).**'
assert_contains "patrol-body runbook link" "$output" \
  'runbooks/scheduled-workflow-failure/incident_class_correlated.md'
assert_contains "patrol-body footer" "$output" \
  'automatically created by the startup-failure patrol workflow'

# --- patrol-body: empty input renders zero counts, no broken table ---
output=$(printf '' | NOW="2026-12-05 04:00 UTC" \
  REPOSITORY="kubestellar/homebrew-tap" "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body empty exit" 0 "$code"
assert_contains "patrol-body empty counts" "$output" '**0 run(s) across 0 branch(es).**'
assert_not_contains "patrol-body empty no table header" "$output" '| Run | Workflow |'

# --- patrol-body: hostile branch/workflow fields are escaped (#836) ---
# head_branch comes from a PR's source branch, chosen freely by an
# outside PR author; the workflow name is repo-maintained but
# untrusted. Unescaped, either would break the inline-code span, split
# the table row and plant live link syntax in the auto-filed issue.
hostile_input=$'111\tPR Verifier\t2026-12-05T02:01:12Z\tev`il|[b](https://evil.example/x)&<i>\n112\tGr`eetings | [x](y)\t2026-12-05T02:01:11Z\tplain-branch\n'
output=$(printf '%s' "$hostile_input" | NOW="2026-12-05 04:00 UTC" \
  REPOSITORY="kubestellar/homebrew-tap" "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body hostile exit" 0 "$code"
# the branch cell stays inside one inline-code span, one table row
assert_contains "patrol-body hostile branch escaped" "$output" \
  '`ev&#96;il\|&#91;b&#93;(https://evil.example/x)&amp;&lt;i&gt;`'
# the workflow-name cell is escaped too
assert_contains "patrol-body hostile workflow escaped" "$output" \
  '| Gr&#96;eetings \| &#91;x&#93;(y) |'
# benign branch names render byte-identically
assert_contains "patrol-body benign branch unchanged" "$output" \
  '`plain-branch`'
# no live markdown link syntax survives outside the patrol's own links:
# the escaped row must not contain an unescaped [b]( run link
assert_not_contains "patrol-body hostile no live link" "$output" '[b](https://evil.example/x)'
# the pipe in the branch name cannot split the row: the escaped form
# keeps the row's trailing backtick-delimited cell
assert_not_contains "patrol-body hostile no raw pipe in code span" "$output" '`ev`il'

# --- patrol-body: missing REPOSITORY ---
output=$(printf '' | "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body missing env exit" 1 "$code"
assert_contains "patrol-body missing env message" "$output" \
  'missing required env var REPOSITORY'

# --- clean-window-body: base case with a patrol URL ---
# The resolution half of the burst-tracking issue's close condition
# (#867): "closes when the burst clears and a patrol window reports a
# clean pass" had no detector - every patrol step used to be skipped on
# a clean window, so the issue waited forever for an all-clear the
# patrol never delivered. The body must name the clean window, the
# close condition, and leave closing to a human.
output=$(NOW="2026-12-07 04:00 UTC" \
  LOOKBACK_HOURS=26 REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_RUN_URL="https://github.com/kubestellar/homebrew-tap/actions/runs/999" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body base exit" 0 "$code"
assert_contains "clean-window-body heading" "$output" \
  '## Clean window: pull_request_target startup_failure burst'
assert_contains "clean-window-body zero line" "$output" \
  'found **zero** `pull_request_target` workflow runs that concluded `startup_failure` in the last 26 hours'
assert_contains "clean-window-body repository row" "$output" \
  '| **Repository** | `kubestellar/homebrew-tap` |'
assert_contains "clean-window-body reported row" "$output" \
  '| **Clean window reported** | 2026-12-07 04:00 UTC |'
assert_contains "clean-window-body patrol-run row" "$output" \
  '| **Patrol run** | https://github.com/kubestellar/homebrew-tap/actions/runs/999 |'
assert_contains "clean-window-body close-condition sentence" "$output" \
  "the runbook's Closing the Loop section keeps the auto-filed burst issue open until the burst clears **and** a patrol window reports a clean pass"
assert_contains "clean-window-body human-closes wording" "$output" \
  'A maintainer can close this issue with this comment as the evidence'
assert_contains "clean-window-body does not self-close" "$output" \
  'the patrol deliberately does not close it itself'
assert_contains "clean-window-body footer" "$output" \
  'automatically created by the startup-failure patrol workflow'

# --- clean-window-body: lookback override carries through ---
output=$(NOW="2026-12-07 04:00 UTC" \
  LOOKBACK_HOURS=52 REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body lookback exit" 0 "$code"
assert_contains "clean-window-body lookback line" "$output" \
  'in the last 52 hours'

# --- clean-window-body: missing REPOSITORY ---
output=$("$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body missing env exit" 1 "$code"
assert_contains "clean-window-body missing env message" "$output" \
  'missing required env var REPOSITORY'

# --- clean-window-body: stays stdout-only (no summary leak) ---
# The workflow captures this mode's stdout into the comment body file,
# so a stray PATROL_SUMMARY line would land in the issue comment.
output=$(NOW="2026-12-07 04:00 UTC" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body no-summary-leak exit" 0 "$code"
assert_not_contains "clean-window-body no-summary-leak" "$output" "PATROL_SUMMARY"

# --- patrol-summary: clean window record ---
# The patrol's own outcome record (the every-sibling-emits-one
# convention of fuzz_summary.sh / brew_ci_summary.sh /
# unittest_summary.sh / jscpd-ratchet.mjs). A green patrol run with no
# record is the exact blind spot this mode closes: nothing else in the
# job log states the window was queried and found clean.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="none" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary clean exit" 0 "$code"
assert_contains "patrol-summary clean line" "$output" \
  'PATROL_SUMMARY: {"status":"pass","run_count":"0","lookback_hours":26,"action":"none"}'
line_count=$(printf '%s\n' "$output" | grep -c .)
if [ "$line_count" != "1" ]; then
  echo "FAIL: patrol-summary clean single line (got $line_count lines)"
  fail_count=$((fail_count + 1))
fi

# --- patrol-summary: burst record keeps the detected count and action ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="comment" \
  LOOKBACK_HOURS="26" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst exit" 0 "$code"
assert_contains "patrol-summary burst line" "$output" \
  'PATROL_SUMMARY: {"status":"burst","run_count":"3","lookback_hours":26,"action":"comment"}'

# --- patrol-summary: lookback window override is carried through ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" LOOKBACK_HOURS="52" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary lookback exit" 0 "$code"
assert_contains "patrol-summary lookback carried" "$output" \
  '"lookback_hours":52'

# --- patrol-summary: query error is exit 1, run_count never a clean zero ---
# A failed Actions-API query must not read as a clean window: the
# record still appears (grep-able) but carries run_count "unknown" and
# the step exits 1 so the job conclusion surfaces the failure.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" \
  PATROL_ACTION="skipped" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error exit" 1 "$code"
assert_contains "patrol-summary query-error line" "$output" \
  'PATROL_SUMMARY: {"status":"query_error","run_count":"unknown","lookback_hours":26,"action":"skipped"}'

# --- patrol-summary: an unexpected status value is exit 1 ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="bogus" RUN_COUNT="1" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary bogus-status exit" 1 "$code"
assert_contains "patrol-summary bogus-status line" "$output" \
  'PATROL_SUMMARY: {"status":"bogus"'

# --- patrol-summary: the run-wide action leg's guards (issue #1031,
# the same caller-bug class the canary's STUCK_ACTION / CANARY_ACTION
# guards refuse; the kb sibling's #4238 vocabulary is the reference) ---
# 18a: the vocabulary refusal, no record emitted. A typo'd binding
# must fail the step instead of emitting a record that reads as a run
# that happened.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="coment" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary action-bogus exit" 1 "$code"
assert_contains "patrol-summary action-bogus message" "$output" \
  "PATROL_ACTION must be one of none|issue|comment|clean_window|skipped|unknown (got 'coment')"
assert_not_contains "patrol-summary action-bogus no record" "$output" \
  'PATROL_SUMMARY: {'

# 18b: status/action coherence, the broken-hand-off class. The burst
# steps are gated on run_count != '0' and the clean-window resolution
# step on run_count == '0', both behind the list step's success, so a
# pass window never reaches a filing arm and a burst window always
# does. A pass status with a filing action is a wiring bug.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="issue" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary pass-issue exit" 1 "$code"
assert_contains "patrol-summary pass-issue message" "$output" \
  "a pass PATROL_STATUS requires PATROL_ACTION none or clean_window (got 'issue')"
assert_not_contains "patrol-summary pass-issue no record" "$output" \
  'PATROL_SUMMARY: {'

# A burst status with a did-nothing action is the invisible-filing
# shape this leg exists to prevent: a run that opened a tracker
# reading as an idle run in the one grep-able line. Refused.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="none" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-none exit" 1 "$code"
assert_contains "patrol-summary burst-none message" "$output" \
  "a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got 'none')"
assert_not_contains "patrol-summary burst-none no record" "$output" \
  'PATROL_SUMMARY: {'

# burst/clean_window is the other crossed binding (the clean-window
# resolution step only runs on a clean window).
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="clean_window" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-clean-window exit" 1 "$code"
assert_contains "patrol-summary burst-clean-window message" "$output" \
  "a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got 'clean_window')"

# A dead query never reached a filing branch: only unknown (the
# absent binding) or skipped (the word the workflow's expression
# writes on that arm) describe it.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" PATROL_ACTION="comment" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error-comment exit" 1 "$code"
assert_contains "patrol-summary query-error-comment message" "$output" \
  "a query_error PATROL_STATUS requires PATROL_ACTION unknown or skipped (got 'comment')"

# 18c: every pair the workflow's expression can actually produce
# still emits (the guards accept the wired vocabulary exactly): none
# and clean_window on a pass, issue and comment on a burst, skipped on
# a query_error, and the absent-binding unknown on any status.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="clean_window" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary pass-clean-window exit" 0 "$code"
assert_contains "patrol-summary pass-clean-window line" "$output" \
  'PATROL_SUMMARY: {"status":"pass","run_count":"0","lookback_hours":26,"action":"clean_window"}'

# An unknown action keeps every status (the unbound-measurement case,
# the one-sided rule: a caller that binds no PATROL_ACTION is
# unmeasured, not wrong).
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-unknown exit" 0 "$code"
assert_contains "patrol-summary burst-unknown line" "$output" \
  'PATROL_SUMMARY: {"status":"burst","run_count":"3","lookback_hours":26,"action":"unknown"}'

# The query_error+skipped pair the workflow's dead-query arm writes:
# the record still emits (grep-able) and the pre-existing query_error
# exit rule - not a guard - carries the failure to the job conclusion.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" PATROL_ACTION="skipped" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error-skipped exit" 1 "$code"
assert_contains "patrol-summary query-error-skipped line" "$output" \
  'PATROL_SUMMARY: {"status":"query_error","run_count":"unknown","lookback_hours":26,"action":"skipped"}'

# --- patrol-summary: missing required env vars ---
output=$(REPOSITORY="kubestellar/homebrew-tap" RUN_COUNT="0" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary missing status exit" 1 "$code"
assert_contains "patrol-summary missing status message" "$output" \
  'missing required env var PATROL_STATUS'

output=$(REPOSITORY="kubestellar/homebrew-tap" PATROL_STATUS="pass" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary missing count exit" 1 "$code"
assert_contains "patrol-summary missing count message" "$output" \
  'missing required env var RUN_COUNT'

# --- patrol-summary: $GITHUB_STEP_SUMMARY table appended when set ---
summary_file="$work_dir/step-summary.md"
: > "$summary_file"
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="none" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary step-table exit" 0 "$code"
step_table="$(cat "$summary_file")"
assert_contains "patrol-summary step-table heading" "$step_table" \
  '### Patrol summary'
assert_contains "patrol-summary step-table status cell" "$step_table" \
  '| ✅ pass | 0 | 26 | none |'

# --- patrol-summary: list-runs/patrol-body stay stdout-only unchanged ---
# The summary mode must not leak into the other modes' stdout: the
# workflow captures list-runs output in a command substitution and
# greps it for the run count, so an extra line there would corrupt
# run_count and the TSV fed to patrol-body.
stub_clean="$work_dir/stub_clean"
make_stub_gh "$stub_clean" "" 0
output=$(GH="$stub_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs no-summary-leak exit" 0 "$code"
assert_not_contains "list-runs no-summary-leak" "$output" "PATROL_SUMMARY"

output=$(printf '' | REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body no-summary-leak exit" 0 "$code"
assert_not_contains "patrol-body no-summary-leak" "$output" "PATROL_SUMMARY"

# --- patrol-body: the branch-dedup check must not SIGPIPE the writer ---
# The dedup loop pipes printf into grep -qxF under `set -uo pipefail`
# (the library banner requires it). grep -q exits at the first match
# while printf is still writing, so once branch_summary is large the
# writer takes SIGPIPE (141), pipefail fails the pipeline with the
# needle PRESENT, and the branch is appended a second time - inflating
# the branch count the same body reports. This is the production half
# of the class #907 filed for test_lib.sh's assert helpers (fixed for
# the library by #908); this site survived that fix because its scope
# was the test library.
# The reachability shape: branch names are attacker-chosen PR source
# branches (up to ~245 bytes each) and the patrol walks up to
# MAX_PAGES*PER_PAGE=1000 in-window runs, so ~270+ distinct long branch
# names push branch_summary past the pipe buffer (~61KB on this host's
# runners), where the dedup check for an early-inserted branch races on
# every later run of it. A synthetic flood of 300 distinct 230-byte
# branches with the first branch repeated on run 301 reproduces the
# racing shape deterministically enough to fail the -q form (measured
# ~30-90% miss rate at that size) while the no-q form never misses.
sigpipe_branch="$(printf 'sigpipe-flood-a%.0s' {1..220})"
sigpipe_rows="$sigpipe_branch"$'\n'
for n in $(seq 2 300); do
  sigpipe_rows="${sigpipe_rows}$(printf 'sigpipe-flood-b%.0s' {1..218})-${n}"$'\n'
done
# run 301 repeats the FIRST branch: its line sits at the top of a
# ~70KB branch_summary, the exact early-match position grep -q exits
# at while the writer still has tens of KB buffered.
sigpipe_rows="${sigpipe_rows}${sigpipe_branch}"$'\n'
sigpipe_tsv=""
run_id=200
while IFS="$(printf '\n')" read -r row; do
  [ -n "$row" ] || continue
  run_id=$((run_id + 1))
  sigpipe_tsv="${sigpipe_tsv}${run_id}$(printf '\t')PR Verifier$(printf '\t')2026-12-05T02:00:00Z$(printf '\t')${row}"$'\n'
done <<SIGPIPE_EOF
$sigpipe_rows
SIGPIPE_EOF
output=$(printf '%s' "$sigpipe_tsv" | NOW="2026-12-05 04:00 UTC" \
  REPOSITORY="kubestellar/homebrew-tap" "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body sigpipe-flood exit" 0 "$code"
# 301 runs, 300 distinct branches: a racing dedup miss appends the
# first branch a second time and reports 301 branch(es).
assert_contains "patrol-body sigpipe-flood exact counts" "$output" \
  '**301 run(s) across 300 branch(es).**'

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

# --- event-caller-failure-count: the event-triggered reusable-caller
# class (the tap port of console-kb#4311 / console#26039; the seven
# watch-table workflows after the #1132 widening added the two
# dual-trigger callers) ---
#
# make_event_caller_stub_gh <dir> <page_files...>
# Writes a fake `gh` that records its argv to $dir/gh.argv, counts
# calls in $dir/gh.calls, and serves the numbered page files in call
# order (page 0 first). Anything but `gh api` fails the stub so a
# regression that starts calling `gh` from an unexpected code path is
# caught here. Unlike make_stub_gh this stub answers ONLY the
# event-caller invocation (the policies endpoint is never queried by
# this mode), and multi-page walks work because the ordinal persists
# across the mode's one-process-per-page calls.
make_event_caller_stub_gh() {
  local dir="$1"; shift
  mkdir -p "$dir"
  local i=0 arms="" page
  for page in "$@"; do
    cp "$page" "$dir/page-$i"
    arms="${arms}      if [ \"\$ORDINAL\" -eq ${i} ]; then cat \"${dir}/page-${i}\"; exit 0; fi
"
    i=$(( i + 1 ))
  done
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
set -u
CALLS_FILE="${dir}/gh.calls"
if [ -z "\${ORDINAL:-}" ]; then
  ORDINAL=0
  if [ -f "\$CALLS_FILE" ]; then ORDINAL="\$(cat "\$CALLS_FILE")"; fi
fi
printf '%s\n' "\$*" > "${dir}/gh.argv"
NEXT=\$((ORDINAL + 1))
printf '%s\n' "\$NEXT" > "\$CALLS_FILE"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
${arms}      echo "fake gh: unexpected call ordinal \$ORDINAL (argv: \$*)" >&2
      exit 1
STUB
  chmod +x "$dir/gh"
}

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

# --- e11: the watch table carries exactly the seven event-triggered
# infra callers (five pure event callers plus the two dual-trigger
# callers the #1132 widening added), file and name both (the
# projection keys on names, the drift suite keys on files; both must
# stay present per entry) ---
# The per-mode split moved the watch table into
# scripts/patrol-modes/patrol_lib.sh; the pin follows the table.
ec_table="$(grep '^EVENT_CALLER_WATCH_TABLE=' -A 20 "$REPO_ROOT/scripts/patrol-modes/patrol_lib.sh" | sed -n "/^EVENT_CALLER_WATCH_TABLE='/,/'$/p" | sed "1s/^EVENT_CALLER_WATCH_TABLE='//; \$s/'$//")"
if [ "$(printf '%s\n' "$ec_table" | grep -c .)" -ne 7 ]; then
  fail "event-caller watch table carries seven entries" \
    "the class is the seven event-triggered reusable callers (five pure event callers plus greetings and ai-fix); found $(printf '%s\n' "$ec_table" | grep -c .)"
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

# --- error contract: unknown mode and no mode ---
output=$("$SCRIPT" bogus-mode 2>&1)
code=$?
assert_exit_code "unknown mode exit" 1 "$code"
assert_contains "unknown mode message" "$output" "unknown mode 'bogus-mode'"
# The unknown-mode message must teach the new mode's name so an
# operator who types a near-miss (stuck-queued, stuckqueued-count)
# finds the right one in the diagnostic.
assert_contains "unknown mode lists stuck-queued-count" "$output" "stuck-queued-count"
# The unknown-mode message must teach this mode's name too (the same
# operator-near-miss rule), and it does only if the `*)` arm's
# expected-mode string carries it - the mode-arm lockstep gate's
# third site enforces the same lockstep from the script side.
assert_contains "unknown mode lists event-caller-failure-count" "$output" "event-caller-failure-count"
# The unknown-mode message must teach the stranded-check mode's name
# too (the same operator-near-miss rule, the lockstep gate's third
# site).
assert_contains "unknown mode lists stranded-check-count" "$output" "stranded-check-count"

# --- stranded-check-count: the cross-PR cancellation class (the
# detection half of #1158, folded into #1147; a cancelled
# `pull_request_target` run that is the newest run of its (workflow,
# branch) pair on an open PR strands the check that run would have
# produced) ---
#
# make_stranded_stub_gh <dir> <page_files...>
# Same shape as make_event_caller_stub_gh: a fake `gh` that counts
# calls in $dir/gh.calls and serves the numbered page files in call
# order. The stranded mode makes TWO kinds of calls (the paged runs
# walk, then one open-PR resolution query per cancelled-newest
# candidate), and the stub distinguishes them by URL: a `pulls?head=`
# query answers from the caller-supplied PR-answer file ($dir/pr_answer,
# default `0`) and appends its argv to $dir/pr.argv; anything else
# serves the numbered page files in ordinal order and appends its
# argv to $dir/walk.argv - so a page-shape assert reads the walk's
# own argv, not the resolution query's.
# A fake `gh` layered ON make_event_caller_stub_gh's page-ordinal
# stub (the generator is invoked first to build the numbered-page
# server, then this wrapper is installed ahead of it): the stranded
# mode makes TWO kinds of calls - the paged runs walk, then one
# open-PR resolution query per cancelled-newest candidate - so the
# wrapper intercepts `pulls?head=` URLs (answering from the
# caller-supplied PR-answer file, $dir/pr_answer, default `0`, and
# appending its argv to $dir/pr.argv) and forwards everything else to
# the page server built underneath (whose argv lands in $dir/gh.argv
# as before) - so a page-shape assert reads the walk's own argv, and
# a resolution-shape assert reads $dir/pr.argv. The wrapper bumps
# $dir/gh.calls BEFORE branching, and the page server bumps it again
# for forwarded calls, so gh.calls upper-bounds every call kind (an
# exec'd walk call counts twice; an intercepted resolution call
# once) - the suite's call-count asserts compare against that
# upper bound.
make_stranded_stub_gh() {
  local dir="$1"; shift
  mkdir -p "$dir"
  [ -f "$dir/pr_answer" ] || printf '0\n' > "$dir/pr_answer"
  make_event_caller_stub_gh "$dir" "$@"
  mv "$dir/gh" "$dir/gh-pages"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
CALLS_FILE="${dir}/gh.calls"
ORDINAL=0
if [ -f "\$CALLS_FILE" ]; then ORDINAL="\$(cat "\$CALLS_FILE")"; fi
printf '%s\n' "\$((ORDINAL + 1))" > "\$CALLS_FILE"
case "\$2" in
  *"pulls?head="*)
    printf '%s\n' "\$*" >> "${dir}/pr.argv"
    cat "${dir}/pr_answer"
    exit 0
    ;;
esac
export ORDINAL="\$ORDINAL"
exec "\$(dirname "\$0")/gh-pages" "\$@"
STUB
  chmod +x "$dir/gh"
}

# --- sc1: the walk's query shape: event=pull_request_target, BOTH
# window bounds server-side, per_page=100, the wf|branch|conclusion
# projection with the raw-count marker, newest-first grouping (the
# first occurrence of a pair is its newest run) ---
sc_dir="$work_dir/sc_stranded"
mkdir -p "$sc_dir"
{
  printf '# page_runs 5\n'
  # newest-first: the stranded pair first (newest run cancelled),
  # then its older same-branch run (a benign supersede), then two
  # runs of a pair whose newest succeeded, then another branch.
  printf '227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n'
  printf '231082509|dependabot/github_actions/example-bump|kubestellar|success\n'
  printf '227616943|ops/green-branch|kubestellar|success\n'
  printf '227616940|ops/green-branch|kubestellar|success\n'
  printf '231082511|dependabot/github_actions/example-bump|kubestellar|skipped\n'
} > "$sc_dir/p0"
printf '1\n' > "$sc_dir/pr_answer"
make_stranded_stub_gh "$sc_dir" "$sc_dir/p0"
output=$(GH="$sc_dir/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check detected-window exit" 0 "$code"
assert_contains "stranded-check detected count line" "$output" "run_count=1"
sc_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$sc_line_count" -ne 1 ]; then
  fail "stranded-check single-line contract" "expected exactly one output line, got $sc_line_count"
fi
sc_argv="$(cat "$sc_dir/gh.argv")"
assert_contains "stranded-check argv event filter" "$sc_argv" "event=pull_request_target"
assert_contains "stranded-check argv both window bounds server-side" "$sc_argv" \
  "created=2026-12-20T10:00:00Z..2026-12-21T12:00:00Z"
assert_contains "stranded-check argv page size" "$sc_argv" "per_page=100"
assert_contains "stranded-check argv projection carries the workflow id" "$sc_argv" '.workflow_id'
assert_contains "stranded-check argv projection carries the head branch" "$sc_argv" '.head_branch'
assert_contains "stranded-check argv projection carries the head owner" "$sc_argv" \
  '.head_repository.owner.login'
assert_contains "stranded-check argv projection carries the conclusion" "$sc_argv" '.conclusion'
assert_contains "stranded-check argv raw-count marker" "$sc_argv" '# page_runs'

# --- sc2: the open-PR resolution query shape: head=<owner>:<branch>
# with the owner taken from the run's OWN head-repository owner (the
# same-repo run's owner IS the repository owner), state=open ---
sc_dir2="$work_dir/sc_prshape"
mkdir -p "$sc_dir2"
printf '# page_runs 1\n227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n' > "$sc_dir2/p0"
printf '1\n' > "$sc_dir2/pr_answer"
make_stranded_stub_gh "$sc_dir2" "$sc_dir2/p0"
output=$(GH="$sc_dir2/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check pr-shape exit" 0 "$code"
assert_contains "stranded-check count after resolution" "$output" "run_count=1"
sc_last_argv="$(cat "$sc_dir2/pr.argv")"
assert_contains "stranded-check resolution queries the pulls-by-head endpoint" "$sc_last_argv" \
  "repos/kubestellar/homebrew-tap/pulls?head=kubestellar%3Adependabot/github_actions/example-bump"
assert_contains "stranded-check resolution filters open PRs" "$sc_last_argv" "state=open"

# --- sc3: a cancelled-newest pair whose PR is NOT open is benign
# (the same-PR supersede on a merged or closed PR's branch): the
# resolution answer 0 keeps the count at zero ---
sc_dir3="$work_dir/sc_benign"
mkdir -p "$sc_dir3"
printf '# page_runs 2\n227616943|guide/closed-branch|kubestellar|cancelled\n227616943|guide/closed-branch|kubestellar|success\n' > "$sc_dir3/p0"
printf '0\n' > "$sc_dir3/pr_answer"
make_stranded_stub_gh "$sc_dir3" "$sc_dir3/p0"
output=$(GH="$sc_dir3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check benign exit" 0 "$code"
assert_contains "stranded-check benign count line" "$output" "run_count=0"

# --- sc4: an older cancelled run superseded by a NEWER green run on
# the same pair is not a candidate at all (newest-first grouping: the
# pair's first occurrence is the green run; the cancelled one never
# inserts), so no resolution query is made ---
sc_dir4="$work_dir/sc_superseded"
mkdir -p "$sc_dir4"
printf '# page_runs 2\n227616943|ops/superseded-branch|kubestellar|success\n227616943|ops/superseded-branch|kubestellar|cancelled\n' > "$sc_dir4/p0"
printf '1\n' > "$sc_dir4/pr_answer"
make_stranded_stub_gh "$sc_dir4" "$sc_dir4/p0"
output=$(GH="$sc_dir4/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check superseded exit" 0 "$code"
assert_contains "stranded-check superseded count line" "$output" "run_count=0"
sc4_calls="$(cat "$sc_dir4/gh.calls")"
if [ "$sc4_calls" -ne 1 ]; then
  fail "stranded-check superseded pair makes no resolution query" \
    "a green-newest pair must not be resolved (only cancelled-newest pairs are candidates); made $sc4_calls call(s)"
fi

# --- sc5: pagination keys on the RAW page count (a full page pages
# on even when no pair on it is a candidate) ---
sc_dir5="$work_dir/sc_paged"
mkdir -p "$sc_dir5"
{
  printf '# page_runs 100\n'
  for i in $(seq 1 100); do printf '227616940|ops/filler-%s|kubestellar|success\n' "$i"; done
} > "$sc_dir5/p0"
printf '# page_runs 1\n227616943|dependabot/github_actions/late-bump|kubestellar|cancelled\n' > "$sc_dir5/p1"
printf '1\n' > "$sc_dir5/pr_answer"
make_stranded_stub_gh "$sc_dir5" "$sc_dir5/p0" "$sc_dir5/p1"
output=$(GH="$sc_dir5/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check paged exit" 0 "$code"
assert_contains "stranded-check paged count line" "$output" "run_count=1"
sc5_calls="$(cat "$sc_dir5/gh.calls")"
if [ "$sc5_calls" -lt 3 ]; then
  fail "stranded-check pages on a full page" \
    "the walk must page past a full raw page (100 raw runs, no candidates on it); made $sc5_calls call(s)"
fi

# --- sc6: a clean window (zero runs) prints run_count=0 and exits 0
# (a non-zero count is the detected state, not a failure) ---
sc_dir6="$work_dir/sc_clean"
mkdir -p "$sc_dir6"
printf '# page_runs 0\n' > "$sc_dir6/p0"
make_stranded_stub_gh "$sc_dir6" "$sc_dir6/p0"
output=$(GH="$sc_dir6/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check clean-window exit" 0 "$code"
assert_contains "stranded-check clean-window count line" "$output" "run_count=0"

# --- sc7: a failed walk query is fatal, prints NO count line, and
# the diagnostic names the repo, the page and the window ---
sc_dir7="$work_dir/sc_dead"
mkdir -p "$sc_dir7"
cat > "$sc_dir7/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
echo "gh: authentication failed" >&2
exit 1
STUB
chmod +x "$sc_dir7/gh"
output=$(GH="$sc_dir7/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check failed-walk exit" 1 "$code"
assert_contains "stranded-check failed-walk diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "stranded-check failed-walk diagnostic names the page" "$output" "page=1"
assert_contains "stranded-check failed-walk diagnostic names the window" "$output" \
  "window=2026-12-20T10:00:00Z..2026-12-21T12:00:00Z"
assert_not_contains "stranded-check failed-walk prints no count line" "$output" "run_count="

# --- sc8: an unparsable run line (fewer than the three fields) is
# fatal rather than an undercount ---
sc_dir8="$work_dir/sc_badline"
mkdir -p "$sc_dir8"
# A THREE-field line (the pre-owner projection's shape) is unparsable
# under the four-field contract: stub drift must fail loudly, never
# read as an owner-less page.
printf '# page_runs 1\n227616943|only-three-fields|cancelled\n' > "$sc_dir8/p0"
make_stranded_stub_gh "$sc_dir8" "$sc_dir8/p0"
output=$(GH="$sc_dir8/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check unparsable-line exit" 1 "$code"
assert_contains "stranded-check unparsable-line diagnostic" "$output" \
  "unparsable run line '227616943|only-three-fields|cancelled'"
assert_not_contains "stranded-check unparsable-line prints no count line" "$output" "run_count="

# --- sc9: an unparsable page_runs marker is fatal (a corrupt or
# stub-drifted response must not read as a partial page of zero) ---
sc_dir9="$work_dir/sc_badmarker"
mkdir -p "$sc_dir9"
printf 'no marker at all\n' > "$sc_dir9/p0"
make_stranded_stub_gh "$sc_dir9" "$sc_dir9/p0"
output=$(GH="$sc_dir9/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check unparsable-marker exit" 1 "$code"
assert_contains "stranded-check unparsable-marker diagnostic" "$output" "unparsable page_runs"
assert_not_contains "stranded-check unparsable-marker prints no count line" "$output" "run_count="

# --- sc10: a failed open-PR resolution query is fatal (a dead
# resolution must not read as "no open PR" and drop the candidate) ---
sc_dir10="$work_dir/sc_prdead"
mkdir -p "$sc_dir10"
cat > "$sc_dir10/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
case "$2" in
  *"pulls?head="*)
    echo "gh: rate limited" >&2
    exit 1
    ;;
esac
printf '# page_runs 1\n227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n'
exit 0
STUB
chmod +x "$sc_dir10/gh"
output=$(GH="$sc_dir10/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check dead-resolution exit" 1 "$code"
assert_contains "stranded-check dead-resolution diagnostic names the branch" "$output" \
  "branch=dependabot/github_actions/example-bump"
assert_contains "stranded-check dead-resolution diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_not_contains "stranded-check dead-resolution prints no count line" "$output" "run_count="

# --- sc11: a non-numeric STRANDED_CHECK_WINDOW_HOURS fails loudly
# (the LOOKBACK_HOURS / STUCK_THRESHOLD_HOURS / EVENT_CALLER_WINDOW_HOURS
# refusal shape) ---
output=$(GH="$sc_dir6/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STRANDED_CHECK_WINDOW_HOURS="twenty-six" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check non-numeric-window exit" 1 "$code"
assert_contains "stranded-check non-numeric-window message" "$output" \
  "STRANDED_CHECK_WINDOW_HOURS must be a positive integer"
assert_not_contains "stranded-check non-numeric-window prints no count line" "$output" "run_count="

# --- sc12: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$sc_dir6/gh" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check missing-env exit" 1 "$code"
assert_contains "stranded-check missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- sc13: the window override reaches the query (the default is
# 26h); a window of 48h must move the created= bound earlier ---
sc_dir13="$work_dir/sc_window"
mkdir -p "$sc_dir13"
printf '# page_runs 0\n' > "$sc_dir13/p0"
make_stranded_stub_gh "$sc_dir13" "$sc_dir13/p0"
output=$(GH="$sc_dir13/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" STRANDED_CHECK_WINDOW_HOURS=48 \
  "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check window-override exit" 0 "$code"
assert_contains "stranded-check window override reaches the query" \
  "$(cat "$sc_dir13/gh.argv")" \
  "created=2026-12-19T12:00:00Z..2026-12-21T12:00:00Z"

# --- sc14: a page-cap-exhausted walk is FATAL, naming the cap and
# the fetched total, never printing the walked-so-far count (a
# truncated window must never read as a clean one - the #846 class's
# contract; the missing pages could hold the green canceller that
# would de-strand a candidate) ---
sc_dir14="$work_dir/sc_cap"
mkdir -p "$sc_dir14"
{
  printf '# page_runs 100\n'
  for i in $(seq 1 100); do printf '227616940|ops/filler-%s|kubestellar|success\n' "$i"; done
} > "$sc_dir14/full"
sc_pages=()
for _ in $(seq 1 10); do sc_pages+=("$sc_dir14/full"); done
make_stranded_stub_gh "$sc_dir14" "${sc_pages[@]}"
output=$(GH="$sc_dir14/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check page-cap exit" 1 "$code"
assert_contains "stranded-check page-cap diagnostic" "$output" "page cap exhausted"
assert_contains "stranded-check page-cap diagnostic names the cap" "$output" \
  "raise STRANDED_CHECK_MAX_PAGES (currently 10 pages x 100 runs)"
assert_not_contains "stranded-check page-cap prints no count line" "$output" "run_count="

# --- sc15: two stranded candidates on open PRs both count (the
# 2026-12-21 burst's live shape: two dependabot PRs, one burst) ---
sc_dir15="$work_dir/sc_two"
mkdir -p "$sc_dir15"
{
  printf '# page_runs 4\n'
  printf '227616943|dependabot/github_actions/bump-one|kubestellar|cancelled\n'
  printf '227616943|dependabot/github_actions/bump-two|kubestellar|cancelled\n'
  printf '231082509|dependabot/github_actions/bump-one|kubestellar|success\n'
  printf '227616940|ops/other-branch|kubestellar|success\n'
} > "$sc_dir15/p0"
printf '1\n' > "$sc_dir15/pr_answer"
make_stranded_stub_gh "$sc_dir15" "$sc_dir15/p0"
output=$(GH="$sc_dir15/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check two-candidates exit" 0 "$code"
assert_contains "stranded-check two-candidates count line" "$output" "run_count=2"

# --- sc16: a cancelled-newest pair on a FORK head resolves against
# the fork's owner, not REPOSITORY's owner half (the thirteen fork-head
# pull_request_target runs this repository carries - ChinesePrince07's
# test/patrol-policy-cutoff, kr-subh's fix/issue-858 - would be silently
# dropped if the resolution always took the repository owner: the API
# answers pulls?head=kubestellar:fix/issue-858 with zero rows while the
# PR lives under kr-subh) ---
sc_dir16="$work_dir/sc_fork"
mkdir -p "$sc_dir16"
printf '# page_runs 1\n227616943|fix/issue-858|kr-subh|cancelled\n' > "$sc_dir16/p0"
printf '1\n' > "$sc_dir16/pr_answer"
make_stranded_stub_gh "$sc_dir16" "$sc_dir16/p0"
output=$(GH="$sc_dir16/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check fork-head exit" 0 "$code"
assert_contains "stranded-check fork-head count line" "$output" "run_count=1"
sc16_pr_argv="$(cat "$sc_dir16/pr.argv")"
assert_contains "stranded-check fork-head resolution uses the fork owner" "$sc16_pr_argv" \
  "pulls?head=kr-subh%3Afix/issue-858"
assert_not_contains "stranded-check fork-head never queries the repo owner" "$sc16_pr_argv" \
  "head=kubestellar%3Afix/issue-858"

# --- sc17: a run whose head owner is EMPTY (the API omitted the
# head-repository object) falls back to REPOSITORY's owner half - the
# same-repo default - so the candidate is resolved, never dropped ---
sc_dir17="$work_dir/sc_noowner"
mkdir -p "$sc_dir17"
printf '# page_runs 1\n227616943|dependabot/github_actions/ownerless-bump||cancelled\n' > "$sc_dir17/p0"
printf '1\n' > "$sc_dir17/pr_answer"
make_stranded_stub_gh "$sc_dir17" "$sc_dir17/p0"
output=$(GH="$sc_dir17/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check ownerless exit" 0 "$code"
assert_contains "stranded-check ownerless count line" "$output" "run_count=1"
sc17_pr_argv="$(cat "$sc_dir17/pr.argv")"
assert_contains "stranded-check ownerless resolution falls back to the repo owner" "$sc17_pr_argv" \
  "pulls?head=kubestellar%3Adependabot/github_actions/ownerless-bump"

# --- sc18: an octal-SHAPED STRANDED_CHECK_WINDOW_HOURS (a digit-only
# value with a leading zero) is rejected, not silently octal-read:
# bash's arithmetic parses '08' as an octal literal and fails ("value
# too great for base"), leaving the since-bound EMPTY and the query
# going out with no lower bound - a false all-clear. '0' is rejected
# too (the message says positive; a zero window measures nothing),
# and '010' must read as ten hours, never the eight an octal read
# would silently narrow it to ---
sc_dir18="$work_dir/sc_octal"
mkdir -p "$sc_dir18"
printf '# page_runs 0\n' > "$sc_dir18/p0"
make_stranded_stub_gh "$sc_dir18" "$sc_dir18/p0"
for sc_octal_value in 08 09 010 0; do
  output=$(GH="$sc_dir18/gh" REPOSITORY="kubestellar/homebrew-tap" \
    STRANDED_CHECK_WINDOW_HOURS="$sc_octal_value" \
    "$SCRIPT" stranded-check-count 2>&1)
  code=$?
  assert_exit_code "stranded-check octal-window exit ($sc_octal_value)" 1 "$code"
  assert_contains "stranded-check octal-window message ($sc_octal_value)" "$output" \
    "STRANDED_CHECK_WINDOW_HOURS must be a positive integer"
  assert_not_contains "stranded-check octal-window prints no count line ($sc_octal_value)" \
    "$output" "run_count="
done

# --- sc19: a value that reaches the arithmetic still parses base 10
# (the 10# belt under the guard's braces): a plain two-digit window
# moves the created= bound by exactly that many hours ---
sc_dir19="$work_dir/sc_base10"
mkdir -p "$sc_dir19"
printf '# page_runs 0\n' > "$sc_dir19/p0"
make_stranded_stub_gh "$sc_dir19" "$sc_dir19/p0"
output=$(GH="$sc_dir19/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" STRANDED_CHECK_WINDOW_HOURS=13 \
  "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check base-10 window exit" 0 "$code"
assert_contains "stranded-check base-10 window bound reaches the query" \
  "$(cat "$sc_dir19/gh.argv")" \
  "created=2026-12-20T23:00:00Z..2026-12-21T12:00:00Z"

# --- sc20: a crafted branch name cannot inject a query parameter into
# the resolution URL (issue #1166: the head value must be percent-
# encoded, because git ref rules allow & = ? and GitHub honors the
# FIRST duplicate query parameter - a branch named evil&state=closed
# otherwise flips the resolution to state=closed, the open PR reads
# as absent, and the stranded check silently drops from the count) ---
sc_dir20="$work_dir/sc_inject"
mkdir -p "$sc_dir20"
printf '# page_runs 1\n227616943|evil&state=closed|kubestellar|cancelled\n' > "$sc_dir20/p0"
printf '1\n' > "$sc_dir20/pr_answer"
make_stranded_stub_gh "$sc_dir20" "$sc_dir20/p0"
output=$(GH="$sc_dir20/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check crafted-branch exit" 0 "$code"
assert_contains "stranded-check crafted-branch count line" "$output" "run_count=1"
sc20_pr_argv="$(cat "$sc_dir20/pr.argv")"
assert_contains "stranded-check crafted-branch encodes the head value" "$sc20_pr_argv" \
  "pulls?head=kubestellar%3Aevil%26state%3Dclosed&state=open&per_page=1"
# The injected separator must NOT reach the URL raw: the encoded form
# is the only place the branch's & can appear, so a raw
# `:evil&state=` substring in the resolution argv is the injection
# itself (the first-duplicate-wins flip GitHub applies).
assert_not_contains "stranded-check crafted-branch never sends the raw ampersand" "$sc20_pr_argv" \
  ":evil&state="

# --- sc21: the percent-encoded head value still resolves an honest
# branch (the encoding is transport-only: every legal branch name
# must answer identically through it, the live-verified contract the
# kb sibling's buildPullsByHeadUrl records) ---
sc_dir21="$work_dir/sc_encoded_ok"
mkdir -p "$sc_dir21"
printf '# page_runs 1\n227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n' > "$sc_dir21/p0"
printf '1\n' > "$sc_dir21/pr_answer"
make_stranded_stub_gh "$sc_dir21" "$sc_dir21/p0"
output=$(GH="$sc_dir21/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check encoded-honest-branch exit" 0 "$code"
assert_contains "stranded-check encoded-honest-branch count line" "$output" "run_count=1"
sc21_pr_argv="$(cat "$sc_dir21/pr.argv")"
assert_contains "stranded-check honest branch encodes its colon" "$sc21_pr_argv" \
  "pulls?head=kubestellar%3Adependabot/github_actions/example-bump&state=open&per_page=1"

# --- no-mode (empty-argument) error contract: the dispatcher with no
# argument at all exits 1 naming the empty mode (restored here after
# the sc-block insertion dropped it - nothing else pins this shape:
# the unknown-mode case covers a bogus NON-empty mode only, and
# check_mode_arm_lockstep.py pins the error string's mode list, not
# the no-argument exit) ---
output=$("$SCRIPT" 2>&1)
code=$?
assert_exit_code "no mode exit" 1 "$code"
assert_contains "no mode message" "$output" "unknown mode ''"

finish "startup_failure_patrol"
