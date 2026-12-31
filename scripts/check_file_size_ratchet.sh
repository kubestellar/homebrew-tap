#!/bin/bash
# scripts/check_file_size_ratchet.sh
#
# Per-file line-count ceiling for the repository's hot files: scripts,
# test suites and runbooks. Hot files accrete one mode/section per
# landing, become the hottest merge surface in the repo, get split by
# hand, and immediately start regrowing (the split-regrow-resplit loop
# the gate proposal on issue #1611's fold comment documented across 11
# instances in 5 repos; this repository's own
# runbooks/mcp-server-operations/ci-incidents-and-escalation.md
# regrew past its own split size within six days). This ratchet makes
# the 12th instance impossible to merge unnoticed: a PR that pushes a
# listed file past its recorded ceiling fails here, in the battery that
# already runs.
#
# Contract (the accepted ratchet shape, per the jscpd and
# coverage-ratchet rulings):
#   - ceilings may be LOWERED at any time (a split lowers its own
#     ceiling in the same PR);
#   - a ceiling may never be RAISED without shrinking the file first;
#   - raising a ceiling by deleting the manifest row instead is caught
#     by --strict mode: every file that already exceeds the
#     would-be-default ceiling (see DEFAULT_CEILING) must stay listed.
#
# Usage:
#   scripts/check_file_size_ratchet.sh <manifest> [repo-root] [--strict]
#
# Manifest format (one row per watched file):
#   <path-relative-to-repo-root> <max-lines>
# Lines beginning with # and blank lines are ignored.
#
# Exit codes: 0 pass, 1 any over-ceiling or manifest defect, 2 usage.
#
# Structured output: every post-argument exit path prints exactly one
# bounded `FILE_SIZE_RATCHET_SUMMARY: {status,rows,failures,strict}`
# line via scripts/lib_emit_summary.sh (the bash owner of the shared
# '<PREFIX>: {json}' CI summary contract, kubestellar/homebrew-tap#577)
# and, when $GITHUB_STEP_SUMMARY is set, its markdown table. The
# rows/failures integers are the exact quantities the pass/fail
# decision compares and strict records whether the completeness arm
# ran (the runbook's seed-race triage keys on the pair; the
# usage-error exits carry no record because they name no manifest).
# Before this, the gate's only outcome records were the free-text
# `file-size-ratchet: ...` lines, so a reader grepping `SUMMARY:`
# across the `unit tests + drift check` job log got every sibling
# gate's record and a gap here - the jscpd ratchet's #828 shape, one
# gate later. Stdout/$GITHUB_STEP_SUMMARY-only: no exporter, metrics
# backend, or off-box data flow, and no unbounded label values
# (status is pass/fail; strict is true/false).

set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 3 ]; then
  echo "Usage: $0 <manifest> [repo-root] [--strict]" >&2
  exit 2
fi

# Argument parsing (#1808): the strict flag is accepted in ANY trailing
# position and the optional repo root is the first non-flag argument
# after the manifest, so the documented two-argument form
# `<manifest> --strict` behaves exactly like `<manifest> <root> --strict`.
# The original positional parser bound the root to $2 and the flag to
# $3, so `<manifest> --strict` set the repo root to the literal string
# `--strict` (every row then failed as "names a missing file", a red
# herring naming every watched file) while STRICT stayed false - the
# completeness arm that catches a hot file being un-watched by deleting
# its manifest row silently never ran in that form. Positionally
# independent parsing makes all documented shapes equivalent without
# changing the manifest format, the exit codes, or the default-root
# resolution (still the checker's own repo when no root is passed).
MANIFEST=""
EXPLICIT_ROOT=""
STRICT="false"
for arg in "$@"; do
  case "$arg" in
    --strict|strict)
      STRICT="true"
      ;;
    *)
      if [ -z "$MANIFEST" ]; then
        MANIFEST="$arg"
      elif [ -z "$EXPLICIT_ROOT" ]; then
        EXPLICIT_ROOT="$arg"
      else
        echo "Usage: $0 <manifest> [repo-root] [--strict]" >&2
        exit 2
      fi
      ;;
  esac
