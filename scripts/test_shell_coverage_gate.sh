#!/usr/bin/env bash
# test_shell_coverage_gate.sh — regression tests for
# scripts/shell_coverage_gate.sh.
#
# Guards the gate's contract without requiring kcov to be installed on
# the test host: kcov is stubbed with a fake shim that writes a
# controlled coverage.json into the output dir. That lets us drive the
# gate through its threshold/parse/exit-code paths deterministically —
# CI still exercises real kcov once the workflow step is wired.
#
# Coverage focus (each numbered case corresponds to a branch of
# shell_coverage_gate.sh):
#   1. --help (exit 0, usage printed)
#   2. unknown flag (exit 64)
#   3. --min without argument (exit 64)
#   4. --min with non-integer (exit 64)
#   5. --min > 100 (exit 64)
#   6. kcov missing on $PATH (exit 3)
#   7. tests dir missing (exit 64)
#   8. no discovered test_*.sh (exit 4) — via empty --tests-dir
#   9. kcov exits non-zero → fail-list surfaced (exit 1)
#  10. kcov produces no coverage.json → tooling regression (exit 5)
#  11. coverage below threshold (exit 2 + summary line)
#  12. coverage >= threshold (exit 0 + summary line)
#  13. SHELL_COVERAGE_MIN env override
#  14. floor rounding: 79.9% must fail an 80 threshold
#  18. equals-form flag parsing (--out=, --tests-dir=, --min=)
#  19. missing-argument arms for --out / --kcov / --tests-dir (exit 64)
#  20. SHELL_COVERAGE_OUT env override as the report-dir default
#  16. realistic kcov JSON (per-file "files" array, 0.00 first entry,
#      true aggregate last) must parse the aggregate, not the first
#      file's percent_covered (regression guard for #697 fallout,
#      where a `grep | head -n1` picked the wrong match and the gate
#      silently reported 0.00% on every run)
#  25-34. per-file floors and membership (the console-kb#4149 option-B
#      port): a merged report whose per-file percentages drop below the
#      floor table fails exit 2 with the file named even when the
#      aggregate passes; a table entry naming no script and a tree file
#      with no entry are both membership breaches; a file missing from
#      the report entirely reads as the dropped-from-denominator shape;
#      the checked-in table matches the real scripts tree; the missing
#      table file is a tooling regression (exit 5); --no-file-floors
#      restores aggregate-only behaviour; an aggregate breach with every
#      floor passing still exits 2 (the checks are independent); the
#      \.,txt exclusion rides both kcov argv shapes (case 24's \.,py pin,
#      the PR #1163 first-run regression).
#
# Usage: scripts/test_shell_coverage_gate.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
GATE="$REPO_ROOT/scripts/shell_coverage_gate.sh"

make_work_dir

# make_fake_kcov <path> <percent> [exit_code]
# Writes a shim at <path> that emulates kcov: on a normal run it creates
# <output_dir>/coverage.json with the given percent, records its own
# argument vector in <output_dir>/kcov-argv.txt, runs the target script
# the way real kcov would, and exits with the target's status (or the
# given exit_code, simulating a failing test run, when set). On --merge
# it writes into <merge_out>/coverage.json. The argv record and the
# "files" entry naming the target let case 17 assert HOW the child
# wrapper invoked kcov, which is what regressed in #780/#824.
make_fake_kcov() {
  local path="$1" percent="$2" exit_code="${3:-0}"
  mkdir -p "$(dirname "$path")"
  cat >"$path" <<EOF
#!/usr/bin/env bash
# Fake kcov used by test_shell_coverage_gate.sh.
set -u
if [ "\${1:-}" = "--merge" ]; then
  out_dir="\$2"
  mkdir -p "\$out_dir"
  printf '{"percent_covered":"%s"}\n' "$percent" > "\$out_dir/coverage.json"
  exit 0
fi
out_dir=""
target=""
for arg in "\$@"; do
  case "\$arg" in
    --include-path=*|--exclude-pattern=*) ;;
    -*) ;;
    *)
      if [ -z "\$out_dir" ]; then
        out_dir="\$arg"
      elif [ -z "\$target" ]; then
        target="\$arg"
      fi
      ;;
  esac
done
mkdir -p "\$out_dir"
printf '%s\\n' "\$*" > "\$out_dir/kcov-argv.txt"
printf '{"percent_covered":"%s","files":[{"file":"%s","percent_covered":"%s","covered_lines":"3","total_lines":"3"}]}\n' \
  "$percent" "\$target" "$percent" > "\$out_dir/coverage.json"
if [ "$exit_code" -ne 0 ]; then
  exit $exit_code
fi
"\$target"
exit \$?
EOF
  chmod +x "$path"
}

# make_fake_kcov_no_json — like make_fake_kcov but never writes any
# coverage.json (simulates a kcov version whose output layout changed).
make_fake_kcov_no_json() {
  local path="$1"
  mkdir -p "$(dirname "$path")"
  cat >"$path" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
  chmod +x "$path"
}

# make_tests_dir <dir> <count> — create <count> harmless test_*.sh
# scripts that just `exit 0`, plus a test_lib.sh scaffolding stub the
# discovery filter must skip.
make_tests_dir() {
  local dir="$1" count="$2" i
  mkdir -p "$dir"
  printf '#!/usr/bin/env bash\n:\n' >"$dir/test_lib.sh"
  chmod +x "$dir/test_lib.sh"
  for ((i = 1; i <= count; i++)); do
    printf '#!/usr/bin/env bash\nexit 0\n' >"$dir/test_case${i}.sh"
    chmod +x "$dir/test_case${i}.sh"
  done
}

