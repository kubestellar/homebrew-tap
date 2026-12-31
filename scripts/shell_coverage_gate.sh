#!/usr/bin/env bash
# shell_coverage_gate.sh — kcov-based branch coverage gate for the
# scripts/test_*.sh regression suite, mirroring scripts/coverage_gate.py's
# shape for the Python side.
#
# Why: scripts/coverage_gate.py enforces a 100% coverage ratchet on the
# production Python helpers, but the ~2.6K LOC of production bash under
# scripts/ (verify_release_health.sh, formula_fuzz.sh, brew_install_smoke.sh,
# brew_ci_summary.sh, and 10 other prod shell scripts) has never been
# measured. A shell script can grow an entirely dead `case` arm or an
# `if guard` whose false path is never exercised, and CI would land it
# green — the exact regression the Python ratchet was written to prevent.
# See kubestellar/homebrew-tap#597 for the full rationale.
#
# What this does: discover scripts/test_*.sh, run each under kcov with
# the same include/exclude filters, merge the per-test coverage into
# coverage/kcov-merged, parse the merged coverage.json for
# percent_covered, and fail the workflow if it falls below --min.
#
# Child-process coverage (kubestellar/homebrew-tap#741): kcov only
# instruments the bash process it launches directly, so tests that spawn
# their target via `bash "$SCRIPT"` / `env -i PATH=... bash "$SCRIPT"`
# (brew_tap_setup.sh, verify_release_artifacts.sh, brew_untap_self.sh,
# brew_test_installed.sh, brew_install_smoke.sh, brew_audit_all.sh) used to
# read as 0% covered. This gate now exports SHELL_COVERAGE_BASH, the
# absolute path of a generated wrapper that runs `kcov <child-outdir>
# "$SCRIPT"` with the script itself as kcov's target (kcov picks its
# instrumentation mode from the target's shebang — see the comment at the
# wrapper below for why /bin/bash must never be the target); those tests
# invoke `${SHELL_COVERAGE_BASH:-bash} "$SCRIPT"` (the
# expansion happens before `env -i` clears the environment). Every child
# outdir under <out>/children/ is merged with the per-test outdirs. Outside
# the gate the variable is unset and tests run plain bash.
#
# Already wired into CI: .github/workflows/validate-formulae.yml has an
# "Install kcov (shell branch coverage)" step (building kcov v43 from
# source, since apt no longer ships it — see below) and an "Enforce
# shell coverage gate" step that runs `bash scripts/shell_coverage_gate.sh`
# with `SHELL_COVERAGE_MIN: "94"` (raised 60 -> 80, recalibrated
# to 94 by the #1294 landing's denominator growth, against a
# .py-polluted denominator, then to 95 against the clean 97.69%
# shell-only floor once the gate excludes .py; see that workflow's
# comment for the "do not lower" rule, matching the Python
# 100% ratchet's discipline). This module is
# not an unwired standalone helper awaiting a maintainer edit — it runs
# in CI on every push and pull request, same as scripts/coverage_gate.py.
#
# kcov is NOT preinstalled on GitHub-hosted ubuntu-latest runners (the
# image moved to Ubuntu 24.04 in Dec 2024/Jan 2025 and trimmed its
# preinstalled package set — see actions/runner-images'
# Ubuntu2404-Readme.md, which lists no kcov), and `apt-get install
# kcov` is not a remedy on any image this repository's CI can run:
# Ubuntu dropped kcov from the archive after jammy (22.04 still ships
# 38+dfsg-1; 24.04 and every later suite report "Package not
# available"), which is why validate-formulae.yml's "Install kcov
# (shell branch coverage)" step builds kcov from the pinned commit
# a39874f938ce13f7a65f253120d1ec946b349ffe instead of using apt
# (issue #694 recorded the always-failing apt fallback). Running this
# gate outside CI needs kcov from somewhere else: `brew install kcov`
# (homebrew-core) or the same pinned-commit build, then
# KCOV=/path/to/kcov if it is not on $PATH. Without kcov the gate
# hard-fails with exit code 3 ("kcov not found") on every run.
#
# Per-file floors (console-kb#4149's accepted option B, ported): the
# aggregate 95 ratchet absorbs one file's drop when the rest of the tree
# climbs, and kcov's file set is execution-discovered, so a production
# script no suite executes vanishes from the denominator instead of
# reading 0% — the two shapes that let #966/#990/#1006/#1099's
# never-covered arms and this repo's whole #741/#824 blind-spot family
# pass green. The per-file floor table below pins each production
# script's measured percentage; a file below its floor fails the gate
# (exit 2) even when the aggregate passes, and the membership check
# (SHELL_FILE_FLOORS vs the scripts/ tree) makes a vanished or
# un-enumerated file a failure rather than a silent denominator drop.
# Both halves run inside this gate, so the port needs no
# .github/workflows/** change. Floor = measured value at the
# derivation run (validate-formulae run 50879443604 on main b1408ea,
# 2026-12-21, artifact validate-formulae-shell-coverage), minus a
# small slack already folded into each recorded integer. Bump a floor
# (never lower it) together with its comment when a suite lands; the
# measured value is in the run's uploaded kcov-merged report.
#
# Usage:
#     scripts/shell_coverage_gate.sh                   # default threshold
#     scripts/shell_coverage_gate.sh --min 80          # override threshold
#     SHELL_COVERAGE_MIN=75 scripts/shell_coverage_gate.sh
#     scripts/shell_coverage_gate.sh --out coverage_dir
#     scripts/shell_coverage_gate.sh --no-file-floors  # aggregate only
#                                                       (diagnostics only;
#                                                       never in CI)
#
# Env vars:
#     SHELL_COVERAGE_MIN    integer 0-100, overrides the built-in default
#                           of 0. Start at the observed baseline and
#                           ratchet up over time — do not lower it.
#     SHELL_COVERAGE_OUT    output directory (default: coverage/shell)
#     KCOV                  path to kcov binary (default: kcov on $PATH)
#
# Exit codes:
#     0  — every test passed AND coverage >= threshold AND no per-file
#          floor or membership breach
#     1  — one or more scripts/test_*.sh failed
#     2  — tests passed but coverage below threshold, a file below its
#          per-file floor, or a production script missing from the
#          merged report / the floor table
#     3  — kcov not installed / not on $PATH (or --kcov path missing)
#     4  — no scripts/test_*.sh discovered (empty-suite regression guard)
#     5  — kcov emitted no parseable coverage.json (tooling regression)

