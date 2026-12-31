#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's push-dispatch
legs claim to ``alert-canary.yml``'s actual binding state (the
#1019/#978/#1028 family's push-dispatch member, the record half of
issue #1294's ``push-dispatch-failure-count`` mode).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``push_dispatch_status`` / ``push_dispatch_run_count`` /
``push_dispatch_action`` legs - the push-dispatch step's measured
window (``clean`` with the count at zero, ``detected`` with the
in-window count of push/workflow_dispatch runs that concluded
``startup_failure``, or ``query_error``), each defaulting to the
literal ``unknown``, never a clean-looking value. The mode behind the
legs is issue #1294's ``push-dispatch-failure-count`` (the
push/dispatch startup_failure class: runs whose event is ``push`` or
``workflow_dispatch`` that never started, the event-keyed complement
of the event-caller arm; the recorded live instance is this tap's
14-run OpenSSF Scorecard push streak of 2026-06-24..27), which landed
script-first through the same two-half shape every window family
took.

Like its stuck-inprogress and cancelled-failure siblings this family
landed wired end-to-end in one change: the ``Check for push/dispatch
startup failures`` step invokes ``startup_failure_patrol.sh
push-dispatch-failure-count`` and writes ``status=``/``count=``/
``push_dispatch_action=`` to ``$GITHUB_OUTPUT``, and the summary step
binds all three ``PUSH_DISPATCH_*`` env vars from that step's
outputs. This suite holds that recorded state, the #25697
recorded-broken-state convention: if the bindings are ever lost or a
leg renamed, the constant below disagrees with the tree and the suite
fails here in both directions, so the recorded state cannot silently
rot.

The census gate (``scripts/check_canary_summary_legs.py``) requires
this suite by name: the ``PUSH_DISPATCH`` leg family maps to the
``push_dispatch`` census token, and a family the mode reads with no
suite fails site 4. All the shared plumbing (the step slicer, the
env-key walk, the executed-line invocation test, the per-family
test base) comes from ``lib_canary_leg_wiring``, the move the
baseline-0 jscpd ratchet forced when the family grew past one
member.

Both documents anchor this entry's claim to the entry's own subject
- its legs' backtick-quoted env names, the #892 rule - and because
the family landed wired end-to-end, the wired branch's only job is
keeping record-side-only prose from re-attaching to this entry.
"""

import re
import unittest

from lib_canary_leg_wiring import (
    CanaryLegWiringTestCase,
    record_side_regex,
    step_invokes_mode,
    summary_bindings,
)

# The wiring-state constant, per the #25697 convention. It has read
# True since the workflow half landed: the step named `Check for
# push/dispatch startup failures` runs startup_failure_patrol.sh
# push-dispatch-failure-count and the summary step binds the three
# PUSH_DISPATCH_* env vars from the push-dispatch step's outputs.
# Should the bindings be lost or a leg renamed, this constant and the
# tree disagree, and the suite fails in both directions - the
# recorded state cannot rot silently.
PUSH_DISPATCH_LEGS_WIRED = True

# The summary step's env bindings, all three together or none: a
# partial binding flips one leg from unknown to measured while its
# siblings stay unmeasured, the half-wired record shape the #1019
# family refuses.
_SUMMARY_BIND_RE = re.compile(
    r"^ {10}PUSH_DISPATCH_(STATUS|RUN_COUNT|ACTION):\s*\$\{\{", re.M
)

# The mode-invocation half of the recorded state: an executed line of
# the canary naming the mode (the comment-does-not-wire rule).
_MODE_INVOCATION_RE = re.compile(
    r"startup_failure_patrol\.sh push-dispatch-failure-count"
)

# The docs' record-side-only wording, anchored to this entry's own
# subject (the legs' own env names), so a sibling entry's pending
# clause - the stuck, stranded-check or cancelled-failure legs'
# near-identical sentences - cannot satisfy this pin.
_RECORD_SIDE_RE = record_side_regex(
    "`push_dispatch_status`/`push_dispatch_run_count`/"
    "`push_dispatch_action`"
)
_RUNBOOK_RECORD_SIDE_RE = record_side_regex("push-dispatch")


class CanarySummaryPushDispatchWiringDocDriftTests(CanaryLegWiringTestCase):
    STEP_NAME = "- name: Check for push/dispatch startup failures"

    def _bindings(self) -> set[str]:
        """The PUSH_DISPATCH_* env keys the summary step binds."""
        return summary_bindings(_SUMMARY_BIND_RE, self.canary_text)

    def _step_invokes_mode(self) -> bool:
        """Whether any executed line of alert-canary.yml invokes the mode."""
        return step_invokes_mode(_MODE_INVOCATION_RE, self.canary_text)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the summary step either binds all
        # three PUSH_DISPATCH_* env vars or it does not. A rename
        # of a leg must trip here rather than silently flipping
        # every other case to the "wired" branch.
        binds = self._bindings()
        if PUSH_DISPATCH_LEGS_WIRED:
            self.assertEqual(
                binds,
                {"STATUS", "RUN_COUNT", "ACTION"},
                "PUSH_DISPATCH_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the three "
                "PUSH_DISPATCH_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertEqual(
                binds,
                set(),
                "the summary step binds PUSH_DISPATCH_* env vars "
                f"({sorted(binds)!r}) but PUSH_DISPATCH_LEGS_WIRED "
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
        if not PUSH_DISPATCH_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertTrue(
            self._step_invokes_mode(),
            "PUSH_DISPATCH_LEGS_WIRED is True and the summary step "
            "binds the PUSH_DISPATCH_* env vars, but no executed "
            "line of alert-canary.yml invokes the "
            "push-dispatch-failure-count mode: the bindings read outputs a "
            "step never writes; land the step or restore the unwired "
            "constant",
        )

    def test_wired_step_exists(self):
        # The step-name half: a rename of the step must trip here
        # with rename guidance, not silently empty the slicer every
        # other case's subject reads.
        if not PUSH_DISPATCH_LEGS_WIRED:
            self.skipTest("the legs are unwired; no step is expected")
        self.assertNotEqual(
            self.family_step,
            "",
            "PUSH_DISPATCH_LEGS_WIRED is True but alert-canary.yml "
            "carries no 'Check for push/dispatch startup failures' "
            "step; if the step was renamed, update STEP_NAME in "
            "scripts/test_canary_summary_push_dispatch_wiring_"
            "doc_drift.py in the same PR",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if PUSH_DISPATCH_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds the PUSH_DISPATCH_* env "
                "vars but docs/slo.md still describes the "
                "push_dispatch_* legs as record-side only; update "
                "the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds no PUSH_DISPATCH_* env "
                "vars but docs/slo.md's Alert-canary health entry "
                "does not state that the push-dispatch legs are "
                "record-side only; the legs are being documented as "
                "workflow-bound while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if PUSH_DISPATCH_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds the PUSH_DISPATCH_* env "
                "vars but the runbook still describes the "
                "push-dispatch legs as record-side only; update "
                "the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds no PUSH_DISPATCH_* env "
                "vars but the runbook's canary section does not state "
                "that the push-dispatch legs are record-side only; "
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
