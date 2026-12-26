#!/usr/bin/env bash
# test_startup_failure_patrol.stranded.sh - the stranded family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The stranded-check-count mode (the cross-PR cancellation class), sc1-sc22 plus the sc10a warn-arm case.
#
# Usage: scripts/test_startup_failure_patrol.stranded.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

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

# --- sc10a: a gh that succeeds while warning on stderr keeps the
# walk's stdout contract (#1162 measured the warn-passthrough arms at
# both of the stranded mode's queries unexecuted on main b1408ea,
# and the newest merged kcov report on main e016b0c still records
# both lineNoCov hits 0 - the walk's passthrough and the open-PR
# resolution's; the stuck mode's s10 twin for both halves of this
# mode, the #1538 shape): the warning passes through on BOTH the
# walk query and the open-PR resolution while each still parses, so
# a rate-limit notice cannot read as an unparsable page or a dead
# resolution ---
sc_dir10a="$work_dir/sc_warn"
mkdir -p "$sc_dir10a"
cat > "$sc_dir10a/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" > "$(dirname "$0")/gh.argv"
if [ "$1" != "api" ]; then
  echo "unexpected gh invocation: $*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
case "$2" in
  *"pulls?head="*)
    printf '1\n'
    exit 0
    ;;
esac
printf '# page_runs 1\n227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n'
exit 0
STUB
chmod +x "$sc_dir10a/gh"
output=$(GH="$sc_dir10a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check warn-on-stderr exit" 0 "$code"
assert_contains "stranded-check warn-on-stderr count line" "$output" "run_count=1"
# Exactly one warning per query kind: the walk query warns and the
# resolution query warns; a third occurrence would mean a query ran
# that the case never shaped.
sc_warn_count="$(printf '%s\n' "$output" | grep -c 'rate limit approaching' || true)"
if [ "$sc_warn_count" -ne 2 ]; then
  fail "stranded-check warn-on-stderr warns once per query kind" \
    "expected the warning on the walk query and the resolution query (2), saw $sc_warn_count"
fi
assert_not_contains "stranded-check warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable"
sc_warn_stdout_only=$(GH="$sc_dir10a/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>/dev/null)
code=$?
assert_exit_code "stranded-check warn-on-stderr stdout-only exit" 0 "$code"
if [ "$sc_warn_stdout_only" != "run_count=1" ]; then
  fail "stranded-check warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=1' on stdout alone, got '$sc_warn_stdout_only'"
fi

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

# --- sc22: an unparsable open-PR answer is fatal (a corrupt or
# stub-drifted jq answer must not read as "no open PR" and drop the
# candidate, the same undercount class sc8/sc9/sc10 pin for the
# walk's own answers) ---
sc_dir22="$work_dir/sc_badpranswer"
mkdir -p "$sc_dir22"
printf '# page_runs 1\n227616943|dependabot/github_actions/example-bump|kubestellar|cancelled\n' > "$sc_dir22/p0"
# 'null' is the shape a jq filter over an unexpected payload prints
# (an API error document, a projection change): non-numeric, so the
# case guard below must refuse it before the -gt comparison.
printf 'null\n' > "$sc_dir22/pr_answer"
make_stranded_stub_gh "$sc_dir22" "$sc_dir22/p0"
output=$(GH="$sc_dir22/gh" REPOSITORY="kubestellar/homebrew-tap" \
  NOW="2026-12-21 12:00 UTC" "$SCRIPT" stranded-check-count 2>&1)
code=$?
assert_exit_code "stranded-check unparsable-pr-answer exit" 1 "$code"
assert_contains "stranded-check unparsable-pr-answer diagnostic" "$output" \
  "unparsable open-PR answer 'null'"
assert_contains "stranded-check unparsable-pr-answer diagnostic names the branch" "$output" \
  "branch=dependabot/github_actions/example-bump"
assert_not_contains "stranded-check unparsable-pr-answer prints no count line" "$output" "run_count="

finish "stranded"
