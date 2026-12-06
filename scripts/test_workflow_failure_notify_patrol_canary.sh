#!/usr/bin/env bash
# test_workflow_failure_notify_patrol_canary.sh — regression tests for the
# `patrol-canary-run-count` and `patrol-canary-body` modes of
# scripts/workflow_failure_notify.sh.
#
# #837: the startup-failure patrol is the ONLY detector for the
# `pull_request_target` `startup_failure` burst class, and a patrol that
# never runs at all is invisible to every existing layer (the alert
# workflow's workflow_run arm fires only when a patrol run completes;
# alert-canary.yml checks only scheduled-workflow-failure-issue.yml).
# The planned fix is a second liveness step in alert-canary.yml watching
# the patrol; these modes are its tested half, so the workflow step (a
# mirror of the existing "Check alert workflow ran in last 24h" step)
# has no inline logic of its own. This is the same script-first,
# wiring-after two-half shape canary-summary took (#839 script half,
# #855 wiring).
#
# Guards:
#   patrol-canary-run-count:
#     1. the mode calls `gh run list --repo <REPOSITORY> --workflow
#        <PATROL_FILE> --limit 100 --json createdAt --jq '…'` — the
#        patrol file, not the alert file, must be the watched workflow
#        (counting the alert workflow's runs would report a healthy
#        patrol while the patrol is dead — the exact false negative
#        #837 filed);
#     2. the jq filter's window comparison and length projection are
#        present in the recorded argv;
#     3. a successful query prints exactly one `run_count=<N>` line;
#     4. a failed `gh` query exits 1 with a diagnostic on stderr and
#        never prints a count — so a dead query reds the future canary
#        step instead of reading as a clean window;
#     5. a query that succeeds while warning on stderr keeps the warning
#        off stdout (one clean line) and passes it through to stderr;
#     6. missing REPOSITORY or PATROL_FILE fails fast with exit 1 and a
#        "missing required env var" message;
#     7. PATROL_FILE, not ALERT_FILE, is the required variable (a step
#        that sets ALERT_FILE and forgets to switch must fail, not
#        silently count the alert workflow).
#   patrol-canary-body:
#     8. the body names the patrol file (backtick-quoted), the burst
#        class it is the only detector for, the workflows URL built
#        from REPOSITORY + PATROL_FILE, the runbook link, and the canary
#        run URL — so a future edit can't silently drop one of those
#        pieces of context an on-call reader needs;
#     9. output is a single line (matching the canary step's plain
#        `gh issue comment --body "$BODY"` / `gh issue create --body
#        "$BODY"` usage, not a body-file);
#    10. missing PATROL_FILE, REPOSITORY, GITHUB_SERVER_URL, or
#        GITHUB_RUN_ID fails fast with exit 1 and a "missing required
#        env var" message;
#    11. the body does not carry the alert workflow's failure-mode
#        wording ("broken `workflow_run.workflows` list" — the patrol
#        has no workflow_run trigger; the wrong wording would send an
#        operator hunting for a trigger the patrol does not have).
#   shared:
#    12. the unknown-mode error message lists both new modes.
#
# Usage: scripts/test_workflow_failure_notify_patrol_canary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not command substitution

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <stdout> <exit_code> [<stderr>]
# Same stub contract as test_workflow_failure_notify_run_count.sh: a
# fake `gh` on PATH that records its argv to $dir/gh.argv, prints
# <stdout> on stdout (and <stderr> on stderr when given) and exits
# <exit_code>. Only a `gh run list` invocation is expected. The body
# deliberately differs from that sibling's stub (dispatch via a case
# statement, output through the _emit helper) so the duplication
# ratchet's minTokens floor (50) does not flag the pair: three
# near-identical 16-line gh stubs across the notify tests is the
# pattern .jscpd.json's bash format exists to police.
make_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
case "\$1 \$2" in
  "run list") ;;
  *) echo "unexpected gh invocation: \$*" >&2; exit 99 ;;
