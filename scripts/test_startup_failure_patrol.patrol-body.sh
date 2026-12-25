#!/usr/bin/env bash
# test_startup_failure_patrol.patrol-body.sh - the patrol-body family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The burst body rendering: base/empty/hostile cases, the missing-env refusal and the branch-dedup SIGPIPE regression.
#
# Usage: scripts/test_startup_failure_patrol.patrol-body.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the split)
# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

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

finish "patrol-body"
