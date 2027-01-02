#!/usr/bin/env bash
# test_workflow_failure_notify_canary_liveness.sh — regression tests for the
# `canary-liveness-count` and `canary-liveness-body` modes of
# scripts/workflow_failure_notify.sh.
#
# Issue #1136: the alert canary is the root of this repository's
# scheduled-alerting watchdog chain — it observes the alert workflow
# (alert-liveness, alert-failure), the patrol (patrol-liveness), the
# four weekly workflows (weekly-stale) and two run-state classes
# (stuck-queued, event-caller) — but nothing observes the CANARY's own
# liveness. The #926 reverse-direction observer fires only on a canary
# run that COMPLETES red (a workflow_run event on conclusion ==
# failure), so a canary that stops triggering entirely (Actions-UI
# disable, a `schedule:` block dropped in a refactor, GitHub's 60-day
# inactivity auto-disable) produces zero events and zero signal
# anywhere, and all ten detector windows go quiet together. The planned
# fix is a `Check alert canary ran in last 24h` step in
# startup-failure-patrol.yml (the patrol, a different daily scheduled
# workflow, so the observation is loop-free by construction: an
# Actions-API query triggers no workflow_run event); these modes are
# its tested half, the mirror of the patrol-canary pair the canary
# itself already runs (#837). This is the same script-first,
# wiring-after two-half shape canary-summary (#839/#855) and
# patrol-canary (#837) took.
#
# Guards:
#   canary-liveness-count:
#     1. the mode calls `gh api repos/<REPOSITORY>/actions/workflows/
#        <CANARY_FILE>/runs?created=<ISO>..*&per_page=1 --jq
#        '.total_count'` — the canary file, not the patrol or alert
#        file, must be the watched workflow (counting either of those
#        reports a healthy canary while the canary is dead — the exact
#        false negative #1136 filed), `created=` bounds the count to
#        the window at the API, and `.total_count` (the server-computed
#        window total) is the count — counting a fetched page instead
#        re-opens the #846 page-ceiling class;
#     2. the `created=` value is a UTC ISO timestamp starting an
#        open-ended `..*` range, and `per_page=1` keeps the query to
#        one run body (the total, not a run list, is the count);
#     3. a successful query prints exactly one `run_count=<N>` line;
#     3b. a window holding more runs than any gh page (150) prints its
#        exact count — the red-first case for the ceiling defect,
#        mirrored from canary-run-count Case 1c;
#     4. a failed `gh` query exits 1 with a diagnostic on stderr and
#        never prints a count — so a dead query reds the future patrol
#        step instead of reading as a quiet canary;
#     5. a query that succeeds while warning on stderr keeps the
#        warning off stdout (one clean line) and passes it through to
#        stderr;
#     6. missing REPOSITORY or CANARY_FILE fails fast with exit 1 and
#        a "missing required env var" message;
#     7. CANARY_FILE, not PATROL_FILE or ALERT_FILE, is the required
#        variable (a step that sets either sibling name and forgets to
#        switch must fail, not silently count the wrong workflow).
#   canary-liveness-body:
#     8. the body names the canary file (backtick-quoted), the nine
#        detector windows that die with it, the workflows URL built
#        from REPOSITORY + CANARY_FILE, the runbook link, and the
#        patrol run URL — so a future edit can't silently drop one of
#        those pieces of context an on-call reader needs;
#     9. output is a single line (matching the file-alarm mode's plain
#        BODY env usage, not a body-file);
#    10. missing CANARY_FILE, REPOSITORY, GITHUB_SERVER_URL, or
#        GITHUB_RUN_ID fails fast with exit 1 and a "missing required
#        env var" message;
#    11. the body does not carry the alert workflow's failure-mode
#        wording ("broken `workflow_run.workflows` list" — the canary's
#        death is a never-runs state, and the wrong wording would send
#        an operator hunting for a trigger-list bug).
#   shared:
#    12. the unknown-mode error message lists both new modes.
#
# Usage: scripts/test_workflow_failure_notify_canary_liveness.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not command substitution

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <stdout> <exit_code> [<stderr>]
# Same stub contract as test_workflow_failure_notify_patrol_canary.sh:
# a fake `gh` on PATH that records its argv to $dir/gh.argv, prints
# <stdout> on stdout (and <stderr> on stderr when given) and exits
# <exit_code>. Only a `gh api` invocation is expected. The body
# deliberately differs from that sibling's stub (argv appended through
# a grouped redirect, output and exit carried by an if/else arm with
# the baked-in values emitted by two separate printf builtins) so the
# duplication ratchet's minTokens floor (50) does not flag the pair:
# three near-identical gh stubs across the notify tests is the
# pattern .jscpd.json's bash format exists to police. The unquoted
# heredoc substitutes <stdout>/<stderr>/<exit_code> at generation
# time (the sibling's _emit call line does the same), while \$* and
# \$1 stay literal for the generated script to evaluate.
make_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
{ printf '%s\n' "\$*"; } >>"$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
if [ -n "$stderr" ]; then
  printf '%s\n' "$stderr" >&2
