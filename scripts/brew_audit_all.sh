#!/usr/bin/env bash
# brew_audit_all.sh — run `brew audit --strict` against every formula,
# extracted from brew-ci.yml's "brew audit --strict (all formulae)" step.
#
# Matches the run-step's original semantics under GitHub Actions' default
# `bash -e` behavior for `run:` blocks: a genuine failure stops the loop
# and this script exits with the failing formula's own exit code as soon
# as one `brew audit` call fails, without printing that formula's
# `::endgroup::` marker or auditing any later formula.
#
# Known false positive (see issue #513): every stable (non-nightly)
# version bump trips Homebrew's `redundant_version` strict-audit rule
# ("`version X.Y.Z` is redundant with version scanned from URL"), because
# GoReleaser's `brews` template always writes an explicit `version` line
# even though it is inferable from the tag in the download URL. When that
# is the *only* problem `brew audit --strict` reports for a formula, it is
# treated as non-fatal here (logged as an `::warning::` instead) so the
# audit stays strict for every other regression class. Any other finding
# — alone or alongside the redundant-version one — still fails the script.
#
# Usage: scripts/brew_audit_all.sh
#   FORMULA_DIR - directory of *.rb formulae (default: <repo root>/Formula)
#   TAP_NAME    - tap prefix passed to `brew audit` (default: kubestellar/tap)
#
# Exit status: 0 if every formula audits clean or only trips the known
# redundant-version false positive; otherwise the exit code of the first
# failing `brew audit --strict` call.
#
# Structured output: the final line is always a grep-friendly
# `BREW_AUDIT_SUMMARY: {...}` record (formula_count/warned_count/
# failed_formula), mirroring the VALIDATE_FORMULAE_SUMMARY:/BREW_CI_SUMMARY:/
# FUZZ_SUMMARY: pattern used elsewhere in this repo — this step previously
# had no aggregate outcome record, only per-formula ::group:: blocks. The
# line is emitted via the shared scripts/lib_emit_summary.sh, so the
# failed_formula string is JSON-escaped rather than interpolated raw.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FORMULA_DIR="${FORMULA_DIR:-$REPO_ROOT/Formula}"
TAP_NAME="${TAP_NAME:-kubestellar/tap}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"
# shellcheck source=scripts/lib_formula_iter.sh
. "$REPO_ROOT/scripts/lib_formula_iter.sh"

# Matches brew audit --strict's `* ` problem-line bullets, e.g.:
#   * Stable: `version 0.9.15` is redundant with version scanned from URL
REDUNDANT_VERSION_PATTERN='is redundant with version scanned from URL'

formula_count=0
warned_count=0

# The brew audit call is stdin-redirected away from the loop's input for
# the same reason brew_install_smoke.sh, brew_test_installed.sh and
# brew_untap_self.sh redirect theirs (#1048, #1057, issue #1303): the
# while-read's stdin is the process-substitution pipe carrying the
# formula names, and a brew child that reads stdin drains that pipe so
# the loop stops after the FIRST formula, green - BREW_AUDIT_SUMMARY
# reports formula_count:1 of 3 and two formulae are never audited.
# Command substitution does NOT detach the child's stdin from the
# loop's pipe (the `$(...)` child inherits it; verified on #1303 with
# the same stdin-draining stub the sibling suites use), so the guard
# belongs here too. Live runners have not shown a draining
# `brew audit` (every brew-ci run reports formula_count:3), but that
# is an untested property of the runner's brew, not a contract - the
# same reasoning #1057 rejected when it hardened brew_untap_self.sh.
# `</dev/null` gives the child an empty stdin instead of the loop's,
# so the loop's iteration count no longer depends on it.
while IFS= read -r name; do
  formula_count=$((formula_count + 1))
  echo "::group::brew audit --strict $TAP_NAME/$name"

  output="$(brew audit --strict "$TAP_NAME/$name" </dev/null 2>&1)"
  exit_code=$?
  printf '%s\n' "$output"

  if [ "$exit_code" -eq 0 ]; then
    echo "::endgroup::"
    continue
  fi

  problem_lines="$(printf '%s\n' "$output" | grep -c '^\s*\*\s')"
  if [ "$problem_lines" -eq 1 ] \
    && printf '%s\n' "$output" | grep -q "$REDUNDANT_VERSION_PATTERN"; then
    echo "::warning::$TAP_NAME/$name: ignoring known redundant_version false positive (see issue #513)"
    echo "::endgroup::"
    warned_count=$((warned_count + 1))
    continue
  fi

  # failed_formula:str — the stem is caller-controlled, so force the JSON
  # string type even for a stem that looks numeric (or is literally "null").
  emit_ci_summary BREW_AUDIT_SUMMARY status=fail \
    formula_count="$formula_count" warned_count="$warned_count" failed_formula:str="$name"
  exit "$exit_code"
done < <(list_formula_names "$FORMULA_DIR")

emit_ci_summary BREW_AUDIT_SUMMARY status=pass \
  formula_count="$formula_count" warned_count="$warned_count" failed_formula=null
