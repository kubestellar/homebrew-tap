#!/usr/bin/env bash
# verify_release_health.sh — operationalizes the "Detecting a Broken Release"
# and "Immediate Triage" steps of ../runbooks/formula-rollback.md into a single
# command: fetch every formula and report the last commit that touched it, so
# a triager doesn't have to run `brew fetch`/`git log` by hand for each one.
#
# This is a local safeguard script, not a scheduled job: no exporter, metrics
# backend, or external data flow is added, and it is not wired into CI here
# (adding it to a workflow requires `workflows` permission this script does
# not assume). Run it manually, or from a workflow a maintainer wires up.
#
# Usage: scripts/verify_release_health.sh [formula-name ...]
#   With no arguments, checks every Formula/*.rb in the repo.
#
# Homebrew resolves formula arguments by name, not by file path: the
# Formulary has refused path arguments ("Loading formulae from paths or
# URLs is not supported; use a formula name.") since its "Require
# explicit private package source loading" change of 2026-11-09, so a
# `brew fetch --formula "$REPO_ROOT/Formula/<name>.rb"` invocation loads
# nothing on a current Homebrew (issue #1218). The script therefore
# registers this checkout as the local tap (`brew tap kubestellar/tap
# "$REPO_ROOT"`, the two-argument form that accepts any git transport)
# and fetches each formula through its tap-qualified name, the same
# form every other brew command in runbooks/formula-rollback.md uses.
#
# Exit status: 0 if every checked formula fetched successfully, 1 otherwise.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FORMULA_DIR="$REPO_ROOT/Formula"
TAP_NAME="${TAP_NAME:-kubestellar/tap}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"
# shellcheck source=scripts/lib_formula_iter.sh
. "$REPO_ROOT/scripts/lib_formula_iter.sh"

if ! command -v brew >/dev/null 2>&1; then
  echo "verify_release_health.sh: 'brew' is not on PATH — install Homebrew first." >&2
  exit 2
fi

# Register this checkout as the local tap so the name-form fetches below
# resolve (Homebrew cannot fetch "kubestellar/tap/<name>" from a checkout
# it has never tapped). The two-argument `brew tap <name> <dir>` form
# clones through any transport git handles, a local path included; a
# failure here is tolerated only when the tap is already registered
# pointing somewhere (the fetch itself will then either work or name the
# real problem), and hard-fails otherwise, so the script never reports a
# formula as broken because its own registration step failed.
if ! brew tap "$TAP_NAME" "$REPO_ROOT" >/dev/null 2>&1; then
  if ! brew tap-info "$TAP_NAME" >/dev/null 2>&1; then
    echo "verify_release_health.sh: could not register '$TAP_NAME' from '$REPO_ROOT' (brew tap failed and no tap of that name is registered); see the message above." >&2
    exit 2
  fi
  echo "verify_release_health.sh: 'brew tap $TAP_NAME $REPO_ROOT' failed; continuing against the already-registered tap of that name." >&2
fi

if [ "$#" -gt 0 ]; then
  formulae=("$@")
else
  formulae=()
  while IFS= read -r name; do
    formulae+=("$name")
  done < <(list_formula_names "$FORMULA_DIR")
fi

overall_status=0
formula_count=0
failed_count=0

for name in "${formulae[@]}"; do
  path="$FORMULA_DIR/${name}.rb"
  echo "== ${name} =="
  formula_count=$((formula_count + 1))

  if [ ! -f "$path" ]; then
    echo "  SKIP: no such formula file: $path"
    overall_status=1
    failed_count=$((failed_count + 1))
    continue
  fi

  last_commit="$(git -C "$REPO_ROOT" log -1 --format='%h %ad %s' --date=short -- "$path" 2>/dev/null)"
  echo "  last commit: ${last_commit:-<unknown>}"

  fetch_output="$(brew fetch --formula "$TAP_NAME/$name" 2>&1)"
  fetch_rc=$?
  if [ "$fetch_rc" -eq 0 ]; then
    echo "  fetch: OK"
  else
    echo "  fetch: FAILED (see below)"
    printf '%s\n' "$fetch_output" | sed 's/^/    /'
    overall_status=1
    failed_count=$((failed_count + 1))
  fi
done

# Single-line JSON summary for CI-log observability via the shared
# lib_emit_summary.sh emitter (the same contract as VALIDATE_FORMULAE_SUMMARY:
# in validate_formulae.py): stdout-only, no exporter, no external data flow,
# no unbounded labels — just bounded integer counts so a future caller
# (manual or CI) can grep a structured pass/fail record instead of parsing
# the free-text output above.
if [ "$failed_count" -eq 0 ]; then
  status="pass"
else
  status="fail"
fi
emit_ci_summary VERIFY_RELEASE_HEALTH_SUMMARY \
  status="$status" formula_count="$formula_count" failed_count="$failed_count"

exit "$overall_status"
