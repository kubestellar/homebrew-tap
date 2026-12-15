#!/usr/bin/env python3
"""Mode-arm lockstep gate for the two dispatch scripts.

The class has fired in this repository's siblings and is parked as the
console-marketplace#1379 gate proposal: a per-repo dispatch script
(``scripts/workflow_failure_notify.sh``,
``scripts/startup_failure_patrol.sh``) grows one ``case`` arm per
finding-PR, and every landing must edit three lockstep sites - the
``case "$mode"`` arm, the unknown-mode error string that names every
mode, and the suite's per-mode section. The suites spot-check the
error string by name (3 of 11 names in the notify suites, 1 of 5 in
the patrol suite), so a new arm that forgets its error-string name
passes every existing test. This gate derives the arm set from the
script's own ``case`` block and compares it to the error string in
both directions: a missing name fails, and a stale name for a removed
arm fails too.

The arm parser is the same line-structured, nested-case-aware walk
``scripts/check_workflow_mode_env.py`` uses for ``require`` calls
(that gate's ``mode_requires``), reduced to arm names only: an arm
opens at ``  mode-name)`` and closes at the next ``;;`` that closes no
nested ``case``; ``*)`` is the error arm, not a mode.

Stdout-only: one verdict line, no off-box data flow.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

MODE_ARM_RE = re.compile(r"^  ([a-z][a-z0-9-]*)\)$")
# The `*)` unknown-mode error arm: two-space-indented `*)` alone.
ERROR_ARM_RE = re.compile(r"^  \*\)$")
NESTED_CASE_OPEN_RE = re.compile(r"^\s+case\b")
NESTED_CASE_CLOSE_RE = re.compile(r"^\s+esac\b")
ARM_CLOSE_RE = re.compile(r"^\s+;;")

# The unknown-mode error string: `expected name|name|...` inside the
# `*)` arm's echo line. Anchored to the literal prefix both scripts
# carry so a second, unrelated `expected` word cannot match.
ERROR_STRING_RE = re.compile(r"unknown mode '\$mode' \(expected ([a-z0-9|-]+)\)")

DISPATCH_SCRIPTS = (
    "scripts/workflow_failure_notify.sh",
    "scripts/startup_failure_patrol.sh",
)


def mode_arms(script_text: str) -> list[str]:
    """Every mode arm name of the script's ``case "$mode"`` dispatch, in order.

    Mirrors check_workflow_mode_env.mode_requires's line-structured walk:
    an arm opens at a two-space-indented ``name)`` line and closes at the
    first ``;;`` that closes no nested ``case`` (a nested case's own
    ``;;`` may sit alone on its own line and must not end the outer arm
    early). The ``*)`` error arm is not a mode.
    """
    arms: list[str] = []
    current: str | None = None
    in_dispatch = False
    depth = 0
    for line in script_text.splitlines():
        if not in_dispatch:
            if line == 'case "$mode" in':
                in_dispatch = True
            continue
        if ERROR_ARM_RE.match(line):
            # The `*)` error arm ends the dispatch; arms after it would
            # be unreachable shell, so stop rather than vouch for them.
            # (It is matched before MODE_ARM_RE because `*` is not a
            # [a-z] name and the name regex would skip the line, let
            # the walker resume at the arm's `;;`, and vouch for any
            # trailing arms - the exact false modes this stop rule
            # exists to prevent.)
            break
        arm = MODE_ARM_RE.match(line)
        if arm:
            name = arm.group(1)
            current = name
            arms.append(name)
            depth = 0
            continue
        if NESTED_CASE_OPEN_RE.match(line):
            depth += 1
            continue
        if NESTED_CASE_CLOSE_RE.match(line):
            depth = max(0, depth - 1)
            continue
        if depth == 0 and ARM_CLOSE_RE.match(line):
            current = None
            continue
    return arms


def error_string_modes(script_text: str) -> list[str]:
    """The mode names the unknown-mode error string claims, in order."""
    match = ERROR_STRING_RE.search(script_text)
    if not match:
        return []
    return match.group(1).split("|")


def check_script(script_text: str, label: str) -> list[str]:
    """Both-direction lockstep violations for one script's text."""
    violations: list[str] = []
    arms = mode_arms(script_text)
    listed = error_string_modes(script_text)

    if not listed:
        violations.append(
            f"{label}: no unknown-mode error string found (expected the "
            f"`unknown mode '$mode' (expected ...)` line to name every mode)"
        )
        return violations
    if not arms:
        violations.append(
            f"{label}: no `case \"$mode\"` dispatch arms found (the parser "
            f"looks for the literal `case \"$mode\" in` line and two-space "
            f"arm headers)"
        )
        return violations

    missing = [name for name in arms if name not in listed]
    stale = [name for name in listed if name not in arms]
    for name in missing:
        violations.append(
            f"{label}: mode arm '{name}' is missing from the unknown-mode "
            f"error string (a caller passing it gets an error message that "
            f"denies the mode exists; add it to the `*)` arm's expected list)"
        )
    for name in stale:
        violations.append(
            f"{label}: unknown-mode error string names '{name}' but the "
            f"`case \"$mode\"` dispatch has no such arm (stale name; remove "
            f"it or restore the arm)"
        )
    # Order lockstep: the listing should read in dispatch order so a reader
    # scanning the error message and the case block sees the same sequence.
    # A reordering is not a contract break, so this is a report, not a
    # violation; the both-directions set comparison above is the gate.
    if listed != arms and not missing and not stale:
        # Same set, different order: report only.
        print(
            f"{label}: note: error string lists modes in a different order "
            f"than the dispatch (set matches; not a violation)"
        )
    return violations


def check_all(root: Path) -> list[str]:
    violations: list[str] = []
    for rel in DISPATCH_SCRIPTS:
        path = root / rel
        if not path.exists():
            # A repository without one of the scripts is not this gate's
            # concern; report it so the constant cannot silently go stale
            # after a split moves the file.
            violations.append(
                f"{rel}: dispatch script not found (update "
                f"DISPATCH_SCRIPTS in scripts/check_mode_arm_lockstep.py "
                f"if it moved)"
            )
            continue
        violations.extend(check_script(path.read_text(encoding="utf-8"), rel))
    return violations


def _report(violations: list[str]) -> int:
    """Print the verdict banner (and error annotations) and return the code."""
    if violations:
        for line in violations:
            print(f"::error::{line}", file=sys.stderr)
        print(
            "mode-arm lockstep: FAIL "
            f"({len(violations)} violation(s) across {len(DISPATCH_SCRIPTS)} script(s))"
        )
        return 1
    print(
        "mode-arm lockstep: OK "
        f"(both dispatch scripts' error strings name every case arm, "
        f"both directions)"
    )
    return 0


def main_with_root(root: Path) -> int:
    """Run the gate against ``root`` and report (the testable seam)."""
    return _report(check_all(root))


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parent.parent
    return main_with_root(root)


if __name__ == "__main__":
    raise SystemExit(main())
