#!/usr/bin/env bash
# test_check_file_size_ratchet.sh - regression tests for
# scripts/check_file_size_ratchet.sh, the per-file line-count ceiling
# gate ported from kubestellar-mcp #1800 (issue #1213's second
# deliverable).
#
# The gate holds the hot-file ratchet: a manifest row names a file and
# its ceiling, a PR that pushes the file past the ceiling fails, and
# strict mode fails any over-800-line file whose row was deleted (the
# un-watch-by-deletion hole). These tests drive all three arms against
# fixture trees, plus the real manifest's coherence (every row names an
# existing file; the real tree passes in strict mode).
#
# Every gate invocation goes through "${SHELL_COVERAGE_BASH:-bash}" (the
# shell_coverage_gate.sh child wrapper, the #741 convention every suite
# that spawns its target uses — see test_brew_install_smoke.sh): the
# gate is a production script under scripts/, so the per-file floors
# only measure it when kcov instruments it as a child target rather
# than an untracked `bash "$GATE"` grandchild.
#
# Usage: scripts/test_check_file_size_ratchet.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
GATE="$REPO_ROOT/scripts/check_file_size_ratchet.sh"

make_work_dir

# --- over-ceiling: a file past its row fails, naming file and numbers ---
fx="$work_dir/over"
mkdir -p "$fx"
seq 1 12 > "$fx/hot.sh"
printf 'hot.sh 10\n' > "$fx/manifest.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest.txt" "$fx" 2>&1)
code=$?
assert_exit_code "over-ceiling exit" 1 "$code"
assert_contains "over-ceiling names the file" "$output" "hot.sh is 12 lines"
assert_contains "over-ceiling names the ceiling" "$output" "over its 10-line ceiling"
assert_grep "over-ceiling emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":1,"failures":1,"strict":"false"}$' \
  "over-ceiling arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"

# --- within-ceiling: a file at its row passes ---
seq 1 10 > "$fx/ok.sh"
printf 'ok.sh 10\n' > "$fx/manifest-ok.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-ok.txt" "$fx" 2>&1)
code=$?
assert_exit_code "within-ceiling exit" 0 "$code"
assert_contains "within-ceiling verdict" "$output" "file-size-ratchet: OK (1 row(s) checked"
assert_grep "within-ceiling emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":1,"failures":0,"strict":"false"}$' \
  "within-ceiling arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"

# --- missing file: a row naming a deleted file fails (split cleanup) ---
printf 'gone.sh 100\n' > "$fx/manifest-gone.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-gone.txt" "$fx" 2>&1)
code=$?
assert_exit_code "missing-file exit" 1 "$code"
assert_contains "missing-file message" "$output" "manifest row names a missing file"
assert_grep "missing-file emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":1,"failures":1,"strict":"false"}$' \
  "missing-file arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"

# --- strict: an unlisted over-default file fails; a listed one passes ---
# The strict walk scans <root>/scripts/ (the gate's real layout), so the
# fixture carries its hot file there - the honest shape, not a vacuous
# walk over a root with no scanned directories.
sx="$work_dir/strict"
mkdir -p "$sx/scripts"
seq 1 801 > "$sx/scripts/big.sh"
printf '' > "$sx/manifest-empty.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$sx/manifest-empty.txt" "$sx" --strict 2>&1)
code=$?
assert_exit_code "strict-unwatched exit" 1 "$code"
assert_contains "strict-unwatched message" "$output" "scripts/big.sh exceeds the 800-line default ceiling"
assert_grep "strict-unwatched emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":0,"failures":1,"strict":"true"}$' \
  "strict-unwatched arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"
printf 'scripts/big.sh 801\n' > "$sx/manifest-big.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$sx/manifest-big.txt" "$sx" --strict 2>&1)
code=$?
assert_exit_code "strict-listed exit" 0 "$code"
assert_grep "strict-listed emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":1,"failures":0,"strict":"true"}$' \
  "strict-listed arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line (strict must read true). Got: $output"

# --- the strict flag parses in any trailing position (the #1808 port) ---
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$sx/manifest-big.txt" --strict "$sx" 2>&1)
code=$?
assert_exit_code "flag-position exit" 0 "$code"

