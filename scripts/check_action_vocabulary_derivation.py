#!/usr/bin/env python3
"""Gate: the canary-summary action guards derive from their vocabulary constants.

``scripts/notify-modes/notify_lib.sh`` defines nine ``*_ACTION_VOCABULARY``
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
- **Guard count -> constant census**: the nine constants and the
  nine guard call sites stay in one-to-one correspondence, both directions -
  a constant with no guard is dead vocabulary, a guard naming an
  undefined constant fails at run time, and a tenth action leg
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

# The file pairs the derivation spans. The primary pair is the library
# that owns the constants and the helper, and the mode that guards
# with them. The secondary pair (issue #1202) is the standalone
# alert-issue summary script, which owns both halves script-locally
# (constant, helper and guard in one file) because it sources only
# lib_emit_summary.sh, not notify_lib.sh: its guard derives from its
# own ALERT_ISSUE_ACTION_VOCABULARY constant through its own
# script-local membership walk, the same #1192 derivation with a
# different file topology.
LIB_FILE = "scripts/notify-modes/notify_lib.sh"
MODE_FILE = "scripts/notify-modes/canary-summary.sh"
STANDALONE_FILE = "scripts/alert_issue_summary.sh"

# A vocabulary constant: ``NAME='member|member|...'``.
VOCAB_CONST_RE = re.compile(r"^([A-Z][A-Z0-9_]*_ACTION_VOCABULARY)='([^']+)'$", re.M)

# A derived guard call: ``in_action_vocabulary "<var>" "$CONST"``.
GUARD_CALL_RE = re.compile(
    r'in_action_vocabulary "(\$?\w+)" "\$([A-Z][A-Z0-9_]*_ACTION_VOCABULARY)"'
)

# A derived guard call in the standalone site: the script-local walk
# carries the site's own prefix, the same shape under a different name.
STANDALONE_GUARD_CALL_RE = re.compile(
    r'alert_issue_action_in_vocabulary "(\$?\w+)" "\$([A-Z][A-Z0-9_]*_ACTION_VOCABULARY)"'
)

# The pre-fix shape the gate exists to refuse: a ``case`` arm spelling
# the full vocabulary as literal members for an action variable. Two
# discriminators keep the legitimate hand-spelled guards out: the arm
# must spell the ``none|issue|comment`` prefix every *_ACTION_VOCABULARY
# constant's member list starts with (the pair-coherence guards spell
# *subsets* under a status pin - ``unknown|none``, ``unknown|issue|
# comment`` - and never the full ordered member list), and it must
# guard an ``_action`` variable (the status/count guards spell their
# own vocabularies by hand and never carry _action). The alternation
# accepts either member order the two sites' constants carry (the
# notify-modes family orders ``none|issue|comment`` first, the
# alert-issue constant orders ``comment|issue|none`` first - the
# #1202 site's historical spelling, preserved verbatim).
HAND_COPIED_CASE_RE = re.compile(
    r'case "\$\w*_action" in\s*\n\s*(?:none\|issue\|comment|comment\|issue\|none)[^)\n]*\)'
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

# The standalone site's walk: the same whole-string comparison and
# pipe split under the site's own function name.
STANDALONE_MEMBER_COMPARE_RE = re.compile(
    r'alert_issue_action_in_vocabulary\(\) \{.*?\[ "\$member" = "\$value" \].*?\n\}',
    re.S,
)

STANDALONE_MEMBER_SPLIT_RE = re.compile(
    r"alert_issue_action_in_vocabulary\(\) \{.*?local IFS='\|'.*?\n\}",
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
            "nine action guards derive from it (issue #1192), so restoring "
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

    # The standalone alert-issue site (issue #1202): the same derivation
    # with a different file topology - constant, walk and guard all in
    # scripts/alert_issue_summary.sh, which sources only
    # lib_emit_summary.sh, not notify_lib.sh. The pre-fix state the
    # issue verified red-first was a hand-copied case spelling whose
    # refusal message hand-copied the member list a second time, with
    # no constant either copy derived from.
    standalone_path = root / STANDALONE_FILE
    if not standalone_path.is_file():
        return violations + [
            f"{STANDALONE_FILE}: missing (the standalone alert-issue site "
            "this gate reads since issue #1202)"
        ]
    standalone_text = standalone_path.read_text(encoding="utf-8")
    standalone_constants = vocab_constants(standalone_text)
    standalone_calls = STANDALONE_GUARD_CALL_RE.findall(standalone_text)

    if "alert_issue_action_in_vocabulary()" not in standalone_text:
        violations.append(
            f"{STANDALONE_FILE}: the alert_issue_action_in_vocabulary walk "
            "is absent; the ALERT_ISSUE_ACTION guard derives from it "
            "(issue #1202), so restoring a hand-copied case spelling "
            "without restoring the walk breaks the guard at run time"
        )
    elif not STANDALONE_MEMBER_COMPARE_RE.search(standalone_text) or (
        not STANDALONE_MEMBER_SPLIT_RE.search(standalone_text)
    ):
        violations.append(
            f"{STANDALONE_FILE}: the alert_issue_action_in_vocabulary walk "
            "no longer compares members whole (an exact-string test of the "
            "member against the value over the pipe-separated split); a "
            "globbing or partial comparison re-opens the metacharacter "
            "hole the exact-string walk closes"
        )

    # Guard shape: no hand-copied case spelling may remain for the
    # action variable (the pre-fix #1202 state).
    for match in HAND_COPIED_CASE_RE.finditer(standalone_text):
        line = standalone_text[: match.start()].count("\n") + 1
        violations.append(
            f"{STANDALONE_FILE}:{line}: a hand-copied case spelling guards "
            "an action variable instead of deriving from its "
            "*_ACTION_VOCABULARY constant through "
            "alert_issue_action_in_vocabulary; a widened or narrowed "
            "spelling there is invisible to every behavior suite "
            "(issues #1192/#1202's verified red-first class)"
        )

    # Census, both directions, over the standalone site's own constants
    # and calls.
    standalone_called = [name for _var, name in standalone_calls]
    for name in sorted(standalone_constants):
        count = standalone_called.count(name)
        if count == 0:
            violations.append(
                f"{STANDALONE_FILE}: the {name} constant has no "
                "alert_issue_action_in_vocabulary guard; a vocabulary "
                "constant nothing enforces is dead vocabulary - wire its "
                "leg's guard to it or remove the constant in the same PR"
            )
        elif count > 1:
            violations.append(
                f"{STANDALONE_FILE}: {count} "
                "alert_issue_action_in_vocabulary calls name {name}; the "
                "census is one guard per vocabulary constant (a "
                "duplicated guard is a copy the two can drift apart on)"
            )
    for name in sorted(set(standalone_called)):
        if name not in standalone_constants:
            violations.append(
                f"{STANDALONE_FILE}: an alert_issue_action_in_vocabulary "
                f"call names {name}, which {STANDALONE_FILE} does not "
                "define; the guard would compare against an empty "
                "vocabulary and refuse every value at run time"
            )

    # The refusal message must interpolate the constant, not hand-copy
    # the member list a second time (the second half of #1202's
    # two-hand-copies finding: a diverged message teaches triagers a
    # vocabulary the guard does not enforce).
    if standalone_constants:
        for name in sorted(standalone_constants):
            if f"must be one of ${{{name}}}" not in standalone_text:
                violations.append(
                    f"{STANDALONE_FILE}: the {name} refusal message does "
                    "not interpolate the constant (issue #1202's second "
                    "hand-copy); a message that spells the member list by "
                    "hand can drift from the vocabulary the guard enforces"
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