set -uo pipefail

usage() {
  # The header block runs from line 2 to the line before `set -uo
  # pipefail`; compute it rather than hard-coding so a header edit
  # cannot silently truncate the printed usage (the pre-edit hard-coded
  # 2,71 was exactly one such trap away).
  local last
  last="$(awk '/^set -uo pipefail$/ { print NR; exit }' "${BASH_SOURCE[0]}")"
  if [ -z "$last" ] || [ "$last" -lt 3 ]; then
    last=71  # unreachable fallback; keeps usage printable on a mangled header
  fi
  sed -n "2,$(( last - 1 ))p" "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# shellcheck source=scripts/lib_emit_summary.sh
. "$repo_root/scripts/lib_emit_summary.sh"

# Defaults.
threshold_default="${SHELL_COVERAGE_MIN:-0}"
threshold="$threshold_default"
out_dir="${SHELL_COVERAGE_OUT:-$repo_root/coverage/shell}"
kcov_bin="${KCOV:-kcov}"
tests_dir="$repo_root/scripts"
file_floors=1

# Per-file coverage floors for every production shell script (the
# console-kb#4149 option-B port; see the header's "Per-file floors"
# paragraph for the class). The table lives in
# scripts/shell_file_floors.txt — one "<basename>=<floor>" entry per
# production shell file under scripts/ (top level, notify-modes/,
# patrol-modes/), measured at validate-formulae run 50879443604 (main
# head b1408ea, 2026-12-21, artifact validate-formulae-shell-coverage).
# A file whose measured percentage falls below its floor breaches the
# gate (exit 2) even when the aggregate passes, and the membership
# check derives the same tree so a new production script cannot land
# un-enumerated while a deleted one leaves a stale entry that fails
# until the table is pruned. Bump a floor (never lower it) together
# with its comment when a suite lands. The kcov line-attribution
# artifacts documented in #1006 (single-line no-op case arms and
# multi-line command-substitution first lines read zero-hit while
# their arms demonstrably execute) are why each floor sits at the
# measured value: the artifact lines are a stable, reproducible
# component of each file's measured value, so a floor at that value
# still catches the #1099 class (a new arm landing unexecuted drops
# the file a full point or more) without false-failing on noise.
# SHELL_FILE_FLOORS_FILE overrides the table location (tests point it
# at fixture tables); the repo default is the checked-in file.
floors_file="${SHELL_FILE_FLOORS_FILE:-$repo_root/scripts/shell_file_floors.txt}"

while [ $# -gt 0 ]; do
  case "$1" in
    --min)
      shift
      if [ $# -eq 0 ]; then
        echo "shell_coverage_gate: --min requires an integer argument" >&2
        exit 64
      fi
      threshold="$1"
      shift
      ;;
    --min=*)
      threshold="${1#--min=}"
      shift
      ;;
    --out)
      shift
      if [ $# -eq 0 ]; then
        echo "shell_coverage_gate: --out requires a directory argument" >&2
        exit 64
      fi
      out_dir="$1"
      shift
      ;;
    --out=*)
      out_dir="${1#--out=}"
      shift
      ;;
    --kcov)
      shift
      if [ $# -eq 0 ]; then
        echo "shell_coverage_gate: --kcov requires a path argument" >&2
        exit 64
      fi
      kcov_bin="$1"
      shift
      ;;
    --kcov=*)
      kcov_bin="${1#--kcov=}"
      shift
      ;;
    --tests-dir)
      shift
      if [ $# -eq 0 ]; then
        echo "shell_coverage_gate: --tests-dir requires a directory argument" >&2
        exit 64
      fi
      tests_dir="$1"
      shift
      ;;
    --tests-dir=*)
      tests_dir="${1#--tests-dir=}"
      shift
      ;;
    --no-file-floors)
      # Diagnostics-only escape hatch: skip the per-file floor and
      # membership checks (the aggregate ratchet still applies). The
      # CI step never passes this flag; it exists so a human triaging a
      # floor breach can reproduce the rest of the gate's behaviour
      # without editing the table.
      file_floors=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "shell_coverage_gate: unknown argument: $1" >&2
      echo "run '$0 --help' for usage" >&2
      exit 64
      ;;
  esac
