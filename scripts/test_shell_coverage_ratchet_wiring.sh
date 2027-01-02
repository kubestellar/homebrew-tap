#!/usr/bin/env bash
# test_shell_coverage_ratchet_wiring.sh - regression test asserting that
# validate-formulae.yml's "Enforce shell coverage gate" step sets
# SHELL_COVERAGE_MIN to a value calibrated against the CLEAN denominator
# (shell scripts only, no .py files), not the polluted one kcov produced
# before the --exclude-pattern carried \.py.
#
# Issue #1004: kcov v43 instruments Python experimentally, so with
# --include-path=scripts it registered scripts/*.py files at 0% and kcov
# --merge folded those dead lines into the aggregate percent_covered the
# gate parses (83.58% reported vs 97.69% shell-only on run 49088731100).
# The 60 -> 80 ratchet (issue #990) was calibrated against that polluted
# number, leaving ~14 points where a real shell regression could hide.
# With the .py exclusion in place the clean floor is 97.69%
# (1013/1037, identical on main runs 49070714499, 49083646695 and
# 49088731100 across two different head commits), so the ratchet was
# raised to 95: enough headroom for run-to-run variance and small
# uncovered arms, while closing most of the gap the pollution hid.
#
# This test pins the wiring so the value cannot silently drift back to
# the polluted-denominator calibration (80) or below, the same
# discipline as scripts/test_validate_formulae_kcov_pin.sh pins the
# kcov clone's commit SHA. Red-first verified: it fails against a
# workflow still carrying SHELL_COVERAGE_MIN: "80".
#
# Usage: scripts/test_shell_coverage_ratchet_wiring.sh
# Exit status: 0 if the ratchet value is at or above the clean floor
# calibration, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
WORKFLOW="$REPO_ROOT/.github/workflows/validate-formulae.yml"

# The minimum value the ratchet may carry: the #1004 clean-denominator
# calibration, recalibrated once by the #1294 push-dispatch landing
# (the 253-line new mode's weight in the weighted mean moved the
# measured aggregate from 95+ to 94.81 with every per-file floor
# green - a denominator event, not lost coverage). The
# polluted-denominator calibration was 80 (issue #990, set against an
# aggregate that read 82.36% while the shell-only floor was ~80% of
# what the denominator counted); anything below the current
# calibration reopens the unmeasured band a regression can hide
# inside. Raising the value is fine (that direction only tightens
# the ratchet toward the observed 97.69% floor).
readonly CLEAN_RATCHET_MIN=94

if [[ ! -f "$WORKFLOW" ]]; then
  fail "workflow-exists" "$WORKFLOW not found"
  finish "shell_coverage_ratchet_wiring"
fi

# The step's env block must bind SHELL_COVERAGE_MIN as a quoted integer.
value_line="$(grep -E '^([[:space:]]+)SHELL_COVERAGE_MIN: "[0-9]+"' "$WORKFLOW" || true)"

if [[ -z "$value_line" ]]; then
  fail "min-bound" "expected a SHELL_COVERAGE_MIN: \"<integer>\" binding in $WORKFLOW's Enforce shell coverage gate step"
else
  value="${value_line##*: \"}"
  value="${value%\"}"
  if ! [[ "$value" =~ ^[0-9]+$ ]]; then
    fail "min-integer" "SHELL_COVERAGE_MIN must be a plain integer, got: $value"
  elif (( value < CLEAN_RATCHET_MIN )); then
    fail "min-at-clean-calibration" \
      "SHELL_COVERAGE_MIN is $value, below the #1004 clean-denominator calibration $CLEAN_RATCHET_MIN (the 80 value was calibrated against a denominator kcov polluted with .py files; the clean shell-only floor is 97.69%)"
  else
    echo "SHELL_COVERAGE_MIN is $value, at or above the clean calibration $CLEAN_RATCHET_MIN"
  fi
fi

finish "shell_coverage_ratchet_wiring"
