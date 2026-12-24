#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's stranded-check legs
claim to ``alert-canary.yml``'s actual binding state (the
#1019/#1028/#1038 family's stranded-check member, the record half of
the ``stranded-check-count`` mode's future step outputs, the #1147
folded finding's record half).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``stranded_check_status`` / ``stranded_check_run_count`` /
``stranded_check_action`` legs - the stranded-check step's measured
window (``clean`` with the count at zero, ``stranded`` with the
in-window stranded-check count, or ``query_error``), each defaulting to
the literal ``unknown``, never a clean-looking value. The
``stranded-check-count`` mode of ``scripts/startup_failure_patrol.sh``
(issue #1158's detection half, landed as PR #1160, folded into tracker
#1147) runs with no workflow invoking it, so no step writes these
outputs yet; the legs land record-side first - exactly the order the
stuck, alert-health and event-caller legs took - and this suite holds
the workflow half to its recorded unwired state until the binding
lands, the #25697 recorded-broken-state convention
``test_canary_summary_alert_failure_wiring_doc_drift`` established.

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 21).
This suite holds the WORKFLOW half to its recorded state: the summary
step's ``env:`` map must bind ``STRANDED_CHECK_STATUS``,
``STRANDED_CHECK_RUN_COUNT`` and ``STRANDED_CHECK_ACTION`` from the
stranded-check step's outputs, and the step itself
(``Check for stranded checks``) must land in the same change that
flips the recorded state, because a bound leg without its measuring
step is the #972 dead-binding shape in the other direction. While that
wiring is absent, the constant below records the absent state and the
docs must describe the legs as record-side only; the lane that lands
the workflow half MUST flip the constant in the same change. A
constant that disagrees with the tree fails here in both directions,
so the recorded state cannot silently rot.