done

# Validate threshold is a plain non-negative integer in 0..100.
case "$threshold" in
  ''|*[!0-9]*)
    echo "shell_coverage_gate: --min/SHELL_COVERAGE_MIN must be a non-negative integer, got: $threshold" >&2
    exit 64
    ;;
esac
if [ "$threshold" -gt 100 ]; then
  echo "shell_coverage_gate: --min/SHELL_COVERAGE_MIN must be <= 100, got: $threshold" >&2
  exit 64
fi

# Locate kcov. This is a hard-fail path (exit 3) rather than a silent
# skip so a CI runner that loses kcov gets caught immediately instead
# of degrading to "no coverage measurement" without a signal.
if ! command -v "$kcov_bin" >/dev/null 2>&1; then
  echo "shell_coverage_gate: kcov not found (looked for: $kcov_bin)" >&2
  echo "  install with: brew install kcov (apt does not carry kcov past Ubuntu 22.04;" >&2
  echo "                CI builds the pinned commit named in the header)" >&2
  echo "  or set KCOV=/path/to/kcov" >&2
  exit 3
fi

if [ ! -d "$tests_dir" ]; then
  echo "shell_coverage_gate: tests dir does not exist: $tests_dir" >&2
  exit 64
fi

# Discover scripts/test_*.sh — same shape as scripts/run_shell_tests.sh
# (find -maxdepth 1, sort deterministically, skip test_lib.sh which is
# the sourced scaffolding, not a runnable test).
mapfile -d '' -t test_files < <(
  find "$tests_dir" -maxdepth 1 -type f -name 'test_*.sh' -print0 | sort -z
)

filtered=()
for f in "${test_files[@]}"; do
  case "$(basename "$f")" in
    test_lib.sh) continue ;;
    *) filtered+=("$f") ;;
  esac
