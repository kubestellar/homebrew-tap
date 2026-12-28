#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's event-caller legs
claim to ``alert-canary.yml``'s actual binding state (the
#1019/#1028/#1038 family's event-caller member, the record half of
the ``event-caller-failure-count`` mode's future step outputs).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``event_caller_status`` / ``event_caller_run_count`` /
``event_caller_action`` legs - the event-caller step's measured window
(``clean`` with the count at zero, ``detected`` with the in-window
``startup_failure`` count, or ``query_error``), each defaulting to the
literal ``unknown``, never a clean-looking value. The
``event-caller-failure-count`` mode of
``scripts/startup_failure_patrol.sh`` (issue #1108's class, seven
workflows after the #1132 widening keyed membership on the event)
landed with no workflow invoking it, so no step writes these
outputs yet; the legs land record-side first - exactly the order the
stuck and alert-failure legs took - and this suite holds the workflow
half to its recorded unwired state until the binding lands, the
#25697 recorded-broken-state convention
``test_canary_summary_alert_failure_wiring_doc_drift`` established.

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 20).
This suite holds the WORKFLOW half to its recorded state: the summary
step's ``env:`` map must bind ``EVENT_CALLER_STATUS``,
``EVENT_CALLER_RUN_COUNT`` and ``EVENT_CALLER_ACTION`` from the
event-caller step's outputs, and the step itself
(``Check for event-caller startup failures``) must land in the same
change that flips the recorded state, because a bound leg without its
measuring step is the #972 dead-binding shape in the other direction.
While that wiring is absent, the constants below record the absent
state and the docs must describe the mode as manually invoked; the
lane that lands the workflow half MUST flip the constants in the same
change. A constant that disagrees with the tree fails here in both
directions, so the recorded state cannot silently rot.
"""

import re
import unittest

from lib_alert_canary_step import step_body
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = slo_pages()

# The recorded wiring state (#25697 convention): True since the
# workflow half landed (issue #1110's wiring, the #1108 two-halves
# shape) - a step invokes
# startup_failure_patrol.sh event-caller-failure-count and the
# summary step binds all three EVENT_CALLER_* env vars from the
# event-caller step's outputs. If the bindings are ever lost or a
# leg renamed, this constant disagrees with the tree and the suite
# fails here in both directions, so the recorded state cannot
# silently rot.
EVENT_CALLER_LEGS_WIRED = True

_SUMMARY_STEP_NAME = "- name: Emit canary CI-observability summary"
_EVENT_CALLER_STEP_NAME = "event-caller startup failures"

# The summary step's env bindings for the legs, all three together or
# none (a partial binding flips one leg from unknown to measured
# while its siblings stay unmeasured, the exact half-wired record
# shape the #1019 family refuses).
_SUMMARY_BIND_RE = re.compile(
    r"^ {10}EVENT_CALLER_(STATUS|RUN_COUNT|ACTION):\s*\$\{\{", re.M
)

# The docs' manual-only wording, anchored to this entry's own subject
# (the mode's own name), so a sibling entry's pending clause - the
# stuck or alert-failure legs' near-identical sentences - cannot
# satisfy this pin. The phrases are whitespace-flexible joins (the
# #892 reflow-safe style), so a cosmetic re-wrap of either doc still
# matches while dropping or rewording the phrase still trips the
# assertion. The markdown emphasis around the phrase (both docs bold
# it) is tolerated by matching the words with optional non-word
# separators between them, the same tolerance the #892 class's
# punctuation drift demanded; the runbook's sentence names the mode
# in full ("the event-caller mode") where docs/slo.md's says "the
# mode", so each doc gets its own phrase.
_SLO_PENDING_RE = re.compile(
    r"[^A-Za-z0-9]*".join(
        re.escape(word)
        for word in (
            "No workflow invokes the mode yet"
        ).split()
    ),
    re.IGNORECASE,
)
_RUNBOOK_PENDING_RE = re.compile(
    r"[^A-Za-z0-9]*".join(
        re.escape(word)
        for word in (
            "No workflow invokes the event-caller mode yet"
        ).split()
    ),
    re.IGNORECASE,
)


class CanarySummaryEventCallerWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.summary_step = step_body(cls.canary_text, _SUMMARY_STEP_NAME)

    def _bindings(self) -> set[str]:
        """The EVENT_CALLER_* env keys the summary step binds."""
        found: set[str] = set()
        for match in _SUMMARY_BIND_RE.finditer(self.summary_step):
            found.add(match.group(1))
        return found

    def _step_invokes_mode(self) -> bool:
        """Whether any step of alert-canary.yml invokes the mode."""
        return (
            "startup_failure_patrol.sh event-caller-failure-count"
            in self.canary_text
        )

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: while unwired, the summary step binds
        # NONE of the three EVENT_CALLER_* env vars and no step
        # invokes the mode; when wired, all three bindings exist. A
        # rename of a leg must trip here rather than silently
        # flipping every other case to the "wired" branch.
        binds = self._bindings()
        if EVENT_CALLER_LEGS_WIRED:
            self.assertEqual(
                binds,
                {"STATUS", "RUN_COUNT", "ACTION"},
                "EVENT_CALLER_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the three "
                "EVENT_CALLER_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertEqual(
                binds,
                set(),
                "the summary step binds EVENT_CALLER_* env vars "
                f"({sorted(binds)!r}) but EVENT_CALLER_LEGS_WIRED is "
                "still False; flip the constant in the same change "
                "that landed the wiring",
            )

    def test_unwired_step_has_no_partial_binding(self):
        # The inverse honesty arm: while the wiring is unwired, the
        # summary step must bind NONE of the three - a partial
        # binding (say STATUS without the counts) would flip one leg
        # from unknown to measured while its siblings stay
        # unmeasured. All three land together or none.
        if EVENT_CALLER_LEGS_WIRED:
            self.skipTest("the legs are wired; the bindings are required")
        binds = self._bindings()
        self.assertEqual(
            binds,
            set(),
            "the summary step binds some EVENT_CALLER_* env vars "
            f"({sorted(binds)!r}) but not all three: a partial "
            "binding flips one leg to measured while its siblings "
            "read unknown; land all three together or none",
        )

    def test_unwired_workflow_never_invokes_the_mode(self):
        # The mode-invocation half of the recorded state: while the
        # legs are unwired, no step of alert-canary.yml may invoke
        # the event-caller-failure-count mode either - an invocation
        # without the summary bindings would measure the window and
        # file it while the record still carries no leg for it (the
        # measured-but-unrecorded shape). The wiring lands as one
        # change: step plus bindings plus constant flip.
        if EVENT_CALLER_LEGS_WIRED:
            self.skipTest("the legs are wired; the step is required")
        self.assertFalse(
            self._step_invokes_mode(),
            "alert-canary.yml invokes the event-caller-failure-count "
            "mode but EVENT_CALLER_LEGS_WIRED is still False; land "
            "the summary step's EVENT_CALLER_* bindings and flip the "
            "constant in the same change, or the run's measured "
            "window is invisible in the record",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if EVENT_CALLER_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds the EVENT_CALLER_* env vars "
                "but docs/slo.md still describes the "
                "event-caller-failure-count mode as manually "
                "invoked; update the Alert-canary health entry in "
                "the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds no EVENT_CALLER_* env vars "
                "but docs/slo.md's event-caller coverage-gap entry "
                "does not state that no workflow invokes the mode; "
                "the mode is being documented as workflow-bound "
                "while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if EVENT_CALLER_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds the EVENT_CALLER_* env vars "
                "but the runbook still describes the "
                "event-caller-failure-count mode as manually "
                "invoked; update the event-caller class section in "
                "the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds no EVENT_CALLER_* env vars "
                "but the runbook's event-caller class section does "
                "not state that no workflow invokes the mode; the "
                "mode is being taught as workflow-bound while only "
                "the script half is landed",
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
            "scripts/test_canary_summary_event_caller_wiring_doc_drift.py "
            "in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