# 1. --help exits 0 and prints usage-shaped output.
output=$("$GATE" --help 2>&1)
exit_code=$?
assert_exit_code "help-exit-0" 0 "$exit_code"
assert_contains "help-prints-usage" "$output" "Usage:"

# 2. Unknown flag → exit 64 with a diagnostic.
output=$("$GATE" --nope 2>&1)
exit_code=$?
assert_exit_code "unknown-flag-exit-64" 64 "$exit_code"
assert_contains "unknown-flag-diag" "$output" "unknown argument"

# 3. --min without its argument → exit 64.
output=$("$GATE" --min 2>&1)
exit_code=$?
assert_exit_code "min-no-arg-exit-64" 64 "$exit_code"

# 4. --min with a non-integer → exit 64.
output=$("$GATE" --min ninety 2>&1)
exit_code=$?
assert_exit_code "min-non-integer-exit-64" 64 "$exit_code"
assert_contains "min-non-integer-diag" "$output" "non-negative integer"

# 5. --min > 100 → exit 64.
output=$("$GATE" --min 101 2>&1)
exit_code=$?
assert_exit_code "min-over-100-exit-64" 64 "$exit_code"

# 6. kcov missing on $PATH → exit 3.
output=$(KCOV="$work_dir/does-not-exist-kcov" "$GATE" --min 0 2>&1)
exit_code=$?
assert_exit_code "kcov-missing-exit-3" 3 "$exit_code"
assert_contains "kcov-missing-diag" "$output" "kcov not found"

# 7. tests dir missing → exit 64.
make_fake_kcov "$work_dir/kcov" "90.00"
output=$(KCOV="$work_dir/kcov" "$GATE" --tests-dir "$work_dir/no-such-dir" --min 0 2>&1)
exit_code=$?
assert_exit_code "tests-dir-missing-exit-64" 64 "$exit_code"

# 8. Empty tests dir → exit 4 (empty-suite guard).
empty_tests="$work_dir/empty_tests"
mkdir -p "$empty_tests"
output=$(KCOV="$work_dir/kcov" "$GATE" --tests-dir "$empty_tests" --min 0 --out "$work_dir/out8" 2>&1)
exit_code=$?
assert_exit_code "empty-suite-exit-4" 4 "$exit_code"
assert_contains "empty-suite-diag" "$output" "no scripts/test_*.sh discovered"

# 9. Simulated failing test → exit 1 with fail-list surfaced.
make_fake_kcov "$work_dir/kcov_fail" "90.00" 1
tests9="$work_dir/tests9"
make_tests_dir "$tests9" 2
output=$(KCOV="$work_dir/kcov_fail" "$GATE" --tests-dir "$tests9" --min 0 --out "$work_dir/out9" 2>&1)
exit_code=$?
assert_exit_code "kcov-fail-exit-1" 1 "$exit_code"
assert_contains "kcov-fail-lists-name" "$output" "test_case1"

# 10. kcov emits nothing → exit 5.
make_fake_kcov_no_json "$work_dir/kcov_nojson"
tests10="$work_dir/tests10"
make_tests_dir "$tests10" 1
output=$(KCOV="$work_dir/kcov_nojson" "$GATE" --tests-dir "$tests10" --min 0 --out "$work_dir/out10" 2>&1)
exit_code=$?
assert_exit_code "no-json-exit-5" 5 "$exit_code"
assert_contains "no-json-diag" "$output" "no coverage.json"