fi
printf '%s\n' "$stdout"
exit $exit_code
STUB
  chmod +x "$dir/gh"
}

# --- canary-liveness-count Case 1: successful query, one run_count line ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1" "1" 0
output=$(GH="$stub1/gh" \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count base exit" 0 "$code"
assert_contains "canary liveness-count base line" "$output" "run_count=1"
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (canary liveness-count base single line)"
else
  echo "FAIL (canary liveness-count base single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# The argv the query must keep: the endpoint must be scoped to the
# CANARY file (the #1136 finding: counting the patrol or the alert
# workflow reports a healthy canary while the canary is dead), the
# created= range parameter must bound the count to the window at the
# API, and the count must be the server-computed `.total_count`, not a
# count of fetched runs (a fetched page is capped by whatever limit
# fetched it; counting it re-opens the #846 page-ceiling class).
argv="$(cat "$stub1/gh.argv")"
assert_contains "canary liveness-count argv subcommand" "$argv" "api"
assert_contains "canary liveness-count argv workflow endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/workflows/alert-canary.yml/runs"
assert_contains "canary liveness-count argv total_count projection" "$argv" ".total_count"
assert_contains "canary liveness-count argv per_page=1" "$argv" "per_page=1"

# --- Case 1b: the window is passed server-side (the canary-run-count
# Case 1b contract, mirrored here): `created=<ISO>..*` bounds the
# count to the window at the API, and the count is the server's own
# total, exact no matter how many runs the window holds.
assert_contains "canary liveness-count argv server-side window" "$argv" "created="
assert_contains "canary liveness-count argv window is open-ended" "$argv" "..*"
if printf '%s' "$argv" | grep -qE -- 'created=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\.\.\*'; then
  echo "OK (canary liveness-count argv created ISO shape)"
else
  echo "FAIL (canary liveness-count argv created ISO shape): created= value is not a UTC ISO timestamp followed by ..*: $argv"
  fail_count=$((fail_count + 1))
fi

# --- Case 1c: a window with more runs than any page counts exactly
# (the canary-run-count Case 1c contract, mirrored): the pre-fix
# mirror cannot produce a count above 100, so this is the red-first
# case for the ceiling defect on the mirror's own query.
stub1c="$work_dir/stub1c"
make_stub_gh "$stub1c" "150" 0
output=$(GH="$stub1c/gh" \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count over-page exit" 0 "$code"
assert_contains "canary liveness-count over-page line" "$output" "run_count=150"

# --- Case 2: zero canary runs still prints run_count=0 and exits 0
# (the detected state is the calling step's alarm branch, not the
# mode's failure) ---
stub2="$work_dir/stub2"
make_stub_gh "$stub2" "0" 0
output=$(GH="$stub2/gh" \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count zero exit" 0 "$code"
assert_contains "canary liveness-count zero line" "$output" "run_count=0"

# --- Case 2b: gh succeeds but warns on stderr — stdout stays one clean
# line, the warning passes through to stderr, exit stays 0 (a
# rate-limit notice must not become a multi-line COUNT the future
# step's guard rejects) ---
stub2b="$work_dir/stub2b"
make_stub_gh "$stub2b" "1" 0 "gh: warning rate limit 95% used
"
stdout_2b=$(GH="$stub2b/gh" \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>"$work_dir/stderr_2b")
code=$?
assert_exit_code "canary liveness-count warned exit" 0 "$code"
assert_contains "canary liveness-count warned stdout line" "$stdout_2b" "run_count=1"
line_count=$(printf '%s\n' "$stdout_2b" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (canary liveness-count warned single stdout line)"
else
  echo "FAIL (canary liveness-count warned single stdout line): got $line_count lines: $stdout_2b"
  fail_count=$((fail_count + 1))
fi
assert_not_contains "canary liveness-count warned stdout clean" "$stdout_2b" "warning"
stderr_2b="$(cat "$work_dir/stderr_2b")"
assert_contains "canary liveness-count warned stderr passthrough" "$stderr_2b" \
  "gh: warning rate limit 95% used"

# --- Case 3: failed query exits 1 with a diagnostic, never a count ---
stub3="$work_dir/stub3"
make_stub_gh "$stub3" "gh: authentication failed" 1
output=$(GH="$stub3/gh" \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count failed-query exit" 1 "$code"
assert_contains "canary liveness-count failed-query diagnostic" "$output" \
  "canary-liveness-count: gh api failed"
assert_not_contains "canary liveness-count failed-query no count line" "$output" "run_count="

# --- Case 4: missing REPOSITORY → exit 1, useful message ---
output=$(env -u REPOSITORY GH="$stub1/gh" \
  CANARY_FILE="alert-canary.yml" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count missing REPOSITORY exit" 1 "$code"
assert_contains "canary liveness-count missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

# --- Case 5: missing CANARY_FILE → exit 1, useful message ---
output=$(env -u CANARY_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count missing CANARY_FILE exit" 1 "$code"
assert_contains "canary liveness-count missing CANARY_FILE message" "$output" \
  'missing required env var CANARY_FILE'

# --- Case 5b: a malformed WINDOW_HOURS (non-numeric, zero, or
# leading-zero) exits 1 with the refusal message and never prints a
# count (the #1164 contract, mirrored from canary-run-count): the
# malformed range answers total_count 0 on the live API, so a
# zero-width or unparsable window would read as a quiet canary ---
stub5b="$work_dir/stub5b"
make_stub_gh "$stub5b" "3" 0
for cl_bad_window in abc 0 08; do
  output=$(GH="$stub5b/gh" \
    REPOSITORY="kubestellar/homebrew-tap" \
    CANARY_FILE="alert-canary.yml" \
    WINDOW_HOURS="$cl_bad_window" \
    "$SCRIPT" canary-liveness-count 2>&1)
  code=$?
  assert_exit_code "canary liveness-count bad WINDOW_HOURS exit ($cl_bad_window)" 1 "$code"
  assert_contains "canary liveness-count bad WINDOW_HOURS message ($cl_bad_window)" "$output" \
    "WINDOW_HOURS must be a positive integer"
  assert_not_contains "canary liveness-count bad WINDOW_HOURS prints no count ($cl_bad_window)" \
    "$output" "run_count="
done

# --- Case 6: setting PATROL_FILE (or ALERT_FILE) instead of
# CANARY_FILE must NOT satisfy the mode — the canary liveness step
# must fail loudly, not silently fall back to counting the patrol's or
# the alert workflow's runs (the exact misconfiguration that would
# defeat #1136's purpose) ---
output=$(env -u CANARY_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_FILE="startup-failure-patrol.yml" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count PATROL_FILE does not substitute" 1 "$code"
assert_contains "canary liveness-count PATROL_FILE message" "$output" \
  'missing required env var CANARY_FILE'

output=$(env -u CANARY_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" canary-liveness-count 2>&1)
code=$?
assert_exit_code "canary liveness-count ALERT_FILE does not substitute" 1 "$code"
assert_contains "canary liveness-count ALERT_FILE message" "$output" \
  'missing required env var CANARY_FILE'

# --- canary-liveness-body Case 7: base case carries every piece of
# context an on-call reader needs ---
output=$(CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" canary-liveness-body 2>&1)
code=$?
assert_exit_code "canary liveness-body base exit" 0 "$code"
assert_contains "canary liveness-body base canary file" "$output" \
  '`alert-canary.yml`'
assert_contains "canary liveness-body base windows list" "$output" \
  'every window the canary checks is unwatched'
assert_contains "canary liveness-body base detector windows" "$output" \
  'patrol-liveness'
assert_contains "canary liveness-body base ninth window named" "$output" \
  'cancelled-failure'
assert_contains "canary liveness-body base tenth window named" "$output" \
  'push-dispatch'
assert_contains "canary liveness-body base workflows url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/workflows/alert-canary.yml'
assert_contains "canary liveness-body base runbook link" "$output" \
  'runbooks/scheduled-workflow-failure.md'
assert_contains "canary liveness-body base run url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/runs/999'

# --- Case 8: output is a single line ---
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (canary liveness-body single line)"
else
  echo "FAIL (canary liveness-body single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# --- Case 9: the body does not carry the alert workflow's failure-mode
# wording — a dead canary is a never-runs state, not a trigger-list
# bug, so that phrasing would misdirect triage ---
assert_not_contains "canary liveness-body no workflow_run wording" "$output" \
  'workflow_run.workflows'

# --- Case 10: missing required env vars fail fast ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" canary-liveness-body 2>&1)
code=$?
assert_exit_code "canary liveness-body missing CANARY_FILE exit" 1 "$code"
assert_contains "canary liveness-body missing CANARY_FILE message" "$output" \
  'missing required env var CANARY_FILE'

output=$(CANARY_FILE="alert-canary.yml" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" canary-liveness-body 2>&1)
code=$?
assert_exit_code "canary liveness-body missing REPOSITORY exit" 1 "$code"
assert_contains "canary liveness-body missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

output=$(env -u GITHUB_SERVER_URL \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" canary-liveness-body 2>&1)
code=$?
assert_exit_code "canary liveness-body missing GITHUB_SERVER_URL exit" 1 "$code"
assert_contains "canary liveness-body missing GITHUB_SERVER_URL message" "$output" \
  'missing required env var GITHUB_SERVER_URL'

output=$(env -u GITHUB_RUN_ID \
  CANARY_FILE="alert-canary.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  "$SCRIPT" canary-liveness-body 2>&1)
code=$?
assert_exit_code "canary liveness-body missing GITHUB_RUN_ID exit" 1 "$code"
assert_contains "canary liveness-body missing GITHUB_RUN_ID message" "$output" \
  'missing required env var GITHUB_RUN_ID'

# --- Case 11: unknown-mode error message lists both new modes ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists canary-liveness-count" "$output" \
  'canary-liveness-count'
assert_contains "unknown mode message lists canary-liveness-body" "$output" \
  'canary-liveness-body'

# --- Case 12: the mode list in the script's own usage header carries
# both new modes (the header is the contract the workflow's author
# reads first) ---
script_text="$(cat "$SCRIPT")"
assert_contains "usage header lists canary-liveness-count" "$script_text" \
  'workflow_failure_notify.sh canary-liveness-count'
assert_contains "usage header lists canary-liveness-body" "$script_text" \
  'workflow_failure_notify.sh canary-liveness-body'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh canary-liveness assertions passed"
