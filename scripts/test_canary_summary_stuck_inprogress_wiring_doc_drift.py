#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's stuck-inprogress
legs claim to ``alert-canary.yml``'s actual binding state (the
#1019/#978/#1028 family's finished-jobs residue member, the record
half of issue #1251's ``stuck-inprogress-count`` mode).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``stuck_inprogress_status`` / ``stuck_inprogress_run_count`` /
``stuck_inprogress_action`` legs - the stuck-inprogress step's measured
window (``clean`` with the count at zero, ``stuck`` with the in-window
finished-jobs residue count, or ``query_error``), each defaulting to
the literal ``unknown``, never a clean-looking value. The mode behind
the legs is issue #1251's ``stuck-inprogress-count`` (the stuck-run
family's second member after the queued zombie), which landed
script-first through the same two-half shape the stuck-queued (#971),
stranded-check (#1147) and canary-liveness (#1136) entries took.

Unlike its siblings this family landed wired end-to-end in one change
(the script half's lane could not push workflow files, so the
workflows-capable lane that landed this step landed the legs with it):
the ``Check for stuck in_progress runs`` step invokes
``startup_failure_patrol.sh stuck-inprogress-count`` and writes
``status=``/``count=``/``stuck_inprogress_action=`` to
``$GITHUB_OUTPUT``, and the summary step binds all three
``STUCK_INPROGRESS_*`` env vars from that step's outputs. This suite
holds that recorded state, the #25697 recorded-broken-state
convention: if the bindings are ever lost or a leg renamed, the
constant below disagrees with the tree and the suite fails here in
both directions, so the recorded state cannot silently rot.

The census gate (``scripts/check_canary_summary_legs.py``) requires
this suite by name: the ``STUCK_INPROGRESS`` leg family maps to the
``stuck_inprogress`` census token (``LEG_FAMILY_SUITES`` keys the
longer prefix ahead of ``STUCK`` so the family does not fold into the
stuck-queued action family), and a family the mode reads with no
suite fails site 4. The shared plumbing lives in
``lib_canary_leg_wiring`` (the jscpd ratchet's baseline-0 rule, the
``lib_wiring_doc_drift`` shared-factory precedent).

Both docs' claims are anchored to this entry's own subject (the
legs' own env names, #892's rule): the pending wording this family
never carried (it landed wired) must never appear re-attached to it,
so the wired branch pins the absence of record-side-only wording.
"""

import re
import unittest

from lib_canary_leg_wiring import (
    CanaryLegWiringTestCase,
    record_side_regex,
    step_invokes_mode,
    summary_bindings,
)

# The recorded wiring state (#25697 convention): True since the
# workflow half landed - the `Check for stuck in_progress runs` step
# invokes startup_failure_patrol.sh stuck-inprogress-count and the
# summary step binds all three STUCK_INPROGRESS_* env vars from the
# stuck-inprogress step's outputs. If the bindings are ever lost or a
# leg renamed, this constant disagrees with the tree and the suite
# fails here in both directions, so the recorded state cannot
# silently rot.
STUCK_INPROGRESS_LEGS_WIRED = True

# The summary step's env bindings for the legs, all three together or
# none (a partial binding flips one leg from unknown to measured
# while its siblings stay unmeasured, the exact half-wired record
# shape the #1019 family refuses).
_SUMMARY_BIND_RE = re.compile(
    r"^ {10}STUCK_INPROGRESS_(STATUS|RUN_COUNT|ACTION):\s*\$\{\{", re.M
)

# The mode-invocation half of the recorded state: an executed line of
# the canary naming the mode (the comment-does-not-wire rule the
# wiring family carries).
_MODE_INVOCATION_RE = re.compile(
    r"startup_failure_patrol\.sh stuck-inprogress-count"
)

# The docs' record-side-only wording, anchored to this entry's own
# subject (the legs' own env names), so a sibling entry's pending
# clause - the stuck or stranded-check legs' near-identical sentences
# - cannot satisfy this pin.
_RECORD_SIDE_RE = record_side_regex(
    "`stuck_inprogress_status`/`stuck_inprogress_run_count`/"
    "`stuck_inprogress_action`"
)
_RUNBOOK_RECORD_SIDE_RE = record_side_regex("stuck-inprogress")


class CanarySummaryStuckInprogressWiringDocDriftTests(CanaryLegWiringTestCase):
    STEP_NAME = "- name: Check for stuck in_progress runs"

    def _bindings(self) -> set[str]:
        """The STUCK_INPROGRESS_* env keys the summary step binds."""
        return summary_bindings(_SUMMARY_BIND_RE, self.canary_text)

    def _step_invokes_mode(self) -> bool:
        """Whether any executed line of alert-canary.yml invokes the mode."""
        return step_invokes_mode(_MODE_INVOCATION_RE, self.canary_text)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the summary step either binds all
        # three STUCK_INPROGRESS_* env vars or it does not. A rename
        # of a leg must trip here rather than silently flipping
        # every other case to the "wired" branch.
        binds = self._bindings()
        if STUCK_INPROGRESS_LEGS_WIRED:
            self.assertEqual(
                binds,
                {"STATUS", "RUN_COUNT", "ACTION"},
                "STUCK_INPROGRESS_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the three "
                "STUCK_INPROGRESS_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertEqual(
                binds,
                set(),
                "the summary step binds STUCK_INPROGRESS_* env vars "
                f"({sorted(binds)!r}) but STUCK_INPROGRESS_LEGS_WIRED "
                "is still False; flip the constant in the same change "
                "that landed the wiring",
            )

    def test_wired_step_invokes_the_mode(self):
        # The mode-invocation half of the recorded state: the step and
        # the bindings land as one change - a step whose outputs
        # nothing reads is the #972 dead-binding shape in the other
        # direction, and bindings without the measuring step are the
        # record-side-only state this family never carried. The
        # comment-does-not-wire rule keeps spec comments from counting
        # as the invocation.
        if not STUCK_INPROGRESS_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertTrue(
            self._step_invokes_mode(),
            "STUCK_INPROGRESS_LEGS_WIRED is True and the summary step "
            "binds the STUCK_INPROGRESS_* env vars, but no executed "
            "line of alert-canary.yml invokes the "
            "stuck-inprogress-count mode: the bindings read outputs a "
            "step never writes; land the step or restore the unwired "
            "constant",
        )

    def test_wired_step_exists(self):
        # The step-name half: a rename of the step must trip here
        # with rename guidance, not silently empty the slicer every
        # other case's subject reads.
        if not STUCK_INPROGRESS_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertNotEqual(
            self.family_step,
            "",
            "STUCK_INPROGRESS_LEGS_WIRED is True but alert-canary.yml "
            "carries no 'Check for stuck in_progress runs' step; if "
            "the step was renamed, update STEP_NAME in "
            "scripts/test_canary_summary_stuck_inprogress_wiring_doc_"
            "drift.py in the same PR",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if STUCK_INPROGRESS_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds the STUCK_INPROGRESS_* env "
                "vars but docs/slo.md still describes the "
                "stuck_inprogress_* legs as record-side only; update "
                "the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds no STUCK_INPROGRESS_* env "
                "vars but docs/slo.md's Alert-canary health entry "
                "does not state that the stuck-inprogress legs are "
                "record-side only; the legs are being documented as "
                "workflow-bound while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if STUCK_INPROGRESS_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds the STUCK_INPROGRESS_* env "
                "vars but the runbook still describes the "
                "stuck-inprogress legs as record-side only; update "
                "the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds no STUCK_INPROGRESS_* env "
                "vars but the runbook's canary section does not state "
                "that the stuck-inprogress legs are record-side only; "
                "the legs are being taught as workflow-bound while "
                "only the script half is landed",
            )

    def test_summary_step_exists(self):
        # The slicer's target: a rename of the summary step must trip
        # here with rename guidance, not silently empty every other
        # case's subject.
        self.assertNotEqual(
            self.summary_step,
            "",
            "alert-canary.yml no longer carries the 'Emit canary "
            "CI-observability summary' step; if the step was renamed, "
            "update the summary step name in "
            "scripts/lib_canary_leg_wiring.py in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
