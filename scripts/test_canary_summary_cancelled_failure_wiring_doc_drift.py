#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's cancelled-failure
legs claim to ``alert-canary.yml``'s actual binding state (the
#1019/#978/#1028 family's twin-push blind-spot member, the record
half of issue #1266's ``cancelled-failure-count`` mode).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``cancelled_failure_status`` / ``cancelled_failure_run_count`` /
``cancelled_failure_action`` legs - the cancelled-failure step's
measured window (``clean`` with the count at zero, ``detected`` with
the in-window count of cancelled `main` runs hiding a failing job, or
``query_error``), each defaulting to the literal ``unknown``, never a
clean-looking value. The mode behind the legs is issue #1266's
``cancelled-failure-count`` (the twin-push blind-spot class: every
stable ``kubestellar-mcp`` release puts a cancelled run on ``main``
whose job failed, and no conclusion-, age- or status-based detector
can see that combination), which landed script-first through the same
two-half shape the stuck-queued (#971), stranded-check (#1147),
canary-liveness (#1136) and stuck-inprogress (#1251) entries took.

Like its stuck-inprogress sibling this family landed wired
end-to-end in one change (the workflows-capable lane that landed this
step landed the legs with it): the ``Check for cancelled-but-failing
main runs`` step invokes ``startup_failure_patrol.sh
cancelled-failure-count`` and writes ``status=``/``count=``/
``cancelled_failure_action=`` to ``$GITHUB_OUTPUT``, and the summary
step binds all three ``CANCELLED_FAILURE_*`` env vars from that
step's outputs. This suite holds that recorded state, the #25697
recorded-broken-state convention: if the bindings are ever lost or a
leg renamed, the constant below disagrees with the tree and the suite
fails here in both directions, so the recorded state cannot silently
rot.

The census gate (``scripts/check_canary_summary_legs.py``) requires
this suite by name: the ``CANCELLED_FAILURE`` leg family maps to the
``cancelled_failure`` census token (``LEG_FAMILY_SUITES`` keys the
longer prefixes ahead of ``STUCK`` and ``STUCK_INPROGRESS`` so the
family folds into none of them), and a family the mode reads with no
suite fails site 4. The shared plumbing lives in
``lib_canary_leg_wiring`` (the jscpd ratchet's baseline-0 rule, the
``lib_wiring_doc_drift`` shared-factory precedent).

Each document's claim stays anchored to this entry's own subject,
its legs' env names (the #892 rule): this family never carried the
pending wording because it landed wired, so the wired branch below
pins that record-side-only prose never re-attaches to this entry.
"""

import re
import unittest

from lib_canary_leg_wiring import (
    CanaryLegWiringTestCase,
    record_side_regex,
    step_invokes_mode,
    summary_bindings,
)

# Recorded wiring state, the #25697 convention: True since the
# workflow half landed - the `Check for cancelled-but-failing main
# runs` step invokes startup_failure_patrol.sh cancelled-failure-count
# and the summary step binds all three CANCELLED_FAILURE_* env vars
# from the cancelled-failure step's outputs. Lost bindings or a
# renamed leg make this constant disagree with the tree, failing the
# suite in both directions so the recorded state cannot rot silently.
CANCELLED_FAILURE_LEGS_WIRED = True

# The summary step's env bindings, all three together or none: a
# partial binding flips one leg from unknown to measured while its
# siblings stay unmeasured, the half-wired record shape the #1019
# family refuses.
_SUMMARY_BIND_RE = re.compile(
    r"^ {10}CANCELLED_FAILURE_(STATUS|RUN_COUNT|ACTION):\s*\$\{\{", re.M
)

# The mode-invocation half of the recorded state: an executed line of
# the canary naming the mode (the comment-does-not-wire rule).
_MODE_INVOCATION_RE = re.compile(
    r"startup_failure_patrol\.sh cancelled-failure-count"
)

# The docs' record-side-only wording, anchored to this entry's own
# subject (the legs' own env names), so a sibling entry's pending
# clause - the stuck, stranded-check or stuck-inprogress legs'
# near-identical sentences - cannot satisfy this pin.
_RECORD_SIDE_RE = record_side_regex(
    "`cancelled_failure_status`/`cancelled_failure_run_count`/"
    "`cancelled_failure_action`"
)
_RUNBOOK_RECORD_SIDE_RE = record_side_regex("cancelled-failure")


class CanarySummaryCancelledFailureWiringDocDriftTests(CanaryLegWiringTestCase):
    STEP_NAME = "- name: Check for cancelled-but-failing main runs"

    def _bindings(self) -> set[str]:
        """The CANCELLED_FAILURE_* env keys the summary step binds."""
        return summary_bindings(_SUMMARY_BIND_RE, self.canary_text)

    def _step_invokes_mode(self) -> bool:
        """Whether any executed line of alert-canary.yml invokes the mode."""
        return step_invokes_mode(_MODE_INVOCATION_RE, self.canary_text)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the summary step either binds all
        # three CANCELLED_FAILURE_* env vars or it does not. A rename
        # of a leg must trip here rather than silently flipping
        # every other case to the "wired" branch.
        binds = self._bindings()
        if CANCELLED_FAILURE_LEGS_WIRED:
            self.assertEqual(
                binds,
                {"STATUS", "RUN_COUNT", "ACTION"},
                "CANCELLED_FAILURE_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the three "
                "CANCELLED_FAILURE_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertEqual(
                binds,
                set(),
                "the summary step binds CANCELLED_FAILURE_* env vars "
                f"({sorted(binds)!r}) but CANCELLED_FAILURE_LEGS_WIRED "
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
        if not CANCELLED_FAILURE_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertTrue(
            self._step_invokes_mode(),
            "CANCELLED_FAILURE_LEGS_WIRED is True and the summary step "
            "binds the CANCELLED_FAILURE_* env vars, but no executed "
            "line of alert-canary.yml invokes the "
            "cancelled-failure-count mode: the bindings read outputs a "
            "step never writes; land the step or restore the unwired "
            "constant",
        )

    def test_wired_step_exists(self):
        # The step-name half: a rename of the step must trip here
        # with rename guidance, not silently empty the slicer every
        # other case's subject reads.
        if not CANCELLED_FAILURE_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertNotEqual(
            self.family_step,
            "",
            "CANCELLED_FAILURE_LEGS_WIRED is True but alert-canary.yml "
            "carries no 'Check for cancelled-but-failing main runs' "
            "step; if the step was renamed, update STEP_NAME in "
            "scripts/test_canary_summary_cancelled_failure_wiring_"
            "doc_drift.py in the same PR",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if CANCELLED_FAILURE_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds the CANCELLED_FAILURE_* env "
                "vars but docs/slo.md still describes the "
                "cancelled_failure_* legs as record-side only; update "
                "the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds no CANCELLED_FAILURE_* env "
                "vars but docs/slo.md's Alert-canary health entry "
                "does not state that the cancelled-failure legs are "
                "record-side only; the legs are being documented as "
                "workflow-bound while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if CANCELLED_FAILURE_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds the CANCELLED_FAILURE_* env "
                "vars but the runbook still describes the "
                "cancelled-failure legs as record-side only; update "
                "the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds no CANCELLED_FAILURE_* env "
                "vars but the runbook's canary section does not state "
                "that the cancelled-failure legs are record-side only; "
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
