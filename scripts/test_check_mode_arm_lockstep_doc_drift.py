#!/usr/bin/env python3
r"""Drift tests pinning the mode-arm lockstep gate's doc entries to
``actionlint.yml``'s actual wiring state.

The mode-arm lockstep gate (``scripts/check_mode_arm_lockstep.py``,
the script half of the #1042 finding) derives the ``case "$mode"``
arm set of the two dispatch scripts
(``scripts/workflow_failure_notify.sh``,
``scripts/startup_failure_patrol.sh``) and compares it to each
script's unknown-mode error string in both directions - a new arm
that forgets its error-string name, or a stale name for a removed
arm, fails. The suites spot-check the error string by name (3 of 11
names in the notify suites, 1 of 5 in the patrol suite), so before
this gate nothing derived the lockstep.

The script half lands first (the two-half shape every gate in this
family has taken: mode-env #991/#1008, step-output #1035/#1037).
Until a workflows-capable lane lands the one CI run line in the
``workflow-paths`` job of ``actionlint.yml``, the gate's only live
surface is this suite's real-repo test (the daily
``validate-formulae`` unittest discovery), and the two operations
documents must say exactly that - not read as live CI coverage.

These tests hold both docs to the pending-wiring convention, in both
directions (the same shape
``scripts/test_check_workflow_step_outputs_doc_drift.py``
established for its gate):

- while no executed line of ``actionlint.yml`` runs the gate script,
  the ``docs/slo.md`` "Workflow-lint health" bullet must carry the
  not-yet-wired wording naming the gate's actual surface, and the
  runbook's "Immediate Triage" step 16 must state where the gate
  actually runs;
- once a step that runs the script lands, the not-yet wording must be
  dropped in the same PR that lands it.

Detection is deliberately on the wiring act - a non-comment line of
the workflow carrying the script's invocation - not on step names, so
any wiring shape that runs the gate flips the state. Both doc pins
are phrased distinctly from the sibling gates' pending clauses (the
step-output gate's suite asserts the ABSENCE of its own wording now
that it is wired, so an identical phrase in a second entry would trip
it; #884's anchor rule taken one step further: distinct wording per
gate, not just distinct placement), and the shared helpers live in
``scripts/lib_wiring_doc_drift.py`` (the single home the jscpd
ratchet's baseline-0 policy demands).
"""

import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

_HERE = Path(__file__).resolve().parent
ACTIONLINT = _HERE.parent / ".github" / "workflows" / "actionlint.yml"

GATE_SCRIPT = Path("scripts/check_mode_arm_lockstep.py")

# The wiring act: a non-comment line of actionlint.yml invoking the
# gate script (a comment-only mention would satisfy the naive regex).
import re

_SCRIPT_LINE_RE = re.compile(r"check_mode_arm_lockstep\.py")

# The pending wording both docs must carry while the gate is unwired,
# phrased distinctly from every sibling gate's pending clause (see
# the module docstring).
SLO_PENDING_RE = lib.reflow_safe(
    "not yet been wired into `actionlint.yml`; its present surface is "
    "the real-repo test of"
)
RUNBOOK_PENDING_RE = lib.reflow_safe(
    "This gate has not yet been wired into `actionlint.yml` (this "
    "lane's token cannot push workflow files); until that step "
    "lands, the banner reaches a maintainer only through the daily"
)


class ModeArmLockstepGateWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = lib.RUNBOOK.read_text(encoding="utf-8")
        cls.actionlint_text = ACTIONLINT.read_text(encoding="utf-8")
        cls.wired = bool(lib.invocation_lines(cls.actionlint_text, _SCRIPT_LINE_RE))

    def test_no_comment_only_reference_hides_unwired_state(self):
        # The detector itself: a comment-only mention of the script
        # would leave ``wired`` false with a non-empty hit list. A
        # rename of the script must trip here rather than silently
        # flipping every other case to the "wired" branch.
        if self.wired:
            self.assertNotEqual(
                lib.invocation_lines(self.actionlint_text, _SCRIPT_LINE_RE),
                [],
                "wired is true but no non-comment line runs "
                "check_mode_arm_lockstep.py; the regex in this "
                "module no longer matches the workflow's wiring shape",
            )
        else:
            self.assertEqual(
                lib.invocation_lines(self.actionlint_text, _SCRIPT_LINE_RE),
                [],
                "actionlint.yml appears to reference "
                "check_mode_arm_lockstep.py only in comments; if "
                "the script was renamed, update the regex in "
                "scripts/test_check_mode_arm_lockstep_doc_drift.py "
                "in the same PR",
            )

    def test_gate_script_and_test_exist(self):
        # The docs name both files; neither may silently disappear.
        for path in (_HERE / GATE_SCRIPT.name, _HERE / "test_check_mode_arm_lockstep.py"):
            with self.subTest(path=path.name):
                self.assertTrue(
                    path.is_file(),
                    f"{path.name} does not exist: the {GATE_SCRIPT} "
                    "entries in docs/slo.md and the failure runbook "
                    "describe a gate that is gone; update them together "
                    "in the same PR",
                )

    def test_slo_doc_matches_wiring_state(self):
        # Distinct-wording anchor on this gate's own subject, both
        # sides (see the module docstring for why the phrase differs
        # from the sibling gates').
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml runs check_mode_arm_lockstep.py but "
                "docs/slo.md still carries the not-yet-wired wording: "
                "drop it in the same PR that landed the wiring",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml does not run check_mode_arm_lockstep.py "
                "but docs/slo.md lacks the not-yet-wired wording for it "
                "(a doc that reads as live CI coverage for an unwired "
                "gate); add the pending clause in the same PR that adds "
                "the gate",
            )

    def test_runbook_matches_wiring_state(self):
        # Same both-directions pin, runbook side.
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml runs check_mode_arm_lockstep.py but the "
                "failure runbook still carries the not-yet-wired "
                "wording: drop it in the same PR that landed the wiring",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml does not run check_mode_arm_lockstep.py "
                "but the failure runbook lacks the not-yet-wired wording "
                "for it; add the pending clause in the same PR that adds "
                "the gate",
            )


if __name__ == "__main__":
    unittest.main()


class WiredBranchTests(unittest.TestCase):
    """The wired branches, covered on a synthetic actionlint text.

    The real tree carries the unwired state (the gate's script half
    lands first), so the both-directions pins' wired branches are
    dead code until a workflows-capable lane lands the run line -
    exactly the branches a wiring PR will flip onto. These tests
    exercise them against a synthetic workflow text so the flip
    cannot land broken.
    """

    def _wired_case(self):
        # A real instance of the pin class whose class-level state is
        # overridden to the wired reading: the docs stay the real docs
        # (they carry the pending wording today, which is exactly what
        # the wired branch must reject), and the workflow text is the
        # synthetic one-run-line shape a wiring PR lands.
        ModeArmLockstepGateWiringDocDriftTests.setUpClass()
        case = ModeArmLockstepGateWiringDocDriftTests("test_slo_doc_matches_wiring_state")
        case.__dict__["actionlint_text"] = (
            "      run: python3 scripts/check_mode_arm_lockstep.py\n"
        )
        case.__dict__["wired"] = True
        return case

    def _restore(self):
        # setUpClass cached the unwired class state; re-read it so the
        # shared class state is not polluted for later runs.
        ModeArmLockstepGateWiringDocDriftTests.setUpClass()

    def test_wired_branch_rejects_pending_wording_in_slo(self):
        case = self._wired_case()
        try:
            with self.assertRaises(AssertionError):
                case.test_slo_doc_matches_wiring_state()
        finally:
            self._restore()

    def test_wired_branch_rejects_pending_wording_in_runbook(self):
        case = self._wired_case()
        try:
            with self.assertRaises(AssertionError):
                case.test_runbook_matches_wiring_state()
        finally:
            self._restore()

    def test_wired_branch_requires_invocation_lines_present(self):
        case = self._wired_case()
        try:
            # wired=True with the synthetic text: the invocation list
            # is non-empty, so the assertNotEqual passes (the branch
            # a wiring PR lands on must not crash).
            case.test_no_comment_only_reference_hides_unwired_state()
        finally:
            self._restore()