# 11. Coverage below threshold → exit 2 with summary line.
make_fake_kcov "$work_dir/kcov_low" "42.00"
tests11="$work_dir/tests11"
make_tests_dir "$tests11" 1
output=$(KCOV="$work_dir/kcov_low" "$GATE" --tests-dir "$tests11" --min 80 --out "$work_dir/out11" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "below-threshold-exit-2" 2 "$exit_code"
assert_contains "below-threshold-summary" "$output" "SHELL_COVERAGE_SUMMARY:"
assert_contains "below-threshold-diag" "$output" "below threshold 80%"

# 12. Coverage at/above threshold → exit 0.
make_fake_kcov "$work_dir/kcov_ok" "88.50"
tests12="$work_dir/tests12"
make_tests_dir "$tests12" 3
output=$(KCOV="$work_dir/kcov_ok" "$GATE" --tests-dir "$tests12" --min 80 --out "$work_dir/out12" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "meets-threshold-exit-0" 0 "$exit_code"
assert_contains "meets-threshold-summary" "$output" "SHELL_COVERAGE_SUMMARY:"
assert_grep "meets-threshold-count" "$output" '"tests":3' "expected tests:3 in summary line. Got: $output"

# 13. SHELL_COVERAGE_MIN env override — 50 threshold via env, 42% coverage
#     should still fail (proves env is picked up as the default).
output=$(KCOV="$work_dir/kcov_low" SHELL_COVERAGE_MIN=50 "$GATE" --tests-dir "$tests11" --out "$work_dir/out13" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "env-min-exit-2" 2 "$exit_code"
assert_contains "env-min-diag" "$output" "below threshold 50%"

# 14. Floor rounding: 79.9% must fail an 80 threshold (guards the awk
#     floor cast against a subtle "round to 80" regression).
make_fake_kcov "$work_dir/kcov_edge" "79.90"
tests14="$work_dir/tests14"
make_tests_dir "$tests14" 1
output=$(KCOV="$work_dir/kcov_edge" "$GATE" --tests-dir "$tests14" --min 80 --out "$work_dir/out14" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "floor-79.9-exit-2" 2 "$exit_code"

# make_fake_kcov_realistic <path> <aggregate_percent> — like
# make_fake_kcov, but writes a coverage.json shaped like real kcov
# output: a "files" array (whose first entry is an uninstrumented file
# at 0.00%) followed by the true top-level "percent_covered" field.
# Only used on --merge, matching how shell_coverage_gate.sh reads the
# aggregate exclusively from the merged report.
make_fake_kcov_realistic() {
  local path="$1" aggregate="$2"
  mkdir -p "$(dirname "$path")"
  cat >"$path" <<EOF
#!/usr/bin/env bash
set -u
if [ "\${1:-}" = "--merge" ]; then
  out_dir="\$2"
  mkdir -p "\$out_dir"
  cat >"\$out_dir/coverage.json" <<JSON
{
  "files": [
    {"file": "/repo/scripts/untouched.sh", "percent_covered": "0.00", "covered_lines": "0", "total_lines": "10"},
    {"file": "/repo/scripts/touched.sh", "percent_covered": "100.00", "covered_lines": "5", "total_lines": "5"}
  ],
  "percent_covered": "$aggregate",
  "covered_lines": 5,
  "total_lines": 15
}
JSON
  exit 0
fi
out_dir=""
for arg in "\$@"; do
  case "\$arg" in
    --include-path=*|--exclude-pattern=*) ;;
    -*) ;;
    *)
      if [ -z "\$out_dir" ]; then
        out_dir="\$arg"
      fi
      ;;
  esac
done
mkdir -p "\$out_dir"
printf '{"percent_covered":"0.00"}\n' > "\$out_dir/coverage.json"
exit 0
EOF
  chmod +x "$path"
}

# 15. Same fake, threshold 79 → passes (79.9 floors to 79, which >= 79).
output=$(KCOV="$work_dir/kcov_edge" "$GATE" --tests-dir "$tests14" --min 79 --out "$work_dir/out15" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "floor-79.9-vs-79-exit-0" 0 "$exit_code"

# 16. Realistic kcov JSON: first "files" entry is 0.00%, true aggregate
#     (90.00) is the top-level field written last. The gate must report
#     90, not 0 — guards against the #697 fallout where `head -n1`
#     silently picked the first file's percent_covered instead of the
#     aggregate.
make_fake_kcov_realistic "$work_dir/kcov_realistic" "90.00"
tests16="$work_dir/tests16"
make_tests_dir "$tests16" 1
output=$(KCOV="$work_dir/kcov_realistic" "$GATE" --tests-dir "$tests16" --min 80 --out "$work_dir/out16" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "realistic-json-aggregate-exit-0" 0 "$exit_code"
assert_grep "realistic-json-aggregate-percent" "$output" '"percent_covered":"90.00"' \
  "expected aggregate 90.00 in summary, not the first file's 0.00. Got: $output"

# 17. Child-wrapper contract (#824): the wrapper exported as
#     SHELL_COVERAGE_BASH must give kcov the SCRIPT as its target, never
#     /bin/bash. kcov chooses its instrumentation mode from the target's
#     shebang; `kcov <out> /bin/bash <script>` treats bash as a compiled
#     ELF and records zero instrumented files, which is how the six
#     child-invoked scripts read 0% in every merged report since #780
#     landed (verified on run 47389678305: 72/72 child coverage.json
#     files had an empty "files" array). This test runs the gate over a
#     probe test that invokes the wrapper on a script with a shebang and
#     asserts the recorded kcov argv points at that script.
make_fake_kcov "$work_dir/kcov_logging" "90.00"
tests17="$work_dir/tests17"
mkdir -p "$tests17"
probe_prod="$tests17/prod_under_test.sh"
printf '#!/usr/bin/env bash\necho probe-ok\n' >"$probe_prod"
chmod +x "$probe_prod"
# shellcheck disable=SC2016  # ${SHELL_COVERAGE_BASH:-bash} must land literally in the generated probe script, not expand here
printf '#!/usr/bin/env bash\n"${SHELL_COVERAGE_BASH:-bash}" "%s"\n' "$probe_prod" \
  >"$tests17/test_wrapper_probe.sh"
chmod +x "$tests17/test_wrapper_probe.sh"
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests17" --min 0 --out "$work_dir/out17" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "wrapper-contract-gate-exit-0" 0 "$exit_code"
# The child outdir must exist, and its recorded kcov argv must target
# the probe script directly — if the wrapper had regressed to
# /bin/bash, the argv file would read "<outdir> /bin/bash <script>"
# and name /bin/bash as the instrumented file instead.
child_json="$(find "$work_dir/out17/children" -name coverage.json -print 2>/dev/null | head -n1)"
if [ -z "$child_json" ]; then
  fail "wrapper-child-json-written" "expected a coverage.json under out17/children/, found none"
else
  child_argv_file="$(dirname "$child_json")/kcov-argv.txt"
  if [ ! -f "$child_argv_file" ]; then
    fail "wrapper-child-argv-written" "expected kcov-argv.txt next to the child coverage.json at $child_argv_file"
  else
    assert_grep "wrapper-child-argv-targets-script" "$(cat "$child_argv_file")" "$probe_prod" \
      "expected the child kcov argv to target the probe script. Got: $(cat "$child_argv_file")"
    assert_not_contains "wrapper-child-argv-no-bin-bash" "$(cat "$child_argv_file")" "/bin/bash" \
      "expected no /bin/bash between the outdir and the script in the child kcov argv. Got: $(cat "$child_argv_file")"
  fi
  assert_grep "wrapper-child-json-names-target" "$(cat "$child_json")" "$probe_prod" \
    "expected the child coverage.json to name the probe script as instrumented. Got: $(cat "$child_json")"
fi

# 18. Equals-form flag parsing (--out=/ --tests-dir=/ --min=): each flag
#     has two spellings in the case parser, and only the space form is
#     exercised above. A regression that drops an equals arm would make
#     the documented `--out=...` invocation fail as an unknown argument
#     (exit 64) instead of writing the report where the caller asked.
output=$(KCOV="$work_dir/kcov_ok" "$GATE" "--tests-dir=$tests12" "--out=$work_dir/out18" "--min=80" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "equals-form-exit-0" 0 "$exit_code"
assert_grep "equals-form-count" "$output" '"tests":3' "expected --tests-dir= to be parsed the same as the space form. Got: $output"
assert_contains "equals-form-out-honored" "$output" "\"report\":\"$work_dir/out18/" \
  "expected the summary's report field under --out=$work_dir/out18. Got: $output"

# 19. Missing-argument arms for the space-form flags that carry a value:
#     --min is covered by case 3, but --out, --kcov and --tests-dir have
#     their own "requires an argument" guards that must exit 64 with the
#     flag's own diagnostic (not the generic unknown-argument one). The
#     needles are dash-free because assert_contains passes its needle to
#     `grep -qF`, where a leading -- is parsed as an option; the
#     flag-specific tails ("out requires a directory argument" vs
#     "requires a path argument") plus the not-unknown-argument checks
#     still pin each guard.
output=$("$GATE" --out 2>&1)
exit_code=$?
assert_exit_code "missing-arg-out-exit-64" 64 "$exit_code"
assert_contains "missing-arg-out-diag" "$output" "out requires a directory argument"
assert_not_contains "missing-arg-out-not-unknown" "$output" "unknown argument"
output=$("$GATE" --kcov 2>&1)
exit_code=$?
assert_exit_code "missing-arg-kcov-exit-64" 64 "$exit_code"
assert_contains "missing-arg-kcov-diag" "$output" "requires a path argument"
assert_not_contains "missing-arg-kcov-not-unknown" "$output" "unknown argument"
output=$("$GATE" --tests-dir 2>&1)
exit_code=$?
assert_exit_code "missing-arg-tests-dir-exit-64" 64 "$exit_code"
assert_contains "missing-arg-tests-dir-diag" "$output" "tests-dir requires a directory argument"
assert_not_contains "missing-arg-tests-dir-not-unknown" "$output" "unknown argument"

# 20. SHELL_COVERAGE_OUT env override is the default for the report dir
#     (the analogue of case 13's SHELL_COVERAGE_MIN): without this arm a
#     caller setting only the env var would get the default
#     coverage/shell under $REPO_ROOT instead of the requested dir.
env_out="$work_dir/out20"
output=$(KCOV="$work_dir/kcov_ok" SHELL_COVERAGE_OUT="$env_out" "$GATE" --tests-dir "$tests12" --min 80 --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "env-out-exit-0" 0 "$exit_code"
assert_contains "env-out-honored" "$output" "\"report\":\"$env_out/" \
  "expected the summary's report field under SHELL_COVERAGE_OUT=$env_out. Got: $output"

# 21. env -i + plain-bash child invocations must not silently vanish
#     from the merged report (#741/#824's env-sanitizing variant). A
#     test that runs its target as
#     `env -i PATH=... bash "$SCRIPT"` strips kcov's child
#     instrumentation (the wrapper in SHELL_COVERAGE_BASH is never
#     consulted and env -i clears whatever kcov propagates through the
#     environment), so whole suites read as measuring nothing of their
#     target while every case in them passes - exactly how
#     test_workflow_failure_notify_failed_jobs.sh (the whole
#     failed-jobs mode, lines 292-323 of workflow_failure_notify.sh)
#     and test_brew_ci_summary_brew_path.sh (the command -v brew arm,
#     lines 59-60 of brew_ci_summary.sh) sat invisible in the merged
#     report at 79.87% on run 47783607577. The gate cannot see through
#     env -i, so it must at least refuse to hide the pattern: this case
#     runs the gate over a probe test whose child invocation uses the
#     unwrapped form and asserts the gate names the probe file in its
#     stderr diagnostics, so the blind spot is greppable from the CI
#     log instead of silent. (The three real suites were converted to
#     "${SHELL_COVERAGE_BASH:-bash}" in the same change; this case
#     keeps the regression from coming back with the next new suite.)
tests21="$work_dir/tests21"
mkdir -p "$tests21"
probe21_prod="$tests21/prod_env_i_target.sh"
printf '#!/usr/bin/env bash\necho probe21-ok\n' >"$probe21_prod"
chmod +x "$probe21_prod"
# The probe embeds its own target path, not "$1": the fake kcov runs the
# test file the way real kcov does (no argv), so a "$1" spelling would
# fail for a reason unrelated to what this case pins.
# shellcheck disable=SC2016  # bash "$probe" must land literally in the generated probe script
printf '#!/usr/bin/env bash\nenv -i PATH="/usr/bin:/bin" bash "%s"\n' "$probe21_prod" \
  >"$tests21/test_env_i_plain_bash_probe.sh"
chmod +x "$tests21/test_env_i_plain_bash_probe.sh"
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests21" --min 0 --out "$work_dir/out21" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "env-i-plain-bash-gate-exit-0" 0 "$exit_code"
assert_contains "env-i-plain-bash-named" "$output" "test_env_i_plain_bash_probe.sh" \
  "expected the gate's diagnostics to name the probe suite that invokes its target via env -i + plain bash. Got: $output"

# 22. --kcov value arms: the space form and the equals form each carry
#     their own parse arm (case 19 covers only the MISSING-argument
#     guard of --kcov; every other case passes the binary through the
#     KCOV env var instead, so both arms that actually consume a value
#     were never executed under this suite: the kcov gate's own merged
#     report on main listed lines 125-130 as zero-execution). The
#     contract to pin: --kcov <path> and --kcov=<path> select the same
#     binary the env var does (a gate run that parses the flag must
#     reach the "kcov not found" guard for a bogus path, proving the
#     flag value (not the env var) was consumed), and the equals form
#     does not fall through to the unknown-argument arm.
# make_kcov_flag_probe <path> - a deliberately nonexistent binary name
# inside the case's own work dir, so the "kcov not found" exit 3 (case
# 6's guard) is the observable proof the flag value was consumed.
bogus_kcov="$work_dir/does-not-exist-kcov-flag"
output=$("$GATE" --tests-dir "$tests12" --min 0 --kcov "$bogus_kcov" 2>&1)
exit_code=$?
assert_exit_code "kcov-flag-space-exit-3" 3 "$exit_code"
assert_contains "kcov-flag-space-diag" "$output" "kcov not found"
assert_contains "kcov-flag-space-names-path" "$output" "$bogus_kcov"
assert_not_contains "kcov-flag-space-not-unknown" "$output" "unknown argument"

output=$("$GATE" --tests-dir "$tests12" --min 0 "--kcov=$bogus_kcov" 2>&1)
exit_code=$?
assert_exit_code "kcov-flag-equals-exit-3" 3 "$exit_code"
assert_contains "kcov-flag-equals-diag" "$output" "kcov not found"
assert_contains "kcov-flag-equals-names-path" "$output" "$bogus_kcov"
assert_not_contains "kcov-flag-equals-not-unknown" "$output" "unknown argument"

# 23. A merged coverage.json with no parseable percent_covered (neither
#     the top-level field nor a files array with covered/total lines)
#     must exit 5 with the "could not parse" diagnostic: the second
#     exit-5 arm, distinct from case 10's "no coverage.json at all"
#     (the fake kcov there writes nothing; this one writes a json that
#     parses as json but carries no coverage numbers, e.g. a kcov
#     output-layout change that renames the field). Without this case
#     the arm was never executed under the suite and a layout drift
#     would surface as an unbound/empty comparison instead of the
#     documented exit 5.
make_fake_kcov_no_percent() {
  local path="$1"
  mkdir -p "$(dirname "$path")"
  cat >"$path" <<'EOF'
#!/usr/bin/env bash
set -u
if [ "${1:-}" = "--merge" ]; then
  out_dir="$2"
  mkdir -p "$out_dir"
  printf '{"tool":"kcov","version":"43","note":"no coverage numbers in this shape"}\n' > "$out_dir/coverage.json"
  exit 0
fi
out_dir=""
for arg in "$@"; do
  case "$arg" in
    --include-path=*|--exclude-pattern=*) ;;
    -*) ;;
    *)
      if [ -z "$out_dir" ]; then
        out_dir="$arg"
      fi
      ;;
  esac
done
mkdir -p "$out_dir"
printf '{"tool":"kcov","version":"43"}\n' > "$out_dir/coverage.json"
exit 0
EOF
  chmod +x "$path"
}
make_fake_kcov_no_percent "$work_dir/kcov_nopercent"
tests23="$work_dir/tests23"
make_tests_dir "$tests23" 1
output=$(KCOV="$work_dir/kcov_nopercent" "$GATE" --tests-dir "$tests23" --min 0 --out "$work_dir/out23" 2>&1)
exit_code=$?
assert_exit_code "no-percent-exit-5" 5 "$exit_code"
assert_contains "no-percent-diag" "$output" "could not parse percent_covered"

# 24. kcov argv excludes Python files: kcov v43 instruments Python
#     experimentally, so with --include-path=scripts it registers every
#     scripts/*.py it recognizes (check_workflow_concurrency.py: 117
#     lines, formula_test_fixtures.py: 58 lines) at 0% even though the
#     shell suite never executes them, and kcov --merge folds those 175
#     dead lines into the top-level percent_covered this gate parses.
#     Measured on run 49088731100's merged report: 1013/1212 = 83.58%
#     aggregate while the shell-only aggregate was 1013/1037 = 97.69%.
#     Both modules already sit on the Python 100% ratchet (.coveragerc
#     via scripts/coverage_gate.py), so their lines must not count in
#     the shell gate's denominator. The exclude-pattern the gate passes
#     to kcov therefore names \.py, in BOTH argv shapes this gate
#     produces: the direct per-test invocation and the exported
#     SHELL_COVERAGE_BASH child wrapper (case 17's recorded-argv
#     pattern). A regression that drops the \.py token from either
#     shape re-pollutes the denominator silently - the gate keeps
#     passing at 80 while the number it guards stops meaning "shell
#     coverage".
tests24="$work_dir/tests24"
make_tests_dir "$tests24" 1
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests24" --min 0 --out "$work_dir/out24" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "py-exclusion-gate-exit-0" 0 "$exit_code"
per_test_argv="$(find "$work_dir/out24" -maxdepth 2 -name kcov-argv.txt -print 2>/dev/null | head -n1)"
if [ -z "$per_test_argv" ]; then
  fail "py-exclusion-argv-recorded" "expected a per-test kcov-argv.txt under out24, found none"
else
  assert_grep "py-exclusion-direct-argv" "$(cat "$per_test_argv")" '\.py' \
    "expected the per-test kcov argv to carry the .py exclusion. Got: $(cat "$per_test_argv")"
fi
# The child wrapper's kcov invocation: the probe shape from case 17
# (a test that runs a script through SHELL_COVERAGE_BASH) records the
# child argv the wrapper built.
tests24b="$work_dir/tests24b"
mkdir -p "$tests24b"
probe24_prod="$tests24b/prod_py_exclusion_target.sh"
printf '#!/usr/bin/env bash\necho probe24-ok\n' >"$probe24_prod"
chmod +x "$probe24_prod"
# shellcheck disable=SC2016  # ${SHELL_COVERAGE_BASH:-bash} must land literally in the generated probe script
printf '#!/usr/bin/env bash\n"${SHELL_COVERAGE_BASH:-bash}" "%s"\n' "$probe24_prod" \
  >"$tests24b/test_py_exclusion_probe.sh"
chmod +x "$tests24b/test_py_exclusion_probe.sh"
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests24b" --min 0 --out "$work_dir/out24b" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "py-exclusion-wrapper-gate-exit-0" 0 "$exit_code"
child_argv_file="$(find "$work_dir/out24b/children" -name kcov-argv.txt -print 2>/dev/null | head -n1)"
if [ -z "$child_argv_file" ]; then
  fail "py-exclusion-child-argv-recorded" "expected a child kcov-argv.txt under out24b/children/, found none"
else
  assert_grep "py-exclusion-wrapper-argv" "$(cat "$child_argv_file")" '\.py' \
    "expected the child wrapper's kcov argv to carry the .py exclusion. Got: $(cat "$child_argv_file")"
fi

# --- 25-31: per-file floors and membership (console-kb#4149 option B) ---
#
# The floor half of the gate reads the merged report's per-file
# "files" array and compares each basename's percent_covered against
# the floor table ($floors_file, overridable via SHELL_FILE_FLOORS_FILE)
# while the membership half compares the table against the production
# scripts tree ($floors_tree_root, overridable via
# SHELL_FILE_FLOORS_TREE). Both env seams exist so these cases can
# drive the arms against small fixtures; the CI invocation uses the
# checked-in table and the real tree.
#
# make_fake_kcov_perfile <path> <aggregate> <name:percent>...
# Like make_fake_kcov, but the --merge coverage.json carries one
# "files" entry per <name:percent> argument, so a case can place each
# fixture file at a chosen percentage.
make_fake_kcov_perfile() {
  local path="$1" aggregate="$2"
  shift 2
  mkdir -p "$(dirname "$path")"
  local entries="" name pct
  for pair in "$@"; do
    name="${pair%%:*}"
    pct="${pair##*:}"
    entries="${entries}    {\"file\": \"/repo/scripts/${name}\", \"percent_covered\": \"${pct}\", \"covered_lines\": \"1\", \"total_lines\": \"1\"},
"
  done
  cat >"$path" <<EOF
#!/usr/bin/env bash
set -u
if [ "\${1:-}" = "--merge" ]; then
  out_dir="\$2"
  mkdir -p "\$out_dir"
  cat >"\$out_dir/coverage.json" <<JSON
{
  "files": [
${entries}    {"file": "/repo/scripts/filler.sh", "percent_covered": "100.00", "covered_lines": "1", "total_lines": "1"}
  ],
  "percent_covered": "$aggregate",
  "covered_lines": 1,
  "total_lines": 1
}
JSON
  exit 0
fi
out_dir=""
for arg in "\$@"; do
  case "\$arg" in
    -*) ;;
    *) if [ -z "\$out_dir" ]; then out_dir="\$arg"; fi ;;
  esac
done
mkdir -p "\$out_dir"
printf '{"percent_covered":"0.00"}\n' > "\$out_dir/coverage.json"
exit 0
EOF
  chmod +x "$path"
}

