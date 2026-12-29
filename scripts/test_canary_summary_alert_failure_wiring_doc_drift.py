#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's alert-failure legs
claim to ``alert-canary.yml``'s actual binding state (the
#1019/#1028/#1038 family's alert-health member, the record half of the
#1063 health step).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``alert_failure_status`` / ``alert_failure_count`` /
``alert_failure_startup_count`` / ``alert_failure_action`` legs - the
health step's measured window (``clean`` with both counts zero,
``failing`` with the in-window ``failure``/``startup_failure`` counts,
or ``query_error``), each defaulting to the literal ``unknown``, never
a clean-looking value. The step writes every one of those outputs to
``$GITHUB_OUTPUT`` on its exit paths (``alert_failure_status``,
``failure_count``, ``startup_failure_count``,
``alert_failure_action``), but the summary step's ``env:`` map binds
nothing from ``steps.alert-failure.outputs`` - so a canary run that
measured a failing alert workflow still records no leg for the one
window that is the alert layer's own health, the exact dead hand-off
the #1019 family exists to prevent (the health step's own comment
promises ``the outputs must still reach the summary step``; this suite
holds that promise to its recorded unwired state until the binding
lands).

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 19).
This suite holds the WORKFLOW half to its recorded state, the #25697
recorded-broken-state convention
``test_canary_summary_patrol_action_wiring_doc_drift`` established:
the summary step's ``env:`` map must bind ``ALERT_FAILURE_STATUS``,
``ALERT_FAILURE_COUNT``, ``ALERT_FAILURE_STARTUP_COUNT`` and
``ALERT_FAILURE_ACTION`` from the health step's outputs. While that
wiring is absent, the constant below records the absent state and the
docs must describe the legs as record-side only; the lane that lands
the workflow half MUST flip the constant in the same change. A
constant that disagrees with the tree fails here in both directions,
so the recorded state cannot silently rot.

The doc pins hold both docs to this recorded state, anchored to the
alert-failure legs' own names on either side of the flip (the #892 /
#884 collision class: a sibling entry's near-identical pending clause
must neither satisfy nor trip this pin).
"""

import re
import unittest

from lib_alert_canary_step import step_body

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = slo_pages()

# The recorded wiring state (#25697 convention): True since the
# workflow half landed - the summary step binds all four
# ALERT_FAILURE_* env vars from the health step's outputs. If the
# bindings are ever lost or a leg renamed, this constant disagrees
# with the tree and the suite fails here in both directions, so the
# recorded state cannot silently rot.
ALERT_FAILURE_LEGS_WIRED = True

_SUMMARY_STEP_NAME = "- name: Emit canary CI-observability summary"

# The summary step's env bindings for the legs. While unwired, none of
# the four may exist in the summary step (a binding whose mode leg
# does not read it would be the #972 dead-binding shape in the other
# direction; here the legs DO read them, so the binding alone would
# flip the record from unknown to measured - it must land with all
# four together, which the per-leg findall below checks as a set).
_SUMMARY_BIND_RES = [
    re.compile(r"^ {10}ALERT_FAILURE_(STATUS|COUNT|STARTUP_COUNT|ACTION):\s*\$\{\{", re.M)
]

# The docs' pending wording, anchored to this entry's own subject (the
# leg names themselves), so a sibling entry's pending clause - the
# patrol_liveness_action entry's near-identical sentence - cannot
# satisfy this pin. The phrases are whitespace-flexible joins (the
# #892 reflow-safe style), so a cosmetic re-wrap of either doc still
# matches while dropping or rewording the phrase still trips the
# assertion.
_SLO_PENDING_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The `alert_failure_*` legs are record-side only: "
            "the summary step does not yet bind them"
        ).split()
    ),
    re.IGNORECASE,
)
_RUNBOOK_PENDING_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The `alert_failure_*` legs are record-side only for "
            "now: the summary step does not yet bind them"
        ).split()
    ),
    re.IGNORECASE,
)


class CanarySummaryAlertFailureWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.summary_step = step_body(cls.canary_text, _SUMMARY_STEP_NAME)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the summary step binds the four
        # ALERT_FAILURE_* env vars, or none of them. A rename of the
        # step or a leg must trip here rather than silently flipping
        # every other case to the "wired" branch.
        binds = self._bindings()
        wired = len(binds) == 4
        if ALERT_FAILURE_LEGS_WIRED:
            self.assertTrue(
                wired,
                "ALERT_FAILURE_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the four "
                "ALERT_FAILURE_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertFalse(
                wired,
                "the summary step binds the ALERT_FAILURE_* env vars "
                f"({sorted(binds)!r}) but ALERT_FAILURE_LEGS_WIRED is "
                "still False; flip the constant in the same change "
                "that landed the wiring",
            )

    def test_unwired_step_has_no_partial_binding(self):
        # The inverse honesty arm: while the wiring is unwired, the
        # summary step must bind NONE of the four - a partial binding
        # (say STATUS without the counts) would flip one leg from
        # unknown to measured while its siblings stay unmeasured, the
        # exact half-wired record shape the #1019 family refuses. All
        # four land together or none.
        if ALERT_FAILURE_LEGS_WIRED:
            self.skipTest("the legs are wired; the bindings are required")
        binds = self._bindings()
        self.assertEqual(
            binds,
            set(),
            "the summary step binds some ALERT_FAILURE_* env vars "
            f"({sorted(binds)!r}) but not all four: a partial binding "
            "flips one leg to measured while its siblings read "
            "unknown; land all four together or none",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if ALERT_FAILURE_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds the ALERT_FAILURE_* env vars "
                "but docs/slo.md still describes the alert_failure_* "
                "legs as unbound; update the Alert-canary health entry "
                "in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds no ALERT_FAILURE_* env vars "
                "but docs/slo.md's Alert-canary health entry does not "
                "state that; the legs are being documented as "
                "workflow-bound while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if ALERT_FAILURE_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds the ALERT_FAILURE_* env vars "
                "but the runbook still describes the alert_failure_* "
                "legs as unbound; update the canary section in the "
                "wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds no ALERT_FAILURE_* env vars "
                "but the runbook's canary section does not state "
                "that; the legs are being taught as workflow-bound "
                "while only the script half is landed",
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
            "update _SUMMARY_STEP_NAME in "
            "scripts/test_canary_summary_alert_failure_wiring_doc_drift.py "
            "in the same PR",
        )

    def _bindings(self) -> set[str]:
        """The ALERT_FAILURE_* env keys the summary step binds."""
        found: set[str] = set()
        for pattern in _SUMMARY_BIND_RES:
            for match in pattern.finditer(self.summary_step):
                found.add(match.group(1))
        return found


if __name__ == "__main__":
    unittest.main()
