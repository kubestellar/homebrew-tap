#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's patrol-liveness
action claim to ``alert-canary.yml``'s actual binding state (the
#1019/#1028/#1038 family's patrol-liveness member, the console #25766
record-contract class).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``patrol_liveness_action`` leg - what the patrol-liveness arm DID
about its window (``none`` for a measured healthy patrol window,
``comment``/``issue`` when it commented on or filed the dead-patrol
tracker), defaulting to the literal ``unknown``, never ``none``. The
run-wide ``CANARY_ACTION`` cannot carry this: no workflow expression
derives it from the patrol-liveness step's filing branches, so a
dead-patrol alarm that comments on its tracker records
``patrol_liveness_action:"unknown"`` today, one second after doing it
(the same shape that made ``STUCK_ACTION`` its own leg).

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 18).
This suite holds the WORKFLOW half to its recorded state, the #25697
recorded-broken-state convention
``test_canary_summary_stuck_action_wiring_doc_drift`` established: the
patrol-liveness step must write ``patrol_liveness_action=`` to
``$GITHUB_OUTPUT`` on every non-error exit path (ahead of the exit or
gh call it precedes), and the summary step's ``env:`` map must bind
``PATROL_LIVENESS_ACTION`` from that output. While that wiring is
absent, the constant below records the absent state and the docs must
describe the leg as record-side only; the lane that lands the workflow
half MUST flip the constant in the same change. A constant that
disagrees with the tree fails here in both directions, so the recorded
state cannot silently rot.

The doc pins hold the two docs (``docs/slo.md``'s Alert-canary health
entry and the failure runbook's canary section) to the same state.
Both pins are anchored to this entry's own subject on both sides of
the flip (#892, the #884 class: an un-anchored assertNotRegex over the
whole document would trip a sibling entry's correct pending clause -
the stuck_action entry carries its own near-identical pending
wording).
"""

import re
import unittest

from lib_alert_canary_step import step_body

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever the section lives now.
from lib_runbook_pages import runbook_pages

RUNBOOK = runbook_pages()
REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = REPO_ROOT / "docs" / "slo.md"

# The recorded wiring state (#25697 convention): False until the
# workflow half lands - the patrol-liveness step writes no
# patrol_liveness_action= to $GITHUB_OUTPUT and the summary step binds
# no PATROL_LIVENESS_ACTION. The lane that lands the wiring MUST flip
# this constant in the same change. A constant that disagrees with the
# tree fails here in both directions, so the recorded state cannot
# silently rot.
PATROL_LIVENESS_ACTION_WIRED = False

_PATROL_STEP_NAME = "- name: Check startup-failure patrol ran in last 24h"

# The patrol-liveness step's action write: echo
# "patrol_liveness_action=<vocab>" to $GITHUB_OUTPUT. While unwired,
# no such line may exist in the step (a write the summary step does
# not bind would be a dead hand-off in the other direction).
_PATROL_ACTION_WRITE_RE = re.compile(
    r'echo "patrol_liveness_action=(none|issue|comment)" >> "\$GITHUB_OUTPUT"'
)

# The summary step's env binding for the leg.
_SUMMARY_PATROL_ACTION_BIND_RE = re.compile(
    r"^ {10}PATROL_LIVENESS_ACTION:\s*\$\{\{", re.M
)

# The docs' pending wording, anchored to this entry's own subject (the
# leg name itself), so a sibling entry's pending clause - the
# stuck_action entry's near-identical sentence - cannot satisfy this
# pin. The phrases are whitespace-flexible joins (the #892 reflow-safe
# style), so a cosmetic re-wrap of either doc still matches while
# dropping or rewording the phrase still trips the assertion.
_SLO_PENDING_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The `patrol_liveness_action` leg is record-side only: "
            "the summary step does not yet bind it"
        ).split()
    ),
    re.IGNORECASE,
)
_RUNBOOK_PENDING_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The `patrol_liveness_action` leg is record-side only for "
            "now: the summary step does not yet bind it"
        ).split()
    ),
    re.IGNORECASE,
)


class CanarySummaryPatrolActionWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.patrol_step = step_body(cls.canary_text, _PATROL_STEP_NAME)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the patrol-liveness step writes the
        # action leg and the summary step binds it, or neither does. A
        # rename of the step or the leg must trip here rather than
        # silently flipping every other case to the "wired" branch.
        writes = _PATROL_ACTION_WRITE_RE.findall(self.patrol_step)
        binds = _SUMMARY_PATROL_ACTION_BIND_RE.findall(self.canary_text)
        wired = bool(writes) and bool(binds)
        if PATROL_LIVENESS_ACTION_WIRED:
            self.assertTrue(
                wired,
                "PATROL_LIVENESS_ACTION_WIRED is True but the "
                f"patrol-liveness step writes {writes!r} action lines "
                f"and the summary step binds {binds!r}; either the "
                "writes/binding were lost (restore them) or the "
                "constant was flipped on a head that still lacks them "
                "(restore the constant)",
            )
        else:
            self.assertFalse(
                wired,
                "the patrol-liveness step and/or the summary step "
                f"carry the PATROL_LIVENESS_ACTION wiring (writes "
                f"{writes!r}, binds {binds!r}) but "
                "PATROL_LIVENESS_ACTION_WIRED is still False; flip the "
                "constant in the same change that landed the wiring",
            )

    def test_unwired_step_has_no_dead_action_write(self):
        # The inverse honesty arm: while the summary step does not
        # bind PATROL_LIVENESS_ACTION, the patrol-liveness step must
        # not write it either - a write nothing reads is a dead
        # hand-off in the other direction (the #972 PATROL_LIVENESS
        # shape before #978 read it). Both must land together or
        # neither.
        if PATROL_LIVENESS_ACTION_WIRED:
            self.skipTest("the leg is wired; the write is required")
        writes = _PATROL_ACTION_WRITE_RE.findall(self.patrol_step)
        self.assertEqual(
            writes,
            [],
            "the patrol-liveness step writes patrol_liveness_action to "
            "$GITHUB_OUTPUT but the summary step does not bind "
            "PATROL_LIVENESS_ACTION: a write nothing reads is a dead "
            "hand-off (land the binding in the same change, or drop "
            "the write)",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if PATROL_LIVENESS_ACTION_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds PATROL_LIVENESS_ACTION but "
                "docs/slo.md still describes the patrol_liveness_action "
                "leg as unbound; update the Alert-canary health entry "
                "in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds no PATROL_LIVENESS_ACTION but "
                "docs/slo.md's Alert-canary health entry does not state "
                "that; the leg is being documented as workflow-bound "
                "while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if PATROL_LIVENESS_ACTION_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds PATROL_LIVENESS_ACTION but the "
                "runbook still describes the patrol_liveness_action leg "
                "as unbound; update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds no PATROL_LIVENESS_ACTION but "
                "the runbook's canary section does not state that; the "
                "leg is being taught as workflow-bound while only the "
                "script half is landed",
            )

    def test_patrol_step_exists(self):
        # The slicer's target: a rename of the patrol-liveness step
        # must trip here with rename guidance, not silently empty
        # every other case's subject.
        self.assertNotEqual(
            self.patrol_step,
            "",
            "alert-canary.yml no longer carries the 'Check "
            "startup-failure patrol ran in last 24h' step; if the step "
            "was renamed, update _PATROL_STEP_NAME in "
            "scripts/test_canary_summary_patrol_action_wiring_doc_drift.py "
            "in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
