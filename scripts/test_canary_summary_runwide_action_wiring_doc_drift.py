#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's run-wide action claim
to ``alert-canary.yml``'s actual binding state (issue #1028, the #1019
remainder; the record-contract class the sibling repositories each
closed: console #25766, docs #7932, console-kb #4197,
kubestellar-mcp #1595, console-marketplace #1335, and this repository's
own #1019 for the stuck arm).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode has
documented the optional ``CANARY_ACTION`` env since #839 landed the
record ("none" for a pass, "comment"/"issue" when it filed or commented
on the workflow-failure alarm, "skipped" when the alarm steps were
skipped after a query error), but the summary step's ``env:`` map binds
no ``CANARY_ACTION``, so every canary run since then reads
``"action":"unknown"`` in the record - a dead hand-off in the record's
own vocabulary. Issue #1019's body called this half "separable and can
land on its own finding"; #1028 is that finding. The script half it
landed (vocabulary constant, fail-fast guard, status/action coherence
guards) is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 17).

This suite holds the WORKFLOW half to its recorded state, the #25697
recorded-broken-state convention
``test_canary_summary_stuck_action_wiring_doc_drift`` established: the
summary step's ``env:`` map must bind ``CANARY_ACTION`` from the
alert-liveness step's output. While that wiring is absent, the constant
below records the absent state and the docs must describe the leg as
record-side only; the lane that lands the workflow half MUST flip the
constant in the same change. A constant that disagrees with the tree
fails here in both directions, so the recorded state cannot silently
rot.

The doc pins hold the two docs (``docs/slo.md``'s Alert-canary health
entry and the failure runbook's canary section) to the same state. Both
pins are anchored to this entry's own subject on both sides of the flip
(#892, the #884 class: an un-anchored assertNotRegex over the whole
document would trip a sibling entry's correct pending clause - the
stuck_action entry carries its own near-identical pending wording).
"""

import re
import unittest

# step_body slices one step's text from alert-canary.yml; the three
# path constants (ALERT_CANARY/SLO_DOC/RUNBOOK) are the shared
# wiring-doc family's own paths for this repository (imported rather
# than re-declared, the same dedupe lib_alert_canary_step itself
# took when two suites carried byte-identical copies - the jscpd
# ratchet, baseline 0, rejects the re-declaration).
from lib_alert_canary_step import step_body
from lib_wiring_doc_drift import ALERT_CANARY, RUNBOOK, SLO_DOC

# The recorded wiring state (#25697 convention): False while no executed
# line of alert-canary.yml binds CANARY_ACTION - every run reads
# action "unknown" in the record (the honest not-bound reading). The
# lane that lands the workflow half flips this to True in the same
# change that adds the binding (and the alert-liveness step's action=
# writes); a constant that disagrees with the tree fails in both
# directions.
CANARY_ACTION_WIRED = False

_ALERT_LIVENESS_STEP_NAME = "- name: Check alert workflow ran in last 24h"

# The alert-liveness step's action write: echo "action=<vocab>" to
# $GITHUB_OUTPUT. While unwired, no such line may exist in the step
# (a write the summary step does not bind would be a dead hand-off
# in the other direction - the exact shape this suite's sibling
# refused for stuck_action).
_ALERT_ACTION_WRITE_RE = re.compile(
    r'echo "action=(none|issue|comment|skipped)" >> "\$GITHUB_OUTPUT"'
)

# The summary step's env binding for the leg.
_SUMMARY_CANARY_ACTION_BIND_RE = re.compile(
    r"^ {10}CANARY_ACTION:\s*\$\{\{", re.M
)

# The docs' pending wording, anchored to this entry's own subject: the
# env name itself, so a sibling entry's pending clause (the stuck_action
# leg's) cannot satisfy this pin.
_SLO_PENDING_RE = re.compile(
    r"The run-wide `action` leg is record-side only: the summary step does\s+not yet bind `CANARY_ACTION`",
    re.IGNORECASE,
)
_RUNBOOK_PENDING_RE = re.compile(
    r"The\s+run-wide `action` leg is\s+record-side only for now: the\s+summary step does not\s+yet bind `CANARY_ACTION`",
    re.IGNORECASE,
)


class CanarySummaryRunwideActionWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.alert_step = step_body(cls.canary_text, _ALERT_LIVENESS_STEP_NAME)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the alert-liveness step writes the action
        # leg and the summary step binds it, or neither does. A rename
        # of the step or the leg must trip here rather than silently
        # flipping every other case to the "wired" branch.
        writes = _ALERT_ACTION_WRITE_RE.findall(self.alert_step)
        binds = _SUMMARY_CANARY_ACTION_BIND_RE.findall(self.canary_text)
        wired = bool(writes) and bool(binds)
        if CANARY_ACTION_WIRED:
            self.assertTrue(
                wired,
                "CANARY_ACTION_WIRED is True but the alert-liveness step "
                f"writes {writes!r} action lines and the summary step "
                f"binds {binds!r}; either the writes/binding were lost "
                "(restore them) or the constant was flipped on a head "
                "that still lacks them (restore the constant)",
            )
        else:
            self.assertFalse(
                wired,
                "the alert-liveness step and/or the summary step carry "
                f"the CANARY_ACTION wiring (writes {writes!r}, binds "
                f"{binds!r}) but CANARY_ACTION_WIRED is still False; "
                "flip the constant in the same change that landed the "
                "wiring",
            )

    def test_unwired_step_has_no_dead_action_write(self):
        # The inverse honesty arm: while the summary step does not bind
        # CANARY_ACTION, the alert-liveness step must not write it
        # either - a write nothing reads is a dead hand-off in the
        # other direction (the #972 PATROL_LIVENESS shape before #978
        # read it, and the stuck_action sibling refused the same
        # shape). Both must land together or neither.
        if CANARY_ACTION_WIRED:
            self.skipTest("the leg is wired; the write is required")
        writes = _ALERT_ACTION_WRITE_RE.findall(self.alert_step)
        self.assertEqual(
            writes,
            [],
            "the alert-liveness step writes action= to $GITHUB_OUTPUT "
            "but the summary step does not bind CANARY_ACTION: a write "
            "nothing reads is a dead hand-off (land the binding in the "
            "same change, or drop the write)",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if CANARY_ACTION_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds CANARY_ACTION but docs/slo.md "
                "still describes the run-wide action leg as unbound; "
                "update the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds no CANARY_ACTION but "
                "docs/slo.md's Alert-canary health entry does not state "
                "that; the leg is being documented as workflow-bound "
                "while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if CANARY_ACTION_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds CANARY_ACTION but the runbook "
                "still describes the run-wide action leg as unbound; "
                "update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds no CANARY_ACTION but the "
                "runbook's canary section does not state that; the leg "
                "is being taught as workflow-bound while only the "
                "script half is landed",
            )

    def test_alert_liveness_step_exists(self):
        # The slicer's target: a rename of the alert-liveness step must
        # trip here with rename guidance, not silently empty every other
        # case's subject.
        self.assertNotEqual(
            self.alert_step,
            "",
            "alert-canary.yml no longer carries the 'Check alert "
            "workflow ran in last 24h' step; if the step was renamed, "
            "update _ALERT_LIVENESS_STEP_NAME in "
            "scripts/test_canary_summary_runwide_action_wiring_doc_drift.py "
            "in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
