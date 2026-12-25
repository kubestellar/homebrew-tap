#!/usr/bin/env python3
r"""Drift tests pinning the PATROL_SUMMARY record's guarded-action claim
to ``scripts/startup_failure_patrol.sh``'s actual guard state (issue
[#1031](https://github.com/kubestellar/homebrew-tap/issues/1031), the
console #25766 record-contract class every sibling closed for its own
record - console #25766, docs #7932, console-kb #4197/#4238,
kubestellar-mcp #1595, console-marketplace #1335 - and this
repository's own canary record closed for its two action legs, #1020
and #1028).

The ``patrol-summary`` mode's trailing ``action`` leg is read from the
``PATROL_ACTION`` env and emitted verbatim - a typo'd binding
(``coment``) emitted a plausible-looking record at exit 0, and the
crossed pairs the workflow's own step gating can never produce (a
``burst`` window reading ``"action":"none"``, the invisible-filing
shape, or a ``pass`` window with a filing word) emitted the same way.
The mode now carries the same two guards the canary record's action
legs carry:

1. a fail-fast vocabulary guard on ``PATROL_ACTION_VOCABULARY`` (the
   six-member set the env contract documents); and
2. status/action pair coherence keyed on the burst arm's step gating.

The guards' behavior is regression-tested in
``scripts/test_startup_failure_patrol.patrol-summary.sh`` (cases
18a-18c). This
suite holds the DOC half to the landed state, the recorded-state
convention ``test_canary_summary_runwide_action_wiring_doc_drift``
follows for the canary's own action leg: while the guards exist, the
two docs that teach how to read the record (``docs/slo.md``'s
Burst-patrol health entry and the failure runbook's patrol-record
paragraph) must state that the leg is guarded; if a future edit drops
either guard, the docs must lose the claim in the same change. A
constant that disagrees with the tree fails here in both directions,
so the recorded state cannot silently rot.

Detection keys on the guard acts themselves - the vocabulary
``case`` arm spelling the six members, the coherence ``if`` blocks -
not on step names or env names, so a guard rewrite that renames the
local variable still satisfies the pins as long as the guard holds.
"""

import re
import unittest
from pathlib import Path

from lib_wiring_doc_drift import RUNBOOK, SLO_DOC, reflow_safe

REPO_ROOT = Path(__file__).resolve().parent.parent
PATROL_SCRIPT = REPO_ROOT / "scripts" / "startup_failure_patrol.sh"

# The recorded guard state: True since issue #1031 landed the guards.
# If either guard is ever dropped from the mode, this constant
# disagrees with the tree and the suite fails in both directions.
PATROL_ACTION_GUARDED = True

# The vocabulary constant the guard's diagnostic names.
_VOCABULARY_RE = re.compile(
    r"^PATROL_ACTION_VOCABULARY='none\|issue\|comment\|clean_window"
    r"\|skipped\|unknown'$",
    re.M,
)

# The vocabulary guard act: a case arm spelling the six members inside
# the patrol-summary mode, with its fail-fast diagnostic. Matching the
# case spelling (not the constant reference) keys on the guard itself
# so a future rewrite that inlines the members still reads as guarded.
_VOCAB_GUARD_RE = re.compile(
    r"case \"\$patrol_action\" in\n"
    r"\s+none\|issue\|comment\|clean_window\|skipped\|unknown\) ;;"
)

# The coherence guard acts: the three status/action checks.
_PASS_COHERENCE_RE = re.compile(
    r'if \[ "\$PATROL_STATUS" = "pass" \]; then\n'
    r'\s+case "\$patrol_action" in\n'
    r'\s+unknown\|none\|clean_window\) ;;'
)
_BURST_COHERENCE_RE = re.compile(
    r'if \[ "\$PATROL_STATUS" = "burst" \]; then\n'
    r'\s+case "\$patrol_action" in\n'
    r'\s+unknown\|issue\|comment\) ;;'
)
_QUERY_ERROR_COHERENCE_RE = re.compile(
    r'if \[ "\$PATROL_STATUS" = "query_error" \] && '
    r'\[ "\$patrol_action" != "unknown" \] && '
    r'\[ "\$patrol_action" != "skipped" \]; then'
)