done
if [ -z "$MANIFEST" ]; then
  echo "Usage: $0 <manifest> [repo-root] [--strict]" >&2
  exit 2
fi
REPO_ROOT="${EXPLICIT_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$(cd "$(dirname "$0")" && pwd)/lib_emit_summary.sh"

if [ ! -f "$MANIFEST" ]; then
  echo "file-size-ratchet: manifest not found: $MANIFEST" >&2
  exit 2
fi

# The seed ceiling for a file nobody listed yet. High enough that only
# genuinely hot files trip it (the battery's median suite is ~200
# lines; the largest non-hot script is 389), low enough that a new
# 1000-line landing cannot arrive unlisted in strict mode.
DEFAULT_CEILING=800

FAILURES=0
ROWS=0

is_number() {
  case "${1:-}" in
    ''|*[!0-9]*) return 1 ;;
    *) return 0 ;;
  esac
}

manifest_fail() {
  echo "file-size-ratchet: $1" >&2
  FAILURES=$((FAILURES + 1))
}

# mapfile + for rather than `while read ... done < "$MANIFEST"`: both loop
# shapes read the same rows (a manifest without a trailing newline included
# - mapfile keeps the unterminated final line, matching the old `|| [ -n
# "$line" ]` guard), but kcov's bash instrumentation cannot attribute a
# `done < <file>` redirect to the loop it closes, so the while-read shape
# left the closing line permanently uncovered in the per-file floors the
# shell coverage gate enforces (the #741/#824 attribution family). The
# for-over-mapfile shape has no closing redirect line to lose.
mapfile -t manifest_rows < "$MANIFEST"
for line in "${manifest_rows[@]}"; do
  # Strip comments and blank lines.
  case "$line" in
    ''|'#'*) continue ;;
  esac
  path="$(echo "$line" | awk '{print $1}')"
  ceiling="$(echo "$line" | awk '{print $2}')"

  if [ -z "$path" ] || [ -z "$ceiling" ]; then
    manifest_fail "malformed row (need '<path> <max-lines>'): $line"
    continue
  fi
  if ! is_number "$ceiling"; then
    manifest_fail "ceiling is not a positive integer: $line"
    continue
  fi
  ROWS=$((ROWS + 1))

  target="$REPO_ROOT/$path"
  if [ ! -f "$target" ]; then
    manifest_fail "manifest row names a missing file (remove or repoint the row after a split): $path"
    continue
  fi

  actual=$(wc -l < "$target")
  if [ "$actual" -gt "$ceiling" ]; then
    echo "::error file=$path::file-size-ratchet: $path is $actual lines, over its $ceiling-line ceiling (split the file and lower the ceiling in the same PR, or move content out)"
    FAILURES=$((FAILURES + 1))
  fi
done

