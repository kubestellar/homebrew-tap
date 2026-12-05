#!/usr/bin/env bash
# test_workflow_failure_notify_edge_cases.sh — supplementary regression
# tests for scripts/workflow_failure_notify.sh covering error and branch
# cases not exercised by scripts/test_workflow_failure_notify.sh:
#
#   1. no mode arg at all (falls through to the `*)` case with an empty
#      quoted mode — distinct from an unknown non-empty mode).
#   2. issue-body with WORKFLOW_FILE unset — must exit 1 with the exact
#      "missing required env var WORKFLOW_FILE" message. The base suite
#      only exercises the missing-RUN_ID path in comment-body mode; this
#      guards the issue-body-only require call so a future edit can't
#      silently drop the WORKFLOW_FILE check.
#   3. issue-body with WORKFLOW_NAME unset — must exit 1 before reaching
#      any other require, guarding the require order.
#   4. FAILED_JOBS explicitly set to the empty string (versus unset) —
#      the row must still be omitted in both comment-body and issue-body
#      modes. This guards the `[ -n "${FAILED_JOBS:-}" ]` branch against
#      a future rewrite that swaps in a `-v`/`+x` test which would
#      accept an empty string as "set" and render a broken row.
#
# Usage: scripts/test_workflow_failure_notify_edge_cases.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

# shellcheck source=scripts/test_lib.sh
. "$REPO_ROOT/scripts/test_lib.sh"

# fail_count, assert_contains, assert_not_contains, and assert_exit_code
# are provided by test_lib.sh so this file and
# test_workflow_failure_notify.sh share one implementation.

# --- Case 1: no mode arg at all → empty mode reaches the `*)` case ---
output=$("$SCRIPT" 2>&1)
code=$?
assert_exit_code "no-mode exit" 1 "$code"
assert_contains "no-mode message" "$output" "unknown mode ''"