done
test_files=("${filtered[@]}")

total="${#test_files[@]}"
if [ "$total" -eq 0 ]; then
  echo "shell_coverage_gate: no scripts/test_*.sh discovered under $tests_dir" >&2
  exit 4
fi

rm -rf "$out_dir"
mkdir -p "$out_dir"

# Wrapper that routes child bash invocations through kcov. Uses only shell
# builtins so test stubs shadowing PATH commands cannot break it.
#
# kcov's target MUST be the script itself, never /bin/bash: kcov picks its
# instrumentation mode from the target's shebang, so `kcov <out> /bin/bash
# <script>` treats bash as a compiled ELF with no DWARF line data and
# records zero instrumented files (every child outdir under children/
# comes back with an empty "files" array). The first version of this
# wrapper (#780) made exactly that mistake and the six scripts it was
# written to measure (brew_tap_setup.sh, verify_release_artifacts.sh,
# brew_untap_self.sh, brew_test_installed.sh, brew_install_smoke.sh,
# brew_audit_all.sh) kept reading 0% in the merged report while their
# tests passed — see the #824 regression test for the pinned contract.
# Tests invoke the wrapper as `${SHELL_COVERAGE_BASH:-bash} "$SCRIPT"`,
# so "$@" here is (<script> [args...]) and passing it straight through
# gives kcov the script path as its target.
children_dir="$out_dir/children"
mkdir -p "$children_dir"
kcov_abs="$(command -v "$kcov_bin")"
child_wrapper="$out_dir/kcov-bash-wrapper.sh"
cat >"$child_wrapper" <<WRAP
#!/bin/bash
exec "$kcov_abs" \\
  --include-path="$repo_root/scripts" \\
  --exclude-pattern=/test_,/coverage/,\\.py,\\.txt \\
  "$children_dir/child-\$\$" \\
  "\$@"
WRAP
chmod +x "$child_wrapper"
export SHELL_COVERAGE_BASH="$child_wrapper"

fail_count=0
failed_names=()

for tfile in "${test_files[@]}"; do
  tname="$(basename "$tfile" .sh)"
  per_test_dir="$out_dir/$tname"
  mkdir -p "$per_test_dir"

  # kcov flags mirror the include/exclude shape recommended by #597:
  # instrument only production scripts under scripts/, and exclude
  # scripts/test_*.sh themselves so the ratio measures prod code, not
  # the tests exercising it. The \.py exclusion keeps kcov v43's
  # experimental Python instrumentation out of the report: with
  # --include-path=scripts, kcov registers every scripts/*.py file it
  # recognizes (check_workflow_concurrency.py: 117 lines,
  # formula_test_fixtures.py: 58 lines) at 0% in every per-test and
  # child report even though the shell suite never executes them, and
  # kcov --merge folds those 175 dead lines into the top-level
  # percent_covered the gate parses — the merged aggregate read
  # 1013/1212 = 83.58% on run 49088731100 while the shell-only
  # aggregate was 1013/1037 = 97.69%. Those two modules are already on
  # the Python 100% ratchet (.coveragerc via scripts/coverage_gate.py),
  # so the shell gate's denominator must not carry them. The \.txt
  # exclusion is the same rule for data files: scripts/shell_file_floors.txt
  # (the per-file floor table) is a data file kcov registered at 0%
  # (47 "lines") the moment it landed, dragging the merged aggregate
  # from 95.31 to 92.47 on PR #1163's first CI run while measuring
  # nothing — a table row is not executable shell.
  if ! "$kcov_bin" \
        --include-path="$repo_root/scripts" \
        --exclude-pattern=/test_,/coverage/,\.py,\.txt \
        "$per_test_dir" \
        "$tfile" >"$per_test_dir/kcov.stdout" 2>"$per_test_dir/kcov.stderr"; then
    fail_count=$((fail_count + 1))
    failed_names+=("$tname")
    echo "FAIL ($tname):"
    sed 's/^/  /' "$per_test_dir/kcov.stdout" "$per_test_dir/kcov.stderr" 2>/dev/null || true
  else
    echo "PASS ($tname)"
  fi

  # env -i + plain-bash blind-spot diagnostic (#741/#824's env-sanitizing
  # variant, filed after run 47783607577): a test that runs its target as
  # `env -i PATH=... bash "$SCRIPT"` strips kcov's child instrumentation
  # (SHELL_COVERAGE_BASH is never consulted and env -i clears whatever
  # kcov propagates through the environment), so the suite's target body
  # reads as unmeasured in the merged report while every case in it
  # passes. The gate cannot see through env -i after the fact, so it
  # warns instead: any test file whose executable lines contain a child
  # invocation spelling `bash "..."` on the same command line as env -i
  # is named on stderr so the blind spot is greppable from the CI log.
  # Comments are stripped first so a file that merely documents the
  # pattern (as the converted suites do) is not flagged. Not a failure -
  # the decision to convert a suite to "${SHELL_COVERAGE_BASH:-bash}"
  # belongs to the suite's author, and legitimate `bash "$x"` uses that
  # are NOT behind env -i (e.g. `PIP_COMPILE=... bash "$SCRIPT"`, which
  # keeps the environment and stays visible to kcov) are deliberately
  # not matched.
  if sed 's/#.*$//' "$tfile" | grep -Eq 'env -i.*bash[[:space:]]+"'; then
    echo "NOTE (env-i-bash-blindspot): $tfile invokes a child via 'env -i ... bash \"...\"' - that child is invisible to this gate (kcov's child instrumentation is stripped by env -i and the SHELL_COVERAGE_BASH wrapper is bypassed). Convert the invocation to \"\${SHELL_COVERAGE_BASH:-bash}\" \"\$SCRIPT\" so the suite's target is measured; see test_workflow_failure_notify_failed_jobs.sh for the converted shape." >&2
  fi