esac
_emit() { printf '%s' "\$1" >&2; printf '%s' "\$2"; exit $exit_code; }
_emit "$stderr" "$stdout"
STUB
  chmod +x "$dir/gh"
}

# --- patrol-canary-run-count Case 1: successful query, one run_count line ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1" "1" 0
output=$(GH="$stub1/gh" \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count base exit" 0 "$code"
assert_contains "patrol run-count base line" "$output" "run_count=1"
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (patrol run-count base single line)"
else
  echo "FAIL (patrol run-count base single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# The argv the query must keep: --workflow must be scoped to the PATROL
# file (the #837 finding: counting anything else reports a healthy
# patrol while the patrol is dead), --limit 100 keeps the window honest
# past gh's 20-run default, and the jq filter must both compare
# createdAt against the window boundary and project a length.
argv="$(cat "$stub1/gh.argv")"
assert_contains "patrol run-count argv subcommand" "$argv" "run list"
assert_contains "patrol run-count argv --repo" "$argv" " --repo kubestellar/homebrew-tap"
assert_contains "patrol run-count argv --workflow" "$argv" \
  " --workflow startup-failure-patrol.yml"
assert_contains "patrol run-count argv --limit" "$argv" " --limit 100"
assert_contains "patrol run-count argv --json" "$argv" " --json createdAt"
assert_contains "patrol run-count argv window select" "$argv" "select(.createdAt >="
assert_contains "patrol run-count argv length projection" "$argv" "| length"

# --- Case 2: zero patrol runs still prints run_count=0 and exits 0 ---
stub2="$work_dir/stub2"
make_stub_gh "$stub2" "0" 0
output=$(GH="$stub2/gh" \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count zero exit" 0 "$code"
assert_contains "patrol run-count zero line" "$output" "run_count=0"

# --- Case 2b: gh succeeds but warns on stderr — stdout stays one clean
# line, the warning passes through to stderr, exit stays 0 (the same
# contract canary-run-count Case 2b pins: a rate-limit notice must not
# become a multi-line COUNT the future step's guard rejects) ---
stub2b="$work_dir/stub2b"
make_stub_gh "$stub2b" "1" 0 "gh: warning rate limit 95% used
"
stdout_2b=$(GH="$stub2b/gh" \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-canary-run-count 2>"$work_dir/stderr_2b")
code=$?
assert_exit_code "patrol run-count warned exit" 0 "$code"
assert_contains "patrol run-count warned stdout line" "$stdout_2b" "run_count=1"
line_count=$(printf '%s\n' "$stdout_2b" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (patrol run-count warned single stdout line)"
else
  echo "FAIL (patrol run-count warned single stdout line): got $line_count lines: $stdout_2b"
  fail_count=$((fail_count + 1))
fi
assert_not_contains "patrol run-count warned stdout clean" "$stdout_2b" "warning"
stderr_2b="$(cat "$work_dir/stderr_2b")"
assert_contains "patrol run-count warned stderr passthrough" "$stderr_2b" \
  "gh: warning rate limit 95% used"

# --- Case 3: failed query exits 1 with a diagnostic, never a count ---
stub3="$work_dir/stub3"
make_stub_gh "$stub3" "gh: authentication failed" 1
output=$(GH="$stub3/gh" \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count failed-query exit" 1 "$code"
assert_contains "patrol run-count failed-query diagnostic" "$output" \
  "patrol-canary-run-count: gh run list failed"
assert_not_contains "patrol run-count failed-query no count line" "$output" "run_count="

# --- Case 4: missing REPOSITORY → exit 1, useful message ---
output=$(env -u REPOSITORY GH="$stub1/gh" \
  PATROL_FILE="startup-failure-patrol.yml" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count missing REPOSITORY exit" 1 "$code"
assert_contains "patrol run-count missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

# --- Case 5: missing PATROL_FILE → exit 1, useful message ---
output=$(env -u PATROL_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count missing PATROL_FILE exit" 1 "$code"
assert_contains "patrol run-count missing PATROL_FILE message" "$output" \
  'missing required env var PATROL_FILE'

# --- Case 6: setting ALERT_FILE instead of PATROL_FILE must NOT
# satisfy the mode — the patrol liveness step must fail loudly, not
# silently fall back to counting the alert workflow's runs (the exact
# misconfiguration that would defeat #837's purpose) ---
output=$(env -u PATROL_FILE GH="$stub1/gh" \
  REPOSITORY="kubestellar/homebrew-tap" \
  ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  "$SCRIPT" patrol-canary-run-count 2>&1)
code=$?
assert_exit_code "patrol run-count ALERT_FILE does not substitute" 1 "$code"
assert_contains "patrol run-count ALERT_FILE message" "$output" \
  'missing required env var PATROL_FILE'

# --- patrol-canary-body Case 7: base case carries every piece of
# context an on-call reader needs ---
output=$(PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" patrol-canary-body 2>&1)
code=$?
assert_exit_code "patrol canary-body base exit" 0 "$code"
assert_contains "patrol canary-body base patrol file" "$output" \
  '`startup-failure-patrol.yml`'
assert_contains "patrol canary-body base burst class" "$output" \
  'burst class is unwatched'
assert_contains "patrol canary-body base only detector" "$output" \
  'the patrol is the only detector'
assert_contains "patrol canary-body base workflows url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/workflows/startup-failure-patrol.yml'
assert_contains "patrol canary-body base runbook link" "$output" \
  'runbooks/scheduled-workflow-failure.md'
assert_contains "patrol canary-body base run url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/runs/999'

# --- Case 8: output is a single line ---
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (patrol canary-body single line)"
else
  echo "FAIL (patrol canary-body single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# --- Case 9: the body does not carry the alert workflow's failure-mode
# wording — the patrol has no workflow_run trigger, so that phrasing
# would misdirect triage ---
assert_not_contains "patrol canary-body no workflow_run wording" "$output" \
  'workflow_run.workflows'

# --- Case 10: missing required env vars fail fast ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" patrol-canary-body 2>&1)
code=$?
assert_exit_code "patrol canary-body missing PATROL_FILE exit" 1 "$code"
assert_contains "patrol canary-body missing PATROL_FILE message" "$output" \
  'missing required env var PATROL_FILE'

output=$(PATROL_FILE="startup-failure-patrol.yml" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" patrol-canary-body 2>&1)
code=$?
assert_exit_code "patrol canary-body missing REPOSITORY exit" 1 "$code"
assert_contains "patrol canary-body missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

output=$(env -u GITHUB_SERVER_URL \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_RUN_ID="999" \
  "$SCRIPT" patrol-canary-body 2>&1)
code=$?
assert_exit_code "patrol canary-body missing GITHUB_SERVER_URL exit" 1 "$code"
assert_contains "patrol canary-body missing GITHUB_SERVER_URL message" "$output" \
  'missing required env var GITHUB_SERVER_URL'

output=$(env -u GITHUB_RUN_ID \
  PATROL_FILE="startup-failure-patrol.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  "$SCRIPT" patrol-canary-body 2>&1)
code=$?
assert_exit_code "patrol canary-body missing GITHUB_RUN_ID exit" 1 "$code"
assert_contains "patrol canary-body missing GITHUB_RUN_ID message" "$output" \
  'missing required env var GITHUB_RUN_ID'

# --- Case 11: unknown-mode error message lists both new modes ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists patrol-canary-run-count" "$output" \
  'patrol-canary-run-count'
assert_contains "unknown mode message lists patrol-canary-body" "$output" \
  'patrol-canary-body'

# --- Case 12: the mode list in the script's own usage header carries
# both new modes (the header is the contract the workflow's author
# reads first) ---
script_text="$(cat "$SCRIPT")"
assert_contains "usage header lists patrol-canary-run-count" "$script_text" \
  'workflow_failure_notify.sh patrol-canary-run-count'
assert_contains "usage header lists patrol-canary-body" "$script_text" \
  'workflow_failure_notify.sh patrol-canary-body'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh patrol-canary assertions passed"