# The docs' guarded wording, anchored to this entry's own subject
# (the patrol record's action leg) so a sibling entry's wording
# cannot satisfy the pin. reflow_safe joins words with \s+ so a
# cosmetic re-wrap of the doc does not fail the pin while a wording
# change still does.
_SLO_GUARDED_RE = reflow_safe(
    "The record's trailing **run-wide `action` leg is guarded**"
)
_RUNBOOK_GUARDED_RE = reflow_safe(
    "**The patrol record's own `action` leg carries the same guards**"
)


class PatrolActionGuardDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The per-mode split moved the vocabulary constant into
        # scripts/patrol-modes/patrol_lib.sh and the guard acts into
        # scripts/patrol-modes/patrol-summary.sh; the pin follows both
        # halves of the guarded contract.
        cls.script_text = "\n".join(
            [
                (
                    REPO_ROOT / "scripts" / "patrol-modes" / "patrol_lib.sh"
                ).read_text(encoding="utf-8"),
                (
                    REPO_ROOT
                    / "scripts"
                    / "patrol-modes"
                    / "patrol-summary.sh"
                ).read_text(encoding="utf-8"),
            ]
        )
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")

    def _guards_present(self) -> bool:
        return all(
            pattern.search(self.script_text)
            for pattern in (
                _VOCABULARY_RE,
                _VOCAB_GUARD_RE,
                _PASS_COHERENCE_RE,
                _BURST_COHERENCE_RE,
                _QUERY_ERROR_COHERENCE_RE,
            )
        )

    def test_guard_state_is_decided_not_assumed(self):
        # The detector itself: all five guard acts exist, or none of
        # them may be described as landed. A rename of the local
        # variable must trip here rather than silently flipping every
        # other case to the "guarded" branch.
        guarded = self._guards_present()
        if PATROL_ACTION_GUARDED:
            self.assertTrue(
                guarded,
                "PATROL_ACTION_GUARDED is True but one or more guard "
                "acts are missing from scripts/startup_failure_patrol.sh "
                "(vocabulary constant, vocabulary case arm, or one of "
                "the three coherence checks); either restore the guards "
                "or flip the constant and drop the docs' guarded claim "
                "in the same change",
            )
        else:
            self.assertFalse(
                guarded,
                "the patrol-summary mode carries the PATROL_ACTION "
                "guards but PATROL_ACTION_GUARDED is still False; flip "
                "the constant in the same change that landed them",
            )

    def test_slo_doc_matches_guard_state(self):
        if PATROL_ACTION_GUARDED:
            self.assertRegex(
                self.slo_text,
                _SLO_GUARDED_RE,
                "the patrol-summary mode guards PATROL_ACTION but "
                "docs/slo.md's Burst-patrol health entry does not state "
                "the guarded contract; a responder reading the record "
                "would not know a crossed pair is refused, not emitted",
            )
        else:
            self.assertNotRegex(
                self.slo_text,
                _SLO_GUARDED_RE,
                "the guards are absent but docs/slo.md still describes "
                "the action leg as guarded; update the entry in the "
                "change that drops them",
            )

    def test_runbook_matches_guard_state(self):
        if PATROL_ACTION_GUARDED:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_GUARDED_RE,
                "the patrol-summary mode guards PATROL_ACTION but the "
                "failure runbook's patrol-record paragraph does not "
                "state the guarded contract; the how-to-read paragraph "
                "is where a responder learns an unknown-vs-none reading",
            )
        else:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_GUARDED_RE,
                "the guards are absent but the runbook still describes "
                "the action leg as guarded; update the paragraph in the "
                "change that drops them",
            )

    def test_script_exists(self):
        # The slicer's target: a rename of the patrol script must trip
        # here with rename guidance, not silently empty every other
        # case's subject.
        self.assertTrue(
            PATROL_SCRIPT.is_file(),
            "scripts/startup_failure_patrol.sh does not exist; if the "
            "script was renamed, update PATROL_SCRIPT in "
            "scripts/test_patrol_action_guard_doc_drift.py in the same "
            "PR",
        )


if __name__ == "__main__":
    unittest.main()