done

if [ "$fail_count" -ne 0 ]; then
  echo
  echo "shell_coverage_gate: $fail_count/$total test(s) failed:" >&2
  for name in "${failed_names[@]}"; do
    echo "  - $name" >&2
  done
  exit 1
fi

# Merge per-test coverage into a single aggregate report. kcov writes
# each run's summary into <out>/<tname>/coverage.json, but the aggregate
# for gating purposes is kcov-merged/coverage.json. Newer kcov auto-
# creates the merged dir; older kcov needs an explicit --merge pass.
# kcov nests its report one level deeper than the output dir it is given
# (<out>/<exe-name>/coverage.json, and <merge-out>/<name>/coverage.json),
# so locate coverage.json with find instead of assuming a fixed path.
find_coverage_json() {
  find "$1" -type f -name coverage.json -print 2>/dev/null | sort | head -n1
}

merged_json="$(find_coverage_json "$out_dir/kcov-merged")"
if [ -z "$merged_json" ]; then
  # Explicit merge over every per-test dir; keep stderr for diagnostics.
  per_test_dirs=()
  for d in "$out_dir"/*/; do
    case "$d" in */kcov-merged/|*/children/) continue ;; esac
    per_test_dirs+=("${d%/}")
  done
  for d in "$children_dir"/*/; do
    [ -d "$d" ] && per_test_dirs+=("${d%/}")
  done
  "$kcov_bin" --merge "$out_dir/kcov-merged" "${per_test_dirs[@]}" \
    >"$out_dir/kcov-merge.stdout" 2>"$out_dir/kcov-merge.stderr" || true
  merged_json="$(find_coverage_json "$out_dir/kcov-merged")"
fi

if [ -z "$merged_json" ]; then
  # Degrade to a per-test summary rather than failing opaquely.
  merged_json="$(
    find "$out_dir" -type f -name coverage.json -not -path '*/kcov-merged/*' -print 2>/dev/null \
      | sort | tail -n1
  )"
fi

if [ -z "$merged_json" ] || [ ! -f "$merged_json" ]; then
  echo "shell_coverage_gate: kcov produced no coverage.json under $out_dir" >&2
  echo "--- kcov output tree ---" >&2
  find "$out_dir" -maxdepth 3 2>/dev/null | head -n 50 >&2
  for f in "$out_dir"/kcov-merge.stderr "$out_dir"/*/kcov.stderr; do
    [ -s "$f" ] && { echo "--- $f ---" >&2; head -n 20 "$f" >&2; }
  done
  exit 5