The two sites the record-side-first order leaves open carry ledgered
exemptions (``scripts/canary-summary-leg-ledger.json``, the #1111
event-caller landing's shape): ``workflow-env`` (this suite's subject)
and ``wiring-suite`` (this file itself, whose name must carry the
census token ``stranded`` the ``STRANDED_CHECK_*`` family derives to).
"""

import re
import unittest
from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

from lib_alert_canary_step import step_body

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = REPO_ROOT / "docs" / "slo.md"

# The recorded wiring state (#25697 convention): True since the
# workflow half landed - the `Check for stranded checks` step invokes
# startup_failure_patrol.sh stranded-check-count and the summary step
# binds all three STRANDED_CHECK_* env vars from the stranded-check
# step's outputs. If the bindings are ever lost or a leg renamed, this
# constant disagrees with the tree and the suite fails here in both
# directions, so the recorded state cannot silently rot.
STRANDED_CHECK_LEGS_WIRED = True

_SUMMARY_STEP_NAME = "- name: Emit canary CI-observability summary"
_STRANDED_STEP_NAME = "- name: Check for stranded checks"

# The summary step's env bindings for the legs, all three together or
# none (a partial binding flips one leg from unknown to measured
# while its siblings stay unmeasured, the exact half-wired record
# shape the #1019 family refuses).
_SUMMARY_BIND_RE = re.compile(
    r"^ {10}STRANDED_CHECK_(STATUS|RUN_COUNT|ACTION):\s*\$\{\{", re.M
)

# The mode-invocation half of the recorded state: an executed line of
# the canary naming the mode (the comment-does-not-wire rule the
# wiring family carries; alert-canary.yml's summary-step comment
# already names the stranded legs' spec, and a comment must never
# count as the wiring act).
_MODE_INVOCATION_RE = re.compile(r"startup_failure_patrol\.sh stranded-check-count")

# The docs' record-side-only wording, anchored to this entry's own
# subject (the legs' own env names), so a sibling entry's pending
# clause - the stuck or event-caller legs' near-identical sentences -
# cannot satisfy this pin. The phrases are whitespace-flexible joins
# (the #892 reflow-safe style), so a cosmetic re-wrap of either doc
# still matches while dropping or rewording the phrase still trips the
# assertion.
_RECORD_SIDE_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The `stranded_check_status`/`stranded_check_run_count`/"
            "`stranded_check_action` legs are record-side only"
        ).split()
    ),
    re.IGNORECASE,
)
_RUNBOOK_RECORD_SIDE_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "The stranded-check legs are record-side only"
        ).split()
    ),
    re.IGNORECASE,
)


class CanarySummaryStrandedWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.summary_step = step_body(cls.canary_text, _SUMMARY_STEP_NAME)
        cls.stranded_step = step_body(cls.canary_text, _STRANDED_STEP_NAME)

    def _bindings(self) -> set[str]:
        """The STRANDED_CHECK_* env keys the summary step binds."""
        found: set[str] = set()
        for match in _SUMMARY_BIND_RE.finditer(self.summary_step):
            found.add(match.group(1))
        return found

    def _step_invokes_mode(self) -> bool:
        """Whether any executed line of alert-canary.yml invokes the mode."""
        return any(
            _MODE_INVOCATION_RE.search(line)
            and not line.lstrip().startswith("#")
            for line in self.canary_text.splitlines()
        )

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: while unwired, the summary step binds
        # NONE of the three STRANDED_CHECK_* env vars and no executed
        # line invokes the mode; when wired, all three bindings exist.
        # A rename of a leg must trip here rather than silently
        # flipping every other case to the "wired" branch.
        binds = self._bindings()
        if STRANDED_CHECK_LEGS_WIRED:
            self.assertEqual(
                binds,
                {"STATUS", "RUN_COUNT", "ACTION"},
                "STRANDED_CHECK_LEGS_WIRED is True but the summary "
                f"step binds only {sorted(binds)!r} of the three "
                "STRANDED_CHECK_* env vars; either the bindings were "
                "lost (restore them) or the constant was flipped on "
                "a head that still lacks them (restore the constant)",
            )
        else:
            self.assertEqual(
                binds,
                set(),
                "the summary step binds STRANDED_CHECK_* env vars "
                f"({sorted(binds)!r}) but STRANDED_CHECK_LEGS_WIRED is "
                "still False; flip the constant in the same change "
                "that landed the wiring",
            )

    def test_unwired_step_has_no_partial_binding(self):
        # The inverse honesty arm: while the wiring is unwired, the
        # summary step must bind NONE of the three - a partial
        # binding (say STATUS without the counts) would flip one leg
        # from unknown to measured while its siblings stay
        # unmeasured. All three land together or none.
        if STRANDED_CHECK_LEGS_WIRED:
            self.skipTest("the legs are wired; the bindings are required")
        binds = self._bindings()
        self.assertEqual(
            binds,
            set(),
            "the summary step binds some STRANDED_CHECK_* env vars "
            f"({sorted(binds)!r}) but not all three: a partial "
            "binding flips one leg to measured while its siblings "
            "read unknown; land all three together or none",
        )

    def test_unwired_workflow_never_invokes_the_mode(self):
        # The mode-invocation half of the recorded state: while the
        # legs are unwired, no executed line of alert-canary.yml may
        # invoke the stranded-check-count mode either - an invocation
        # without the summary bindings would measure the window and
        # file it while the record still carries no leg for it (the
        # measured-but-unrecorded shape). The wiring lands as one
        # change: step plus bindings plus constant flip. The
        # comment-does-not-wire rule keeps the summary step's own
        # spec comments from counting as the invocation.
        if STRANDED_CHECK_LEGS_WIRED:
            self.skipTest("the legs are wired; the step is required")
        self.assertFalse(
            self._step_invokes_mode(),
            "alert-canary.yml invokes the stranded-check-count "
            "mode but STRANDED_CHECK_LEGS_WIRED is still False; land "
            "the summary step's STRANDED_CHECK_* bindings and flip "
            "the constant in the same change, or the run's measured "
            "window is invisible in the record",
        )

    def test_unwired_workflow_has_no_stranded_step(self):
        # The step-name half: while the legs are unwired, the
        # `Check for stranded checks` step must not exist - a step
        # that writes outputs nothing reads is the #972 dead-binding
        # shape in the other direction (and the runbook's parked
        # wording names this step as the workflow half's spec).
        if STRANDED_CHECK_LEGS_WIRED:
            self.skipTest("the legs are wired; the step is required")
        self.assertEqual(
            self.stranded_step,
            "",
            "alert-canary.yml carries a 'Check for stranded checks' "
            "step but STRANDED_CHECK_LEGS_WIRED is still False and "
            "the summary step binds no STRANDED_CHECK_* env vars: a "
            "step whose outputs nothing reads is a dead hand-off "
            "(land the bindings and flip the constant in the same "
            "change, or drop the step)",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if STRANDED_CHECK_LEGS_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds the STRANDED_CHECK_* env vars "
                "but docs/slo.md still describes the "
                "stranded_check_* legs as record-side only; update "
                "the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _RECORD_SIDE_RE,
                "the summary step binds no STRANDED_CHECK_* env vars "
                "but docs/slo.md's Alert-canary health entry does not "
                "state that the stranded-check legs are record-side "
                "only; the legs are being documented as workflow-bound "
                "while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if STRANDED_CHECK_LEGS_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds the STRANDED_CHECK_* env vars "
                "but the runbook still describes the stranded-check "
                "legs as record-side only; update the canary section "
                "in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_RECORD_SIDE_RE,
                "the summary step binds no STRANDED_CHECK_* env vars "
                "but the runbook's canary section does not state that "
                "the stranded-check legs are record-side only; the "
                "legs are being taught as workflow-bound while only "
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
            "scripts/test_canary_summary_stranded_wiring_doc_drift.py "
            "in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