# Strict mode: every sizeable file in the watched classes must be
# listed, so deleting a manifest row cannot silently un-watch a hot
# file (the ratchet-only-tightens rule, the same completeness arm
# check-go-ratchet-completeness.sh enforces for coverage). The walk
# reaches scripts/lib at any depth (recursively): a split that moves
# a hot file's bulk into a sub-directory - the #1796 patrol split
# moved 2472 of the 2871-line entry into scripts/lib/ - must not
# leave the moved files un-watched, the directory-shaped equivalent
# of deleting the row.
# strict_hot_files — print every file in the watched classes whose line
# count exceeds DEFAULT_CEILING, relative to $REPO_ROOT. A named function
# rather than an inline `{ ... }` group inside the process substitution
# below: kcov's bash instrumentation traces the function body a
# single-line `< <(func)` call execs, but cannot attribute a multi-line
# group opened on a `done < <({` line (the same #741/#824 attribution
# family the mapfile comment above records), which left the whole strict
# walk permanently uncovered in the per-file floors the shell coverage
# gate enforces. The walk keeps the same wc filter; only the scripts
# find's reach changed (recursive, issue #1248).
strict_hot_files() {
  # The tap's layout: suites are top-level scripts/test_*.sh (the
  # issue #1213 split keeps the family parts there), mode bodies
  # live under scripts/notify-modes/ and scripts/patrol-modes/, and
  # the runbooks carry their own hot files.
  # The scripts walk is recursive (issue #1248): the original port
  # kept kubestellar-mcp's comment promising a recursive reach but
  # dropped the recursive find line while keeping -maxdepth 1 on the
  # top-level scan, so an over-800-line file under scripts/lib/ or
  # any nested mode directory was invisible to the completeness arm -
  # the un-watch-by-deletion hole one directory deeper. One recursive
  # find covers every scripts/ sub-directory, so the separate
  # notify-modes/patrol-modes line is gone too (the recursive walk
  # reaches those directories; keeping both would report the same
  # file twice).
  # `|| true` per find (not just 2>/dev/null): a watched directory that does
  # not exist makes find exit 1, and under `set -euo pipefail` an un-guarded
  # failure inside the piped group would kill the walk mid-stream - the
  # process-substitution call site ignores exit statuses, but the function
  # must also be safe to invoke directly (the regression suite does).
  {
    find "$REPO_ROOT/scripts" -type f \( -name '*.sh' -o -name '*.py' -o -name '*.mjs' \) 2>/dev/null || true
    find "$REPO_ROOT/runbooks" -type f -name '*.md' 2>/dev/null || true
    find "$REPO_ROOT/docs" -type f -name '*.md' 2>/dev/null || true
    # The workflows watch (the alert-canary.yml row): every file under
    # .github/workflows/ is a CI surface whose growth has the same
    # collision cost a hot script's does (each detector-window landing
    # appends a step and grows the canary file by ~130 lines), and no
    # other gate bounds a workflow file's size. Anchored to .yml only:
    # composite actions under .github/actions/ are pushable from any
    # lane and stay outside this walk until a row asks for them.
    find "$REPO_ROOT/.github/workflows" -type f -name '*.yml' 2>/dev/null || true
  } | while IFS= read -r f; do
    lines=$(wc -l < "$f")
    [ "$lines" -gt "$DEFAULT_CEILING" ] && echo "${f#"$REPO_ROOT"/}"
  done
}

if [ "$STRICT" = "true" ]; then
  LISTED_PATHS="$(awk '!/^($|#)/ {print $1}' "$MANIFEST")"
  # mapfile + for for the same reason as the manifest loop above: a
  # `done < <(...)` closing redirect is the one line kcov's bash
  # instrumentation cannot attribute when the script runs behind the
  # coverage gate's child wrapper, so the while-read shape pinned it
  # at 0 hits however many strict runs exercised it.
  mapfile -t hot_files < <(strict_hot_files)
  for hot in "${hot_files[@]}"; do
    [ -z "$hot" ] && continue
    if ! grep -qx "$hot" <<< "$LISTED_PATHS"; then
      echo "::error file=$hot::file-size-ratchet (strict): $hot exceeds the ${DEFAULT_CEILING}-line default ceiling but has no manifest row (a hot file cannot be un-watched by deleting its row)"
      FAILURES=$((FAILURES + 1))
    fi
  done
fi

if [ "$FAILURES" -gt 0 ]; then
  echo "file-size-ratchet: $FAILURES failure(s) across $ROWS manifest row(s)" >&2
  emit_ci_summary FILE_SIZE_RATCHET_SUMMARY \
    status="fail" rows="$ROWS" failures="$FAILURES" strict:str="$STRICT"
  exit 1
fi

echo "file-size-ratchet: OK ($ROWS row(s) checked, all within ceiling)"
emit_ci_summary FILE_SIZE_RATCHET_SUMMARY \
  status="pass" rows="$ROWS" failures="$FAILURES" strict:str="$STRICT"
