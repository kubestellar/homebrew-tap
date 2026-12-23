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

The third lockstep site (issue #1068, the canonical #1383 shape):
every arm must also be *invoked* by its script's regression suites -
a mode that lands with its error-string name but no suite invocation
is dispatchable at run time and untested, and nothing else in this
repository catches that. The check reads each script's suite corpus
and fails on any arm with no ``"$SCRIPT" <mode>`` invocation, the
invocation shape both suite families use.

The arm parser is the same line-structured, nested-case-aware walk
``scripts/check_workflow_mode_env.py`` uses for ``require`` calls
(that gate's ``mode_requires``), reduced to arm names only: an arm
opens at ``  mode-name)`` and closes at the next ``;;`` that closes no
nested ``case``; ``*)`` is the error arm, not a mode.

The fourth lockstep site (issue #1192): the canary-summary mode's
action guards must derive their case patterns from the vocabulary
constants ``notify_lib.sh`` defines (``@($CONST)`` with extglob),
not hand-copy the member spelling. A hand-copied spelling that
widens (admitting a typo'd binding as a measured action) or narrows
against its constant is invisible to every other gate: the suites
pin refusals of out-of-vocabulary values, never that the spelling
equals the constant. This check derives every action-vocabulary
constant's members from ``notify_lib.sh`` and fails any
``case "$<x>_action" in @($<X>_ACTION_VOCABULARY))`` guard whose
constant is missing, and any hand-copied literal member spelling
left beside a known constant name (the pre-#1192 shape), so the
derivation cannot regress silently.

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

# The third lockstep site's corpus: the regression suites that invoke
# each dispatch script's modes. Keyed the same as DISPATCH_SCRIPTS so a
# split that moves a script re-points its corpus entry mechanically.
# The notify script's suites are split per concern (11 files today); the
# patrol script's is one file. A suite glob that matches nothing reads
# as a coverage-empty corpus and fails every arm - the empty-corpus
# shape cannot silently read as a green pin.
SUITE_CORPORA = {
    "scripts/workflow_failure_notify.sh": "test_workflow_failure_notify*.sh",
    "scripts/startup_failure_patrol.sh": "test_startup_failure_patrol.sh",
}

# The invocation shape: `"$SCRIPT" <mode>` inside a suite (the arm name
# followed by a non-name character or end of line, so a mode name that
# prefixes another cannot satisfy its neighbor's pin).
INVOCATION_RE_TEMPLATE = r'"\$SCRIPT" {mode}(?![a-z0-9-])'

# The fourth lockstep site (#1192): the shared vocabulary constants
# notify_lib.sh owns, and the mode file whose action guards must use
# them as derived case patterns. Keyed by the constant's basename.
NOTIFY_LIB = "scripts/notify-modes/notify_lib.sh"
CANARY_SUMMARY = "scripts/notify-modes/canary-summary.sh"

# A vocabulary constant's definition: ``NAME='member|member|...'``.
VOCAB_CONST_RE = re.compile(r"^([A-Z][A-Z0-9_]*_VOCABULARY)='([a-z|]+)'$", re.M)

# A derived guard: ``case "$var" in @($CONST))``. The constant must be
# one the library defines.
DERIVED_GUARD_RE = re.compile(
    r'case "\$([a-z_]+)" in\n\s+@\(\$([A-Z][A-Z0-9_]*_VOCABULARY)\)\) ;;'
)

# A hand-copied member spelling where a derivation should be: the
# pre-#1192 shape, e.g. ``    none|issue|comment|unknown) ;;`` under
# a two-space-indented top-level ``case`` (its arm at four). The
# status/action COHERENCE sub-cases (``case`` itself four-space
# indented, inside ``if`` blocks)
# deliberately restrict to subsets of a vocabulary - success requires
# none, failure requires a filing action - so only the two-space
# top-level guards are the derivation's site.
HAND_COPIED_GUARD_RE = re.compile(
    r'case "\$([a-z_]+_action)" in\n    ([a-z|]+\)) ;;'
)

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


def suite_corpus(root: Path, rel: str) -> str:
    """The concatenated text of the regression suites that invoke ``rel``'s modes.

    The corpus glob comes from ``SUITE_CORPORA``; a glob that matches
    nothing returns the empty string, which fails every arm in the
    invocation check - a vanished corpus reads as a red gate, never as
    a vacuously green pin.
    """
    pattern = SUITE_CORPORA[rel]
    parts = [p.read_text(encoding="utf-8") for p in sorted((root / "scripts").glob(pattern))]
    return "\n".join(parts)


def suite_invokes(arm: str, corpus: str) -> bool:
    """Whether the corpus invokes ``arm`` as ``"$SCRIPT" <mode>`` at least once."""
    return re.search(INVOCATION_RE_TEMPLATE.format(mode=re.escape(arm)), corpus) is not None


def check_invocations(root: Path, rel: str, arms: list[str]) -> list[str]:
    """Third lockstep site (issue #1068): every arm invoked by its suites."""
    violations: list[str] = []
    corpus = suite_corpus(root, rel)
    unexercised = [arm for arm in arms if not suite_invokes(arm, corpus)]
    for arm in unexercised:
        violations.append(
            f"{rel}: mode arm '{arm}' is never invoked via "
            f'"$SCRIPT" {arm} in its regression suites '
            f"(scripts/{SUITE_CORPORA[rel]}) - a mode that lands without its "
            f"suite section is dispatchable and untested (the third "
            f"lockstep site; add the invocation or update SUITE_CORPORA "
            f"in scripts/check_mode_arm_lockstep.py if the suites moved)"
        )
    return violations


def check_action_vocab_derivations(root: Path) -> list[str]:
    """The fourth lockstep site (#1192): action guards derive their patterns.

    Two failure shapes, both directions of the derivation:

    - a ``case "$<x>_action" in @($<X>_ACTION_VOCABULARY))`` guard in
      canary-summary.sh whose constant notify_lib.sh does not define
      (a rename on one side only: the guard silently matches nothing,
      refusing every binding including the honest ones);
    - a ``case "$<x>_action" in`` guard in canary-summary.sh that
      still hand-copies a literal member spelling where the derived
      ``@($CONST))`` shape should be (the pre-#1192 shape: the
      widening direction - a member added to the spelling but not the
      constant - is invisible to every other gate).
    """
    violations: list[str] = []
    lib_path = root / NOTIFY_LIB
    mode_path = root / CANARY_SUMMARY
    if not lib_path.exists() or not mode_path.exists():
        # A repository without the notify split is not this gate's
        # concern; report so the constant cannot silently go stale.
        return [f"{NOTIFY_LIB}: notify library not found (update "
                f"NOTIFY_LIB in scripts/check_mode_arm_lockstep.py if it moved)"]

    lib_text = lib_path.read_text(encoding="utf-8")
    mode_text = mode_path.read_text(encoding="utf-8")
    vocabularies = dict(VOCAB_CONST_RE.findall(lib_text))

    for var, const in DERIVED_GUARD_RE.findall(mode_text):
        if const not in vocabularies:
            violations.append(
                f"{CANARY_SUMMARY}: action guard for '{var}' uses "
                f"@(${const}) but notify_lib.sh defines no such constant - "
                f"the guard matches nothing and refuses every binding "
                f"(the #1192 derivation's missing-constant direction)"
            )
    for var, spelling in HAND_COPIED_GUARD_RE.findall(mode_text):
        violations.append(
            f"{CANARY_SUMMARY}: action guard for '{var}' hand-copies the "
            f"member spelling '{spelling}' instead of deriving it from its "
            f"*_ACTION_VOCABULARY constant (the pre-#1192 shape: a member "
            f"added here but not in notify_lib.sh is invisible to every "
            f"gate - derive the pattern, see issue #1192)"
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
        text = path.read_text(encoding="utf-8")
        violations.extend(check_script(text, rel))
        violations.extend(check_invocations(root, rel, mode_arms(text)))
    violations.extend(check_action_vocab_derivations(root))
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
        f"both directions, and every arm is invoked by its suites)"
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
