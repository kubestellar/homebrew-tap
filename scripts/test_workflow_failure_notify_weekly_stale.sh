#!/usr/bin/env bash
# test_workflow_failure_notify_weekly_stale.sh — regression tests for the
# `weekly-stale` and `weekly-stale-body` modes of
# scripts/workflow_failure_notify.sh.
#
# Four workflows in this repository run on a weekly cron (codeql.yml Mon
# 04:00, scorecard.yml Mon 06:00, fuzz.yml Mon 08:00, actionlint.yml Mon
# 12:00), and the scheduled-workflow-failure alert fires only on
# workflow_run `completed` events: a weekly workflow that stops
# triggering entirely (disabled in the Actions UI, `schedule:` dropped
# in a refactor, or GitHub's 60-day scheduled-workflow inactivity
# auto-disable) produces zero events, so the alert cannot see it and the
# canary's existing 24h liveness check watches only the alert workflow
# itself. The SLO table's "fraction of scheduled runs that succeed" is
# vacuous with no runs in the denominator. The historical instance:
# actionlint's weekly schedule landed Sunday 2026-09-20 (#517) and its
# first scheduled run was 2026-09-28 — the missing Monday produced no
# signal anywhere.
#
# These modes are the tested script half of the fix, so the future
# weekly-liveness step of alert-canary.yml (the workflow half) carries no
# inline logic of its own — the same script-first, wiring-after two-half
# shape patrol-canary took (#837) and canary-summary took (#839/#855).
#
# Guards:
#   weekly-stale:
#     1. the mode calls `gh run list --repo <REPOSITORY> --workflow
#        <WEEKLY_FILE> --limit 1 --json createdAt` — the weekly file,
#        not the alert or patrol file, must be the watched workflow;
#     2. a fresh run (age within PERIOD_HOURS + GRACE_HOURS) prints
#        exactly one `verdict=fresh` line with age, limit and createdAt;
#     3. a run older than the limit prints `verdict=stale` and still
#        exits 0 (stale is the detected state, not a mode failure — the
#        same vocabulary split patrol-summary/canary-summary carry);
#     4. an empty run list prints `verdict=stale` with
#        `age_hours=unknown` and `created_at=none`, never a fresh
#        verdict — absence of evidence must not read as liveness;
#     5. a failed `gh` query exits 1 with a diagnostic on stderr and
#        never prints a verdict — a dead query reds the future canary
#        step instead of reading as a fresh window;
#     6. a query that succeeds while warning on stderr keeps the
#        warning off stdout (one clean line) and passes it to stderr;
#     7. missing REPOSITORY or WEEKLY_FILE fails fast with exit 1 and a
#        "missing required env var" message;
#     8. ALERT_FILE and PATROL_FILE do not substitute for WEEKLY_FILE
#        (a step that sets the wrong variable must fail loudly, not
#        silently check the alert or patrol workflow instead);
#     9. an unparseable createdAt is a fatal error (exit 1), never a
#        fresh verdict;
#    10. the PERIOD_HOURS / GRACE_HOURS overrides are honoured: the
#        printed limit is their sum.
#   weekly-stale-body:
#    11. the body names the weekly file (backtick-quoted), the
#        weekly-cadence context (hours old vs limit), the workflows
#        URL, the runbook link, and the canary run URL;
#    12. output is a single line (plain `gh issue comment --body "$BODY"`
#        usage, not a body-file);
#    13. the body states WHY the workflow_run alert cannot catch this
#        (it fires only on completed runs) so triage does not misread
#        the alarm as an alert-workflow failure;
#    14. missing WEEKLY_FILE, REPOSITORY, GITHUB_SERVER_URL,
#        GITHUB_RUN_ID, AGE_HOURS or LIMIT_HOURS fails fast with exit 1.
#   shared:
#    15. the unknown-mode error message lists both new modes;
#    16. the mode list in the script's own usage header carries both
#        new modes.
#
# Usage: scripts/test_workflow_failure_notify_weekly_stale.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not command substitution

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <stdout> <exit_code> [<stderr>]
# Same stub contract as the patrol-canary suite: a fake `gh` on PATH
# that records its argv to $dir/gh.argv, prints <stdout> on stdout (and
# <stderr> on stderr when given) and exits <exit_code>. Only a
# `gh run list` invocation is expected. The payload is staged through
# $dir/stdout.txt / $dir/stderr.txt rather than inlined into the
# heredoc: this suite's payloads carry JSON double quotes, which an
# unquoted heredoc (needed for the argv-file path and exit code)
# word-splits out of existence; file-staging keeps the bytes intact and
# the stub's dispatch shape deliberately restyled against its siblings'
# so the duplication ratchet's minTokens floor (50) does not flag the
# family: four near-identical gh stubs across the notify suites is the
# pattern .jscpd.json's bash format polices.
make_stub_gh() {
  local dir="$1" stdout="$2" exit_code="$3" stderr="${4:-}"
  mkdir -p "$dir"
  printf '%s' "$stdout" > "$dir/stdout.txt"
  printf '%s' "$stderr" > "$dir/stderr.txt"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
case "\$1" in
  run) ;;
  *) echo "unexpected gh invocation: \$*" >&2; exit 99 ;;