# --- strict: a docs/ markdown file over the default ceiling is watched ---
# The walk's docs/ extension (the docs/slo.md row): a hot markdown
# file under docs/ with no manifest row fails strict mode the same
# way an unlisted script does, so a doc cannot outgrow every size
# bound un-watched (slo.md was 1550 lines with no watcher when the
# extension landed). The fixture is its own root (not $sx, whose
# scripts/big.sh would collide with the docs finding), carrying the
# honest shape: a docs/ tree with one over-ceiling markdown file.
dx="$work_dir/strict-docs"
mkdir -p "$dx/docs"
seq 1 801 > "$dx/docs/big.md"
printf '' > "$dx/manifest-empty.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$dx/manifest-empty.txt" "$dx" --strict 2>&1)
code=$?
assert_exit_code "strict-docs-unwatched exit" 1 "$code"
assert_contains "strict-docs-unwatched message" "$output" "docs/big.md exceeds the 800-line default ceiling"
assert_grep "strict-docs-unwatched emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":0,"failures":1,"strict":"true"}$' \
  "strict-docs-unwatched arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"
printf 'docs/big.md 801\n' > "$dx/manifest-big.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$dx/manifest-big.txt" "$dx" --strict 2>&1)
code=$?
assert_exit_code "strict-docs-listed exit" 0 "$code"
assert_grep "strict-docs-listed emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":1,"failures":0,"strict":"true"}$' \
  "strict-docs-listed arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line (strict must read true). Got: $output"

# --- strict: an over-ceiling file in a scripts/ SUB-DIRECTORY is watched ---
# Issue #1251: the walk's port from kubestellar-mcp #1800 kept the
# original's "reaches scripts/lib at any depth (recursively)" comment
# but carried only its -maxdepth 1 find line, so an over-ceiling file
# under scripts/lib/ (the #1796 split shape the comment names) or any
# other scripts/ sub-directory passed strict mode clean - the
# directory-shaped un-watch the walk exists to catch. Red-first: this
# arm fails against the maxdepth-1 walk (exit 0, no finding). The
# fixture is its own root carrying one hot file at
# scripts/lib/big.sh, the kubestellar-mcp #1796 layout verbatim.
lx="$work_dir/strict-lib"
mkdir -p "$lx/scripts/lib"
seq 1 801 > "$lx/scripts/lib/big.sh"
printf '' > "$lx/manifest-empty.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$lx/manifest-empty.txt" "$lx" --strict 2>&1)
code=$?
assert_exit_code "strict-lib-unwatched exit" 1 "$code"
assert_contains "strict-lib-unwatched message" "$output" "scripts/lib/big.sh exceeds the 800-line default ceiling"
assert_grep "strict-lib-unwatched emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":0,"failures":1,"strict":"true"}$' \
  "strict-lib-unwatched arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"
printf 'scripts/lib/big.sh 801\n' > "$lx/manifest-big.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$lx/manifest-big.txt" "$lx" --strict 2>&1)
code=$?
assert_exit_code "strict-lib-listed exit" 0 "$code"
assert_grep "strict-lib-listed emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":1,"failures":0,"strict":"true"}$' \
  "strict-lib-listed arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line (strict must read true). Got: $output"

# --- strict: a nested mode sub-directory is watched too ---
# The same hole one level deeper: scripts/notify-modes/sub/big.sh is
# reachable only through a recursive walk of the mode directories, so
# the arm pins the second find line's recursion independently of the
# scripts/ walk (a future refactor that flattens the first find back
# to -maxdepth 1 keeps the mode trees watched).
mx="$work_dir/strict-mode-sub"
mkdir -p "$mx/scripts/notify-modes/sub"
seq 1 801 > "$mx/scripts/notify-modes/sub/big.sh"
printf '' > "$mx/manifest-empty.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$mx/manifest-empty.txt" "$mx" --strict 2>&1)
code=$?
assert_exit_code "strict-mode-sub-unwatched exit" 1 "$code"
assert_contains "strict-mode-sub-unwatched message" "$output" "scripts/notify-modes/sub/big.sh exceeds the 800-line default ceiling"
assert_grep "strict-mode-sub-unwatched emits the fail record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"fail","rows":0,"failures":1,"strict":"true"}$' \
  "strict-mode-sub-unwatched arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line. Got: $output"
