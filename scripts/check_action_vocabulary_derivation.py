#!/usr/bin/env python3
"""Gate: the canary-summary action guards derive from their vocabulary constants.

``scripts/notify-modes/notify_lib.sh`` defines six ``*_ACTION_VOCABULARY``
constants whose comments promise "one shared constant so the mode's case
spelling and the tests cannot drift apart" - but until issue #1192's fix
the constants were used only in the refusal messages' text. The guard that
decided pass/refuse was a hand-copied ``case`` spelling in
``scripts/notify-modes/canary-summary.sh``, so the constant and the
spelling were two independent sources of truth for one vocabulary, and
the widening direction was invisible to every gate on main: adding a
typo'd member to only the case spelling (``coment`` admitted as a
measured action) passed every suite, because the suites pin the refusal
of values *outside* the vocabulary, never that the spelling *equals* the
constant.

The fix replaced each hand-copied ``case`` spelling with the shared
``in_action_vocabulary <value> <constant>`` membership helper (an
exact-string walk over the pipe-separated members; ``case`` cannot
interpolate an alternation - an unquoted expansion's ``|`` is a literal
pattern character, not an arm separator - so the helper is the
mechanical form the derivation takes). This gate holds that state:

- **Guard shape -> derivation**: every ``${VAR}_ACTION``-style guard in
  the mode body uses ``in_action_vocabulary`` with the matching
  constant, not a hand-copied ``case`` spelling (a reverted or newly
  hand-copied guard is the exact regression #1192 closed).
- **Guard count -> constant census**: the six constants and the six
  guard call sites stay in one-to-one correspondence, both directions -
  a constant with no guard is dead vocabulary, a guard naming an
  undefined constant fails at run time, and a seventh action leg
  landing with a ``case`` spelling (the #1192 shape recurring one
  window over) fails here even though every behavior suite passes.
- **Helper -> membership semantics**: the helper exists in
  ``notify_lib.sh`` and compares members whole (``[ "$member" =
  "$value" ]``), never through a globbing context, so a member carrying
  metacharacters still matches only itself.

Stdout-only verdict line, the ``check_mode_arm_lockstep.py``
convention. Usage:
``python3 scripts/check_action_vocabulary_derivation.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# The two files the derivation spans: the library that owns the
# constants and the helper, and the mode that guards with them.
LIB_FILE = "scripts/notify-modes/notify_lib.sh"
MODE_FILE = "scripts/notify-modes/canary-summary.sh"

# A vocabulary constant: ``NAME='member|member|...'``.
VOCAB_CONST_RE = re.compile(r"^([A-Z][A-Z0-9_]*_ACTION_VOCABULARY)='([^']+)'$", re.M)

# A derived guard call: ``in_action_vocabulary "<var>" "$CONST"``.
GUARD_CALL_RE = re.compile(
    r'in_action_vocabulary "(\$?\w+)" "\$([A-Z][A-Z0-9_]*_ACTION_VOCABULARY)"'
)

# The pre-fix shape the gate exists to refuse: a ``case`` arm spelling
# the full vocabulary as literal members for an action variable. Two
# discriminators keep the legitimate hand-spelled guards out: the arm
# must spell the ``none|issue|comment`` prefix every *_ACTION_VOCABULARY
# constant's member list starts with (the pair-coherence guards spell
# *subsets* under a status pin - ``unknown|none``, ``unknown|issue|
# comment`` - and never the full ordered member list), and it must
# guard an ``_action`` variable (the status/count guards spell their
# own vocabularies by hand and never carry _action).
HAND_COPIED_CASE_RE = re.compile(
    r'case "\$\w*_action" in\s*\n\s*none\|issue\|comment[^)\n]*\)'
)

# The helper's membership comparison: a whole-string test, never a
# globbing context (a ``case $member`` or unquoted comparison would
# re-open the metacharacter hole the exact-string walk closes).
MEMBER_COMPARE_RE = re.compile(
    r'in_action_vocabulary\(\) \{.*?\[ "\$member" = "\$value" \].*?\n\}',
    re.S,
)

# The helper's IFS split over the pipe separator: the walk's source.
MEMBER_SPLIT_RE = re.compile(
    r"in_action_vocabulary\(\) \{.*?local IFS='\|'.*?\n\}",
    re.S,
)


def vocab_constants(lib_text: str) -> dict[str, str]:
    """Every ``*_ACTION_VOCABULARY`` constant the library defines."""
    return dict(VOCAB_CONST_RE.findall(lib_text))


def guard_calls(mode_text: str) -> list[tuple[str, str]]:
    """Every ``in_action_vocabulary`` call the mode makes.

    Returns ``(guarded_var, constant_name)`` pairs in source order.
    """
    return GUARD_CALL_RE.findall(mode_text)


def check_all(root: Path) -> list[str]:
    lib_path = root / LIB_FILE
    mode_path = root / MODE_FILE
    if not lib_path.is_file() or not mode_path.is_file():
        return [f"{LIB_FILE} or {MODE_FILE}: missing (the per-mode split files this gate reads)"]
    lib_text = lib_path.read_text(encoding="utf-8")
    mode_text = mode_path.read_text(encoding="utf-8")

    constants = vocab_constants(lib_text)
    calls = guard_calls(mode_text)
    violations: list[str] = []

    # The helper itself must exist in the library, with the
    # exact-string member comparison and the pipe-split source.
    if "in_action_vocabulary()" not in lib_text:
        violations.append(
            f"{LIB_FILE}: the in_action_vocabulary helper is absent; the "
            "six action guards derive from it (issue #1192), so restoring "
            "a hand-copied case spelling without restoring the helper "
            "breaks every guard at run time"
        )
    elif not MEMBER_COMPARE_RE.search(lib_text) or not MEMBER_SPLIT_RE.search(lib_text):
        violations.append(
            f"{LIB_FILE}: the in_action_vocabulary helper no longer "
            "compares members whole (an exact-string test of the member "
            "against the value over the pipe-separated split); a globbing "
            "or partial comparison re-opens the metacharacter hole the "
            "exact-string walk closes"
        )

    # Guard shape: no hand-copied case spelling may remain for an
    # action variable (the #1192 regression shape).
    for match in HAND_COPIED_CASE_RE.finditer(mode_text):
        line = mode_text[: match.start()].count("\n") + 1
        violations.append(
            f"{MODE_FILE}:{line}: a hand-copied case spelling guards an "
            "action variable instead of deriving from its "
            "*_ACTION_VOCABULARY constant through in_action_vocabulary; "
            "a widened or narrowed spelling there is invisible to every "
            "behavior suite (issue #1192's verified red-first class)"
        )

    # Census, both directions: every constant has exactly one guard
    # call naming it, and every guard call names a defined constant.
    called_constants = [name for _var, name in calls]
    for name in sorted(constants):
        count = called_constants.count(name)
        if count == 0:
            violations.append(
                f"{LIB_FILE}: the {name} constant has no "
                "in_action_vocabulary guard in "
                f"{MODE_FILE}; a vocabulary constant nothing enforces is "
                "dead vocabulary - wire its leg's guard to it or remove "
                "the constant in the same PR"
            )
        elif count > 1:
            violations.append(
                f"{MODE_FILE}: {count} in_action_vocabulary calls name "
                f"{name}; the census is one guard per vocabulary constant "
                "(a duplicated guard is a copy the two can drift apart on)"
            )
    for name in sorted(set(called_constants)):
        if name not in constants:
            violations.append(
                f"{MODE_FILE}: an in_action_vocabulary call names {name}, "
                f"which {LIB_FILE} does not define; the guard would "
                "compare against an empty vocabulary and refuse every "
                "value at run time"
            )

    # Shape of each call: the guarded variable must be the constant's
    # own leg (lowercased family prefix), so a guard reading the wrong
    # variable while naming the right constant still fails here.
    for guarded_var, name in calls:
        expected_prefix = name[: -len("_ACTION_VOCABULARY")].lower()
        if not guarded_var.lstrip("$").startswith(expected_prefix):
            violations.append(
                f"{MODE_FILE}: the guard on '{guarded_var}' names {name}, "
                "whose family prefix does not match the guarded variable; "
                "a guard reading one leg's binding against another "
                "leg's vocabulary refuses legitimate values at run time"
            )

    return violations


_FAIL_GUIDANCE = (
    "The canary-summary action guards must derive from their "
    "*_ACTION_VOCABULARY constants through the shared "
    "in_action_vocabulary helper (issue #1192). Fix by converting the "
    "hand-copied case spelling to the helper call with the constant, by "
    "wiring or removing an orphaned constant, or by pointing a "
    "mismatched guard call at its own leg's constant. The constant's "
    "comment promises the spelling and the tests cannot drift apart; "
    "this gate is what holds that promise."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    violations = check_all(Path(parser.parse_args(argv).root).resolve())
    if violations:
        print("action-vocabulary derivation gate: FAIL", file=sys.stderr)
        print(_FAIL_GUIDANCE, file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        return 1
    print("action-vocabulary derivation gate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