fi

# Parse percent_covered from coverage.json. Prefer python3's json
# module: kcov's "files" array (one "percent_covered" per instrumented
# file) is written BEFORE the top-level aggregate "percent_covered"
# field, so a naive grep that takes the *first* match silently reports
# one file's coverage (often 0.00 for an uninstrumented file) instead
# of the aggregate — see kubestellar/homebrew-tap#697 fallout, where
# this regressed the gate to "coverage 0.00% >= threshold 0%" passing
# silently on every run despite ~59% real aggregate coverage. Only
# fall back to grep if python3 is unavailable, and take the *last*
# match there (the top-level field is always written last).
percent="$(
  python3 - "$merged_json" <<'PY' 2>/dev/null || true
import json, sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
except Exception:
    sys.exit(0)
val = data.get("percent_covered")
if val is None:
    files = data.get("files") or []
    covered = sum(int(f.get("covered_lines", 0)) for f in files)
    total = sum(int(f.get("total_lines", 0)) for f in files)
    if total > 0:
        val = f"{100.0 * covered / total:.2f}"
if val is not None:
    print(val)
PY
)"

if [ -z "$percent" ]; then
  percent="$(
    grep -o '"percent_covered"[[:space:]]*:[[:space:]]*"[0-9.]*"' "$merged_json" \
      | tail -n1 \
      | sed 's/.*"\([0-9.]*\)".*/\1/'
  )"
fi

if [ -z "$percent" ]; then
  echo "shell_coverage_gate: could not parse percent_covered from $merged_json" >&2
  exit 5
fi

# Integer comparison — round percent down to floor so a 79.9 doesn't
# sneak past an 80 threshold. Use awk so we don't depend on bc.
percent_floor="$(awk -v p="$percent" 'BEGIN { printf "%d", p }')"

emit_ci_summary SHELL_COVERAGE_SUMMARY \
  percent_covered:str="$percent" \
  threshold="$threshold" \
  tests="$total" \
  report:str="$merged_json"

aggregate_ok=1
if [ "$percent_floor" -lt "$threshold" ]; then
  echo "shell_coverage_gate: coverage $percent% is below threshold $threshold%" >&2
  aggregate_ok=0
fi

# ---- Per-file floors and membership (console-kb#4149 option B) ----
# Two failure shapes the aggregate cannot see (see the header's
# "Per-file floors" paragraph): a file whose measured percentage fell
# below its floor-table entry while the rest of the tree climbed, and
# a production script that vanished from the merged report (an
# un-executed file drops out of kcov's execution-discovered file set
# instead of reading 0%) or whose floor-table entry went stale after a
# deletion. Both fail with exit 2 with one "- <name> (<why>)" line per
# breach, never a silent denominator drop. --no-file-floors skips this
# block (diagnostics only; the CI invocation never passes it).
floors_breached=""
floors_unenumerated=""
if [ "$file_floors" -eq 1 ]; then
  if [ ! -f "$floors_file" ]; then
    echo "shell_coverage_gate: floor table not found: $floors_file" >&2
    exit 5
  fi
  # The parsed table: one "<basename>=<floor>" per line, comments and
  # blanks dropped.
  floor_entries="$(sed '/^[[:space:]]*#/d;/^[[:space:]]*$/d' "$floors_file")"
  # Per-file measured percentages keyed by basename, one "<name> <pct>"
  # line from the merged coverage.json's "files" array.
  per_file="$(python3 - "$merged_json" <<'PY' 2>/dev/null || true
import json, os, sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
except Exception:
    sys.exit(0)
for entry in data.get("files") or []:
    print(os.path.basename(entry.get("file", "")), entry.get("percent_covered", ""))