# --- Case 2: issue-body missing WORKFLOW_FILE ---
output=$(NOW="2026-09-10 12:00 UTC" WORKFLOW_NAME="Homebrew CI" RUN_ID="300" \
  RUN_URL="https://example.test/runs/300" "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body missing WORKFLOW_FILE exit" 1 "$code"
assert_contains "issue-body missing WORKFLOW_FILE message" "$output" \
  'missing required env var WORKFLOW_FILE'
assert_not_contains "issue-body missing WORKFLOW_FILE no body" "$output" \
  '## Workflow Failure'

# --- Case 3: issue-body missing WORKFLOW_NAME (require order) ---
output=$(NOW="2026-09-10 12:00 UTC" RUN_ID="301" \
  RUN_URL="https://example.test/runs/301" \
  WORKFLOW_FILE=".github/workflows/brew-ci.yml" \
  "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body missing WORKFLOW_NAME exit" 1 "$code"
assert_contains "issue-body missing WORKFLOW_NAME message" "$output" \
  'missing required env var WORKFLOW_NAME'

# --- Case 4a: comment-body with FAILED_JOBS explicitly empty ---
output=$(NOW="2026-09-10 12:00 UTC" WORKFLOW_NAME="Fuzzing" RUN_ID="400" \
  RUN_URL="https://example.test/runs/400" FAILED_JOBS="" \
  "$SCRIPT" comment-body 2>&1)
code=$?
assert_exit_code "comment-body FAILED_JOBS empty exit" 0 "$code"
assert_not_contains "comment-body FAILED_JOBS empty no row" "$output" \
  'Failed jobs'
# Sanity: the base body still rendered.
assert_contains "comment-body FAILED_JOBS empty still has run link" "$output" \
  '[#400](https://example.test/runs/400)'

# --- Case 4b: issue-body with FAILED_JOBS explicitly empty ---
output=$(NOW="2026-09-10 12:00 UTC" WORKFLOW_NAME="Homebrew CI" RUN_ID="401" \
  RUN_URL="https://example.test/runs/401" \
  WORKFLOW_FILE=".github/workflows/brew-ci.yml" FAILED_JOBS="" \
  "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body FAILED_JOBS empty exit" 0 "$code"
assert_not_contains "issue-body FAILED_JOBS empty no row" "$output" \
  'Failed jobs'
# Sanity: the base body still rendered.
assert_contains "issue-body FAILED_JOBS empty still has file row" "$output" \
  '| **File** | `.github/workflows/brew-ci.yml` |'


# --- Case 5: markdown metacharacters in interpolated fields are
# escaped (#847). WORKFLOW_NAME comes from a workflow file's `name:`
# key and FAILED_JOBS from the Actions API's job names; both are
# repo-maintained today, but Git and GitHub permit backticks, pipes,
# brackets, & and angle brackets in them, and these bodies feed the
# same auto-filed workflow-failure issues the patrol's #836 fix
# protects. Unescaped, a name carrying those characters breaks out of
# the inline-code span, splits the table row and plants live link
# syntax in an issue an on-call maintainer reads mid-incident.
hostile_name='WF `x` | [i](https://evil.example/a)&<b>'
hostile_jobs='job`one|two [j](https://evil.example/b)'
output=$(NOW="2026-12-05 12:00 UTC" WORKFLOW_NAME="$hostile_name" RUN_ID="500" \
  RUN_URL="https://example.test/runs/500" \
  WORKFLOW_FILE=".github/workflows/wf.yml" FAILED_JOBS="$hostile_jobs" \
  "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body hostile-fields exit" 0 "$code"
# the workflow-name cell stays inside one inline-code span with the
# metacharacters entity-escaped; no live link syntax survives
assert_contains "issue-body hostile workflow cell escaped" "$output" \
  '| **Workflow** | `WF &#96;x&#96; \| &#91;i&#93;(https://evil.example/a)&amp;&lt;b&gt;` |'
assert_not_contains "issue-body hostile no live link from name" "$output" \
  '[i](https://evil.example/a)'
# the failed-jobs cell is escaped too
assert_contains "issue-body hostile failed-jobs cell escaped" "$output" \
  '| **Failed jobs** | `job&#96;one\|two &#91;j&#93;(https://evil.example/b)` |'
assert_not_contains "issue-body hostile no live link from jobs" "$output" \
  '[j](https://evil.example/b)'
# the leading prose line escapes as well (it is outside a table but
# still interpolates the name into a code span)
assert_not_contains "issue-body hostile prose no raw backtick pair" "$output" \
  'The **WF `x`'

# --- Case 6: comment-body escapes the same fields ---
output=$(NOW="2026-12-05 12:00 UTC" WORKFLOW_NAME="$hostile_name" RUN_ID="501" \
  RUN_URL="https://example.test/runs/501" FAILED_JOBS="$hostile_jobs" \
  "$SCRIPT" comment-body 2>&1)
code=$?
assert_exit_code "comment-body hostile-fields exit" 0 "$code"
assert_contains "comment-body hostile name escaped" "$output" \
  '**Still failing** — `WF &#96;x&#96; \| &#91;i&#93;(https://evil.example/a)&amp;&lt;b&gt;`'
assert_not_contains "comment-body hostile no live link" "$output" \
  '[i](https://evil.example/a)'
assert_contains "comment-body hostile jobs escaped" "$output" \
  '`job&#96;one\|two &#91;j&#93;(https://evil.example/b)`'

# --- Case 7: benign values render byte-identically (no over-escaping) ---
output=$(NOW="2026-12-05 12:00 UTC" WORKFLOW_NAME="Homebrew CI" RUN_ID="502" \
  RUN_URL="https://example.test/runs/502" \
  WORKFLOW_FILE=".github/workflows/brew-ci.yml" FAILED_JOBS="brew audit" \
  "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body benign exit" 0 "$code"
assert_contains "issue-body benign workflow cell unchanged" "$output" \
  '| **Workflow** | `Homebrew CI` |'
assert_contains "issue-body benign jobs cell unchanged" "$output" \
  '| **Failed jobs** | `brew audit` |'
assert_contains "issue-body benign file cell unchanged" "$output" \
  '| **File** | `.github/workflows/brew-ci.yml` |'

# --- Case 8: WORKFLOW_FILE metacharacters are escaped too ---
output=$(NOW="2026-12-05 12:00 UTC" WORKFLOW_NAME="Fuzzing" RUN_ID="503" \
  RUN_URL="https://example.test/runs/503" \
  WORKFLOW_FILE=".github/workflows/fz"'`'"z|[y].yml" \
  "$SCRIPT" issue-body 2>&1)
code=$?
assert_exit_code "issue-body hostile file exit" 0 "$code"
assert_contains "issue-body hostile file cell escaped" "$output" \
  '| **File** | `.github/workflows/fz&#96;z\|&#91;y&#93;.yml` |'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh edge-case assertions passed"