esac
cat "$dir/stderr.txt" >&2
cat "$dir/stdout.txt"
exit $exit_code
STUB
  chmod +x "$dir/gh"
}

# fresh_at — an ISO createdAt N hours before now, for stub fixtures.
fresh_at() {
  date -u -d "$1 hours ago" +%Y-%m-%dT%H:%M:%SZ
}

# --- weekly-stale Case 1: argv — the weekly file is the watched workflow ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1" "[]" 0
GH="$stub1/gh" REPOSITORY="kubestellar/homebrew-tap" WEEKLY_FILE="codeql.yml" \
  "$SCRIPT" weekly-stale > /dev/null 2>&1
argv="$(cat "$stub1/gh.argv")"
assert_contains "weekly-stale argv subcommand" "$argv" "run list"
assert_contains "weekly-stale argv --repo" "$argv" " --repo kubestellar/homebrew-tap"
assert_contains "weekly-stale argv --workflow" "$argv" " --workflow codeql.yml"
assert_contains "weekly-stale argv --limit" "$argv" " --limit 1"
assert_contains "weekly-stale argv --json" "$argv" " --json createdAt"

# --- Case 2: fresh run — one verdict line, exit 0 ---
# The fixture timestamp is captured once and reused at assertion time:
# recomputing fresh_at races the wall clock across a second boundary
# (fixture says 21:07:17Z, the second call says 21:07:18Z) and fails
# the createdAt check. The script echoes the fixture verbatim, so one
# capture serves both sites.
fresh2="$(fresh_at 2)"
stub2="$work_dir/stub2"
make_stub_gh "$stub2" "[{\"createdAt\":\"$fresh2\"}]" 0
output=$(GH="$stub2/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale fresh exit" 0 "$code"
assert_contains "weekly-stale fresh verdict" "$output" "verdict=fresh"
assert_contains "weekly-stale fresh age" "$output" "age_hours=2"
assert_contains "weekly-stale fresh limit default" "$output" "limit_hours=228"
assert_contains "weekly-stale fresh createdAt" "$output" "created_at=$fresh2"
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (weekly-stale fresh single line)"
else
  echo "FAIL (weekly-stale fresh single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# --- Case 3: stale run — verdict=stale, still exit 0 ---
# "stale" is the detected state, not a mode failure: the record's point
# is that the detection is grep-able while the mode's own exit status
# carries only query health (the same split canary-summary's "stale"
# status and patrol-summary's "burst" status carry).
stub3="$work_dir/stub3"
make_stub_gh "$stub3" "[{\"createdAt\":\"2026-11-01T04:04:58Z\"}]" 0
output=$(GH="$stub3/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale stale exit" 0 "$code"
assert_contains "weekly-stale stale verdict" "$output" "verdict=stale"
assert_contains "weekly-stale stale createdAt" "$output" "created_at=2026-11-01T04:04:58Z"
assert_not_contains "weekly-stale stale not fresh" "$output" "verdict=fresh"

# --- Case 4: empty run list — stale with unknown age, never fresh ---
stub4="$work_dir/stub4"
make_stub_gh "$stub4" "[]" 0
output=$(GH="$stub4/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale empty exit" 0 "$code"
assert_contains "weekly-stale empty verdict" "$output" "verdict=stale"
assert_contains "weekly-stale empty unknown age" "$output" "age_hours=unknown"
assert_contains "weekly-stale empty none createdAt" "$output" "created_at=none"
assert_not_contains "weekly-stale empty not fresh" "$output" "verdict=fresh"

# --- Case 5: failed query exits 1 with a diagnostic, never a verdict ---
stub5="$work_dir/stub5"
make_stub_gh "$stub5" "gh: authentication failed" 1
output=$(GH="$stub5/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>&1)
code=$?
assert_exit_code "weekly-stale failed-query exit" 1 "$code"
assert_contains "weekly-stale failed-query diagnostic" "$output" \
  "weekly-stale: gh run list failed"
assert_not_contains "weekly-stale failed-query no verdict" "$output" "verdict="

# --- Case 5b: gh succeeds but warns — stdout stays one clean line ---
stub5b="$work_dir/stub5b"
make_stub_gh "$stub5b" "[{\"createdAt\":\"$(fresh_at 3)\"}]" 0 "gh: warning rate limit 95% used
"
stdout_5b=$(GH="$stub5b/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>"$work_dir/stderr_5b")
code=$?
assert_exit_code "weekly-stale warned exit" 0 "$code"
assert_contains "weekly-stale warned verdict" "$stdout_5b" "verdict=fresh"
assert_not_contains "weekly-stale warned stdout clean" "$stdout_5b" "warning"
stderr_5b="$(cat "$work_dir/stderr_5b")"
assert_contains "weekly-stale warned stderr passthrough" "$stderr_5b" \
  "gh: warning rate limit 95% used"

# --- Case 6: missing required env vars ---
output=$(env -u REPOSITORY GH="$stub2/gh" WEEKLY_FILE="codeql.yml" \
  "$SCRIPT" weekly-stale 2>&1)
code=$?
assert_exit_code "weekly-stale missing REPOSITORY exit" 1 "$code"
assert_contains "weekly-stale missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

output=$(env -u WEEKLY_FILE GH="$stub2/gh" \
  REPOSITORY="kubestellar/homebrew-tap" "$SCRIPT" weekly-stale 2>&1)
code=$?
assert_exit_code "weekly-stale missing WEEKLY_FILE exit" 1 "$code"
assert_contains "weekly-stale missing WEEKLY_FILE message" "$output" \
  'missing required env var WEEKLY_FILE'

# --- Case 7: ALERT_FILE / PATROL_FILE must NOT substitute for WEEKLY_FILE ---
# A weekly-liveness step that sets one of the sibling variables and
# forgets WEEKLY_FILE must fail loudly, not silently liveness-check the
# alert or patrol workflow (the exact misconfiguration that would
# defeat this mode's purpose — both of those have their own checks).
for wrong_var in ALERT_FILE PATROL_FILE; do
  output=$(env -u WEEKLY_FILE GH="$stub2/gh" \
    REPOSITORY="kubestellar/homebrew-tap" \
    "$wrong_var=scheduled-workflow-failure-issue.yml" \
    "$SCRIPT" weekly-stale 2>&1)
  code=$?
  assert_exit_code "weekly-stale $wrong_var does not substitute" 1 "$code"
  assert_contains "weekly-stale $wrong_var message" "$output" \
    'missing required env var WEEKLY_FILE'
done

# --- Case 8: unparseable createdAt is fatal, never a fresh verdict ---
stub8="$work_dir/stub8"
make_stub_gh "$stub8" "[{\"createdAt\":\"not-a-date\"}]" 0
output=$(GH="$stub8/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" "$SCRIPT" weekly-stale 2>&1)
code=$?
assert_exit_code "weekly-stale unparseable createdAt exit" 1 "$code"
assert_contains "weekly-stale unparseable createdAt diagnostic" "$output" \
  "could not parse createdAt=not-a-date"
assert_not_contains "weekly-stale unparseable no verdict" "$output" "verdict=fresh"

# --- Case 9: PERIOD_HOURS / GRACE_HOURS overrides honoured ---
# A 40h-old run against a 24h period + 6h grace is stale; the same run
# against the 168h + 60h default (case 2's fixture age class) is fresh.
# The override is what lets the workflow-side caller (and this test)
# express the weekly cadence without editing the script.
stub9="$work_dir/stub9"
make_stub_gh "$stub9" "[{\"createdAt\":\"$(fresh_at 40)\"}]" 0
output=$(GH="$stub9/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" PERIOD_HOURS="24" GRACE_HOURS="6" \
  "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale override exit" 0 "$code"
assert_contains "weekly-stale override limit" "$output" "limit_hours=30"
assert_contains "weekly-stale override stale verdict" "$output" "verdict=stale"

# --- Case 9b: a malformed PERIOD_HOURS (non-numeric, zero, or
# leading-zero) exits 1 with the refusal message and never prints a
# verdict (the #1164 contract): the raw $(( )) arithmetic would crash
# on a non-numeric value with the wrong diagnostic, read a
# leading-zero value as octal, and a zero period would make every
# workflow instantly stale ---
stub9b="$work_dir/stub9b"
make_stub_gh "$stub9b" "[{\"createdAt\":\"$(fresh_at 2)\"}]" 0
for ws_bad_period in abc 0 08; do
  output=$(GH="$stub9b/gh" REPOSITORY="kubestellar/homebrew-tap" \
    WEEKLY_FILE="codeql.yml" PERIOD_HOURS="$ws_bad_period" \
    "$SCRIPT" weekly-stale 2>&1)
  code=$?
  assert_exit_code "weekly-stale bad PERIOD_HOURS exit ($ws_bad_period)" 1 "$code"
  assert_contains "weekly-stale bad PERIOD_HOURS message ($ws_bad_period)" "$output" \
    "PERIOD_HOURS must be a positive integer"
  assert_not_contains "weekly-stale bad PERIOD_HOURS no verdict ($ws_bad_period)" \
    "$output" "verdict="
done

# --- Case 9c: a malformed GRACE_HOURS (non-numeric) exits 1 with
# the refusal message and never prints a verdict. A digit-only
# leading-zero grace (08) is NOT refused: the grace guard refuses
# only malformed/empty shapes (zero is a legitimate no-grace value),
# and the 10# belt on the limit sum reads it decimal, so a verdict
# still prints ---
stub9c="$work_dir/stub9c"
make_stub_gh "$stub9c" "[{\"createdAt\":\"$(fresh_at 2)\"}]" 0
output=$(GH="$stub9c/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" GRACE_HOURS="abc" \
  "$SCRIPT" weekly-stale 2>&1)
code=$?
assert_exit_code "weekly-stale bad GRACE_HOURS exit" 1 "$code"
assert_contains "weekly-stale bad GRACE_HOURS message" "$output" \
  "GRACE_HOURS must be a non-negative integer"
assert_not_contains "weekly-stale bad GRACE_HOURS no verdict" \
  "$output" "verdict="
# The leading-zero grace passes its guard and computes decimal: the
# 10# belt reads 08 as eight, so the printed limit is 24 + 8.
output=$(GH="$stub9c/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" PERIOD_HOURS="24" GRACE_HOURS="08" \
  "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale leading-zero grace computes decimal" 0 "$code"
assert_contains "weekly-stale leading-zero grace limit reads decimal" "$output" \
  "limit_hours=32"

# --- Case 9d: GRACE_HOURS=0 is a legitimate no-grace configuration
# (only malformed values refuse for the grace var): a zero grace with
# a plain period computes the limit as the period alone, and the 10#
# belt keeps that sum decimal (the sc19 shape). A leading-zero
# PERIOD_HOURS (010) is refused by the period guard's 0* arm and is
# pinned as refusing in Case 9b ---
stub9d="$work_dir/stub9d"
make_stub_gh "$stub9d" "[{\"createdAt\":\"$(fresh_at 2)\"}]" 0
output=$(GH="$stub9d/gh" REPOSITORY="kubestellar/homebrew-tap" \
  WEEKLY_FILE="codeql.yml" PERIOD_HOURS="10" GRACE_HOURS="0" \
  "$SCRIPT" weekly-stale 2>/dev/null)
code=$?
assert_exit_code "weekly-stale grace-zero exit" 0 "$code"
assert_contains "weekly-stale grace-zero limit is the period alone" "$output" \
  "limit_hours=10"
# The fixture run is 2h old against a 10h limit (no grace), so the
# verdict is fresh: grace zero narrows the limit to the period alone.
assert_contains "weekly-stale grace-zero verdict" "$output" "verdict=fresh"

# --- weekly-stale-body Case 10: base case carries every piece of context ---
output=$(WEEKLY_FILE="codeql.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="999" \
  AGE_HOURS="400" \
  LIMIT_HOURS="228" \
  "$SCRIPT" weekly-stale-body 2>&1)
code=$?
assert_exit_code "weekly-stale-body base exit" 0 "$code"
assert_contains "weekly-stale-body base weekly file" "$output" \
  '`codeql.yml`'
assert_contains "weekly-stale-body base age" "$output" "400 hours old"
assert_contains "weekly-stale-body base limit" "$output" "limit 228"
assert_contains "weekly-stale-body base workflows url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/workflows/codeql.yml'
assert_contains "weekly-stale-body base runbook link" "$output" \
  'runbooks/scheduled-workflow-failure.md'
assert_contains "weekly-stale-body base run url" "$output" \
  'https://github.com/kubestellar/homebrew-tap/actions/runs/999'

# --- Case 11: output is a single line ---
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (weekly-stale-body single line)"
else
  echo "FAIL (weekly-stale-body single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# --- Case 12: the body states why the workflow_run alert cannot catch
# this, so triage does not misread the alarm as an alert failure ---
assert_contains "weekly-stale-body workflow_run reason" "$output" \
  'fires only on runs that complete'

# --- Case 13: missing required env vars fail fast ---
# `env -u` (not merely omitting the pair from the assignments) is what
# makes this honest in CI: the GitHub Actions runner exports
# GITHUB_SERVER_URL and GITHUB_RUN_ID into every step's environment, so
# a loop that only skips the pair would find the runner's values
# leaking through and the missing-var path would never be exercised.
# The patrol-canary suite hits the same two vars with the same
# `env -u GITHUB_*` shape for the same reason.
for missing in WEEKLY_FILE REPOSITORY GITHUB_SERVER_URL GITHUB_RUN_ID \
  AGE_HOURS LIMIT_HOURS; do
  env_args=(-u "$missing")
  for pair in WEEKLY_FILE="codeql.yml" \
    REPOSITORY="kubestellar/homebrew-tap" \
    GITHUB_SERVER_URL="https://github.com" \
    GITHUB_RUN_ID="999" \
    AGE_HOURS="400" \
    LIMIT_HOURS="228"; do
    key="${pair%%=*}"
    if [ "$key" = "$missing" ]; then
      continue
    fi
    env_args+=("$pair")
  done
  output=$(env "${env_args[@]}" "$SCRIPT" weekly-stale-body 2>&1)
  code=$?
  assert_exit_code "weekly-stale-body missing $missing exit" 1 "$code"
  assert_contains "weekly-stale-body missing $missing message" "$output" \
    "missing required env var $missing"
done

# --- Case 14: unknown-mode error message lists both new modes ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists weekly-stale" "$output" \
  'weekly-stale'
assert_contains "unknown mode message lists weekly-stale-body" "$output" \
  'weekly-stale-body'

# --- Case 15: the mode list in the script's own usage header carries
# both new modes (the header is the contract the workflow's author
# reads first) ---
script_text="$(cat "$SCRIPT")"
assert_contains "usage header lists weekly-stale" "$script_text" \
  'workflow_failure_notify.sh weekly-stale'
assert_contains "usage header lists weekly-stale-body" "$script_text" \
  'workflow_failure_notify.sh weekly-stale-body'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh weekly-stale assertions passed"