PY
)"
  # Membership, forward direction: every table entry must name an
  # existing production shell file. The tree the table is held to is
  # the scripts tree the gate measures ($floors_tree_root, default
  # $repo_root/scripts: top level, notify-modes/, patrol-modes/, minus
  # test_* files); SHELL_FILE_FLOORS_TREE overrides the root so the
  # suite can drive membership against fixture trees.
  floors_tree_root="${SHELL_FILE_FLOORS_TREE:-$repo_root/scripts}"
  tree_files="$(
    find "$floors_tree_root" \
         \( -path "$floors_tree_root/notify-modes" -o -path "$floors_tree_root/patrol-modes" \) -prune -o \
         -maxdepth 1 -type f -name '*.sh' -print 2>/dev/null
    find "$floors_tree_root/notify-modes" "$floors_tree_root/patrol-modes" \
         -maxdepth 1 -type f -name '*.sh' -print 2>/dev/null
  )"
  # shellcheck disable=SC2034  # tree_list is consumed by grep below
  tree_list="$tree_files"
  while IFS= read -r entry; do
    [ -n "$entry" ] || continue
    name="${entry%%=*}"
    floor="${entry##*=}"
    case "$name" in ''|*[!A-Za-z0-9._-]*) continue ;; esac
    case "$floor" in ''|*[!0-9]*) continue ;; esac
    if ! printf '%s\n' "$tree_files" | grep -qx ".*/${name}\$"; then
      floors_unenumerated="${floors_unenumerated}${name} (floor-table entry names no script under ${floors_tree_root})
"
      continue
    fi
    measured_pct="$(printf '%s\n' "$per_file" | awk -v n="$name" '$1 == n { print $2; exit }')"
    if [ -z "$measured_pct" ]; then
      floors_breached="${floors_breached}${name} (0.00 measured, floor ${floor}: no suite executed it, so kcov dropped it from the report)
"
      continue
    fi
    measured_floor_int="$(awk -v p="$measured_pct" 'BEGIN { printf "%d", p }')"
    if [ "$measured_floor_int" -lt "$floor" ]; then
      floors_breached="${floors_breached}${name} (${measured_pct}% measured < floor ${floor})
"
    fi
  done <<EOFLOORS
$(printf '%s\n' "$floor_entries")
EOFLOORS
  # Membership, reverse direction: a tree file the table does not
  # enumerate (a new production script landed without its floor).
  while IFS= read -r tfile; do
    [ -n "$tfile" ] || continue
    tname="$(basename "$tfile")"
    case "$tname" in
      # Sourced scaffolds, not production scripts: their coverage rides
      # the suites that source them under kcov (startup_failure_patrol-
      # helpers.sh, the issue #1213 split scaffold, joins test_lib.sh).
      test_lib.sh|startup_failure_patrol-helpers.sh|test_*) continue ;;
    esac
    if ! printf '%s\n' "$floor_entries" | grep -q "^[[:space:]]*${tname}="; then
      floors_unenumerated="${floors_unenumerated}${tname} (production script with no floor-table entry; add its floor)
"
    fi
  done <<EOFTREE
$tree_files
EOFTREE

  floor_count="$(printf '%s\n' "$floor_entries" | grep -c '=')"
  if [ -n "$floors_breached" ] || [ -n "$floors_unenumerated" ]; then
    emit_ci_summary SHELL_FILE_FLOORS_SUMMARY \
      status=fail \
      files="$floor_count" \
      below_floor_count="$(printf '%s' "$floors_breached" | grep -c . || true)" \
      unenumerated_count="$(printf '%s' "$floors_unenumerated" | grep -c . || true)"
    [ -n "$floors_breached" ] && {
      echo "shell_coverage_gate: per-file floor breaches:" >&2
      printf '%s\n' "$floors_breached" | sed '/^$/d;s/^/  - /' >&2
    }
    [ -n "$floors_unenumerated" ] && {
      echo "shell_coverage_gate: floor-table membership breaches:" >&2
      printf '%s\n' "$floors_unenumerated" | sed '/^$/d;s/^/  - /' >&2
    }
    exit 2
  fi
  emit_ci_summary SHELL_FILE_FLOORS_SUMMARY \
    status=pass \
    files="$floor_count"
fi

if [ "$aggregate_ok" -eq 0 ]; then
  exit 2
fi

echo "shell_coverage_gate: coverage $percent% >= threshold $threshold% (over $total test file(s))"
if [ "$file_floors" -eq 1 ]; then
  echo "shell_coverage_gate: per-file floors pass ($(printf '%s\n' "$floor_entries" | grep -c '=') files)"
fi
exit 0