printf 'scripts/notify-modes/sub/big.sh 801\n' > "$mx/manifest-big.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$mx/manifest-big.txt" "$mx" --strict 2>&1)
code=$?
assert_exit_code "strict-mode-sub-listed exit" 0 "$code"
assert_grep "strict-mode-sub-listed emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":1,"failures":0,"strict":"true"}$' \
  "strict-mode-sub-listed arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line (strict must read true). Got: $output"

# --- the real tree: the committed manifest passes in strict mode ---
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$REPO_ROOT/.github/file-size-ratchet.txt" --strict 2>&1)
code=$?
assert_exit_code "real-tree strict exit" 0 "$code"
assert_grep "real-tree strict emits the pass record" "$output" \
  '^FILE_SIZE_RATCHET_SUMMARY: {"status":"pass","rows":[0-9][0-9]*,"failures":0,"strict":"true"}$' \
  "real-tree arm: missing/wrong FILE_SIZE_RATCHET_SUMMARY: line (rows derive from the live manifest). Got: $output"

# --- the real manifest names no missing file ---
while IFS= read -r row; do
  case "$row" in ''|'#'*) continue ;; esac
  path="${row%% *}"
  if [ ! -f "$REPO_ROOT/$path" ]; then
    fail "real-manifest row exists ($path)" \
      "the manifest row names a file that does not exist: $path"
  fi
done < "$REPO_ROOT/.github/file-size-ratchet.txt"

# --- usage errors: 0 and 4 arguments exit 2 with the usage line ---
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" 2>&1)
code=$?
assert_exit_code "no-args usage exit" 2 "$code"
assert_contains "no-args usage message" "$output" "<manifest> [repo-root] [--strict]"
assert_not_contains "no-args usage emits no record" "$output" "FILE_SIZE_RATCHET_SUMMARY"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-ok.txt" "$fx" extra --strict 2>&1)
code=$?
assert_exit_code "too-many-args usage exit" 2 "$code"
assert_contains "too-many-args usage message" "$output" "<manifest> [repo-root] [--strict]"

# --- three positional arguments exit 2 in the parser's else arm ---
# Four arguments trip the pre-loop "$# -gt 3" guard, so they never
# reach the in-loop third-positional rejection below; only the
# three-positional shape (manifest + root + one extra non-flag word)
# drives it. The arm is the gate's last line of defense against a
# silent fourth-position positional being absorbed as a root.
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-ok.txt" "$fx" extra 2>&1)
code=$?
assert_exit_code "three-positional-args usage exit" 2 "$code"
assert_contains "three-positional-args usage message" "$output" "<manifest> [repo-root] [--strict]"

# --- flags-only arguments leave the manifest unset: usage exit 2 ---
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" --strict --strict 2>&1)
code=$?
assert_exit_code "flags-only usage exit" 2 "$code"
assert_contains "flags-only usage message" "$output" "<manifest> [repo-root] [--strict]"

# --- a missing manifest file exits 2 naming it ---
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/no-such-manifest.txt" "$fx" 2>&1)
code=$?
assert_exit_code "missing-manifest exit" 2 "$code"
assert_contains "missing-manifest message" "$output" "manifest not found: $fx/no-such-manifest.txt"

# --- malformed rows: a path-only row and a non-integer ceiling fail ---
printf 'lonely.sh\n' > "$fx/manifest-lonely.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-lonely.txt" "$fx" 2>&1)
code=$?
assert_exit_code "malformed-row exit" 1 "$code"
assert_contains "malformed-row message" "$output" "malformed row (need '<path> <max-lines>'): lonely.sh"
printf 'hot.sh ten\n' > "$fx/manifest-ten.txt"
output=$("${SHELL_COVERAGE_BASH:-bash}" "$GATE" "$fx/manifest-ten.txt" "$fx" 2>&1)
code=$?
assert_exit_code "non-integer-ceiling exit" 1 "$code"
assert_contains "non-integer-ceiling message" "$output" "ceiling is not a positive integer: hot.sh ten"

finish "check_file_size_ratchet"