# The fixture tree the floor cases hold their tables to: three
# production scripts (one top-level, one per mode dir) plus a test_
# file the membership enumeration must ignore.
floors_tree="$work_dir/floors_tree"
mkdir -p "$floors_tree/notify-modes" "$floors_tree/patrol-modes"
printf '#!/usr/bin/env bash\n:\n' >"$floors_tree/prod_alpha.sh"
printf '#!/usr/bin/env bash\n:\n' >"$floors_tree/notify-modes/mode-beta.sh"
printf '#!/usr/bin/env bash\n:\n' >"$floors_tree/patrol-modes/mode-gamma.sh"
printf '#!/usr/bin/env bash\n:\n' >"$floors_tree/test_ignored.sh"
chmod +x "$floors_tree"/*.sh "$floors_tree"/*/*.sh

# A passing table for the fixture tree: every file enumerated, every
# floor at or below its measured percentage.
floors_table_ok="$work_dir/floors_ok.txt"
cat >"$floors_table_ok" <<'EOF'
# comment lines and blanks are ignored
prod_alpha.sh=90
mode-beta.sh=100
mode-gamma.sh=85
EOF

floors_tests="$work_dir/floors_tests"
make_tests_dir "$floors_tests" 1

# 25. All files at or above their floors: exit 0, pass record.
make_fake_kcov_perfile "$work_dir/kcov_floors_ok" "95.00" "prod_alpha.sh:90.00" "mode-beta.sh:100.00" "mode-gamma.sh:85.00"
output=$(KCOV="$work_dir/kcov_floors_ok" \
  SHELL_FILE_FLOORS_FILE="$floors_table_ok" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out25" 2>&1)
exit_code=$?
assert_exit_code "floors-pass-exit-0" 0 "$exit_code"
assert_contains "floors-pass-record" "$output" "SHELL_FILE_FLOORS_SUMMARY:"
assert_grep "floors-pass-status" "$output" '"status":"pass"' \
  "expected the pass record when every file clears its floor. Got: $output"
assert_contains "floors-pass-lists-count" "$output" "per-file floors pass (3 files)"

# 26. One file below its floor: exit 2 with the file named, even though
# the aggregate (95.00) passes the --min 0 threshold — the exact shape
# the aggregate ratchet cannot see (the #1099 class: a landed arm
# unexecuted drops one file while the rest of the tree carries the
# aggregate).
make_fake_kcov_perfile "$work_dir/kcov_floors_low" "95.00" "prod_alpha.sh:90.00" "mode-beta.sh:99.00" "mode-gamma.sh:85.00"
output=$(KCOV="$work_dir/kcov_floors_low" \
  SHELL_FILE_FLOORS_FILE="$floors_table_ok" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out26" 2>&1)
exit_code=$?
assert_exit_code "floors-breach-exit-2" 2 "$exit_code"
assert_contains "floors-breach-names-file" "$output" "mode-beta.sh (99.00% measured < floor 100)"
assert_contains "floors-breach-record" "$output" '"status":"fail"'
assert_contains "floors-breach-header" "$output" "per-file floor breaches"
assert_not_contains "floors-breach-no-aggregate-diag" "$output" "below threshold"

# 27. A table entry naming no script in the tree: membership breach
# (stale entry after a deletion), exit 2.
floors_table_stale="$work_dir/floors_stale.txt"
cat >"$floors_table_stale" <<'EOF'
prod_alpha.sh=90
mode-beta.sh=100
mode-gamma.sh=85
deleted-script.sh=90
EOF
output=$(KCOV="$work_dir/kcov_floors_ok" \
  SHELL_FILE_FLOORS_FILE="$floors_table_stale" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out27" 2>&1)
exit_code=$?
assert_exit_code "floors-stale-entry-exit-2" 2 "$exit_code"
assert_contains "floors-stale-entry-diag" "$output" "deleted-script.sh (floor-table entry names no script"
assert_contains "floors-stale-entry-header" "$output" "membership breaches"

# 28. A tree file the table does not enumerate: membership breach (a
# new production script landed without its floor), exit 2. The test_
# file in the fixture tree must NOT be named: the enumeration excludes
# test_* files.
floors_table_missing="$work_dir/floors_missing.txt"
cat >"$floors_table_missing" <<'EOF'
prod_alpha.sh=90
mode-beta.sh=100
EOF
output=$(KCOV="$work_dir/kcov_floors_ok" \
  SHELL_FILE_FLOORS_FILE="$floors_table_missing" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out28" 2>&1)
exit_code=$?
assert_exit_code "floors-unenumerated-exit-2" 2 "$exit_code"
assert_contains "floors-unenumerated-diag" "$output" "mode-gamma.sh (production script with no floor-table entry"
assert_not_contains "floors-unenumerated-ignores-tests" "$output" "test_ignored.sh"

# 29. A table entry whose file appears in NO report entry: the
# dropped-from-denominator shape (kcov's file set is
# execution-discovered, so an un-executed production script vanishes
# from the report rather than reading 0%). The breach must say so and
# fail exit 2 even with the aggregate green.
make_fake_kcov_perfile "$work_dir/kcov_floors_vanished" "95.00" "prod_alpha.sh:90.00" "mode-beta.sh:100.00"
output=$(KCOV="$work_dir/kcov_floors_vanished" \
  SHELL_FILE_FLOORS_FILE="$floors_table_ok" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out29" 2>&1)
exit_code=$?
assert_exit_code "floors-vanished-exit-2" 2 "$exit_code"
assert_contains "floors-vanished-diag" "$output" "mode-gamma.sh (0.00 measured, floor 85: no suite executed it"

# 30. The checked-in floor table matches the real scripts tree in both
# directions: every entry names an existing production script and every
# production script carries an entry. This is the repo-true membership
# pin — a new production shell script that lands without its floor
# reddens here, and a deleted one leaves a stale entry that reddens
# here. The merged-report contents do not matter (the fake kcov
# reports an empty files array), so only the membership arms run.
make_fake_kcov_perfile "$work_dir/kcov_floors_empty" "95.00"
floors_repo_table="$REPO_ROOT/scripts/shell_file_floors.txt"
if [ ! -f "$floors_repo_table" ]; then
  fail "floors-repo-table-exists" "$floors_repo_table not found"
else
  repo_entries="$(sed '/^[[:space:]]*#/d;/^[[:space:]]*$/d' "$floors_repo_table")"
  while IFS= read -r entry; do
    [ -n "$entry" ] || continue
    name="${entry%%=*}"
    case "$name" in ''|*[!A-Za-z0-9._-]*) continue ;; esac
    if [ ! -f "$REPO_ROOT/scripts/$name" ] && [ ! -f "$REPO_ROOT/scripts/notify-modes/$name" ] && [ ! -f "$REPO_ROOT/scripts/patrol-modes/$name" ]; then
      fail "floors-repo-table-entry-names-script ($name)" \
        "the checked-in floor table names $name, which is not a production script under scripts/, scripts/notify-modes/ or scripts/patrol-modes/ (a stale entry after a deletion)"
    fi
  done <<EOF30A
$(printf '%s\n' "$repo_entries")
EOF30A
  repo_tree="$(
    find "$REPO_ROOT/scripts" \
         \( -path "$REPO_ROOT/scripts/notify-modes" -o -path "$REPO_ROOT/scripts/patrol-modes" \) -prune -o \
         -maxdepth 1 -type f -name '*.sh' -print 2>/dev/null
    find "$REPO_ROOT/scripts/notify-modes" "$REPO_ROOT/scripts/patrol-modes" \
         -maxdepth 1 -type f -name '*.sh' -print 2>/dev/null
  )"
  while IFS= read -r tfile; do
    [ -n "$tfile" ] || continue
    tname="$(basename "$tfile")"
    case "$tname" in
      # Sourced scaffolds, not production scripts: their coverage rides
      # the suites that source them under kcov (startup_failure_patrol-
      # helpers.sh, the issue #1213 split scaffold, joins test_lib.sh).
      test_lib.sh|startup_failure_patrol-helpers.sh|test_*) continue ;;
    esac
    if ! printf '%s\n' "$repo_entries" | grep -q "^[[:space:]]*${tname}="; then
      fail "floors-repo-tree-has-entry ($tname)" \
        "production script scripts/*/$tname has no floor-table entry in $floors_repo_table (add its floor in the same PR that lands it)"
    fi
  done <<EOF30B
$repo_tree
EOF30B
fi

# 31. A missing floor table is a tooling regression (exit 5), not a
# silent skip: the aggregate still runs, but the run must redden so a
# deleted or renamed table cannot quietly disable the floor gate.
output=$(KCOV="$work_dir/kcov_floors_ok" \
  SHELL_FILE_FLOORS_FILE="$work_dir/does-not-exist-floors.txt" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out31" 2>&1)
exit_code=$?
assert_exit_code "floors-missing-table-exit-5" 5 "$exit_code"
assert_contains "floors-missing-table-diag" "$output" "floor table not found"

# 32. --no-file-floors restores aggregate-only behaviour: the same
# below-floor fixture as case 26 must pass when the flag is given
# (diagnostics-only escape hatch; the CI invocation never passes it).
output=$(KCOV="$work_dir/kcov_floors_low" \
  SHELL_FILE_FLOORS_FILE="$floors_table_ok" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 0 --out "$work_dir/out32" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "floors-disabled-exit-0" 0 "$exit_code"
assert_not_contains "floors-disabled-no-record" "$output" "SHELL_FILE_FLOORS_SUMMARY:"

# 33. Aggregate fails while every floor passes: the floor block's
# pass record still emits, and the gate exits 2 on the aggregate arm
# AFTER the floor block (the two checks are independent; a floor-pass
# must never mask an aggregate breach and vice versa — cases 26/28
# pin the reverse direction).
output=$(KCOV="$work_dir/kcov_floors_ok" \
  SHELL_FILE_FLOORS_FILE="$floors_table_ok" \
  SHELL_FILE_FLOORS_TREE="$floors_tree" \
  "$GATE" --tests-dir "$floors_tests" --min 99 --out "$work_dir/out33" 2>&1)
exit_code=$?
assert_exit_code "floors-pass-aggregate-fail-exit-2" 2 "$exit_code"
assert_contains "floors-pass-aggregate-fail-diag" "$output" "below threshold 99%"
assert_contains "floors-pass-aggregate-fail-floor-record" "$output" '"status":"pass"'
assert_contains "floors-pass-aggregate-fail-aggregate-diag" "$output" "below threshold"

# 34. The \.txt exclusion (PR #1163's first CI run): kcov registers
# data files under scripts/ at 0% the moment they land — the floor
# table itself dragged the merged aggregate from 95.31 to 92.47 while
# measuring nothing. Both argv shapes the gate produces (the direct
# per-test invocation and the exported child wrapper) must carry the
# \.txt token, the same pin case 24 holds for \.py.
tests34="$work_dir/tests34"
make_tests_dir "$tests34" 1
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests34" --min 0 --out "$work_dir/out34" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "txt-exclusion-gate-exit-0" 0 "$exit_code"
per_test_argv34="$(find "$work_dir/out34" -maxdepth 2 -name kcov-argv.txt -print 2>/dev/null | head -n1)"
if [ -z "$per_test_argv34" ]; then
  fail "txt-exclusion-argv-recorded" "expected a per-test kcov-argv.txt under out34, found none"
else
  assert_grep "txt-exclusion-direct-argv" "$(cat "$per_test_argv34")" '\.txt' \
    "expected the per-test kcov argv to carry the .txt exclusion. Got: $(cat "$per_test_argv34")"
fi
tests34b="$work_dir/tests34b"
mkdir -p "$tests34b"
probe34_prod="$tests34b/prod_txt_exclusion_target.sh"
printf '#!/usr/bin/env bash\necho probe34-ok\n' >"$probe34_prod"
chmod +x "$probe34_prod"
# shellcheck disable=SC2016  # ${SHELL_COVERAGE_BASH:-bash} must land literally in the generated probe script
printf '#!/usr/bin/env bash\n"${SHELL_COVERAGE_BASH:-bash}" "%s"\n' "$probe34_prod" \
  >"$tests34b/test_txt_exclusion_probe.sh"
chmod +x "$tests34b/test_txt_exclusion_probe.sh"
output=$(KCOV="$work_dir/kcov_logging" "$GATE" --tests-dir "$tests34b" --min 0 --out "$work_dir/out34b" --no-file-floors 2>&1)
exit_code=$?
assert_exit_code "txt-exclusion-wrapper-gate-exit-0" 0 "$exit_code"
child_argv34="$(find "$work_dir/out34b/children" -name kcov-argv.txt -print 2>/dev/null | head -n1)"
if [ -z "$child_argv34" ]; then
  fail "txt-exclusion-child-argv-recorded" "expected a child kcov-argv.txt under out34b/children, found none"
else
  assert_grep "txt-exclusion-wrapper-argv" "$(cat "$child_argv34")" '\.txt' \
    "expected the child wrapper's kcov argv to carry the .txt exclusion. Got: $(cat "$child_argv34")"
fi

finish "shell_coverage_gate"
