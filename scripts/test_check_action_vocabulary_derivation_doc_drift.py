#!/usr/bin/env python3
r"""Drift tests pinning the action-vocabulary derivation gate's doc
entries to ``actionlint.yml``'s actual wiring state.

The action-vocabulary derivation gate
(``scripts/check_action_vocabulary_derivation.py``, the script half of
the #1192 finding landed by #1193) holds the canary-summary action
guards to their ``*_ACTION_VOCABULARY`` constants through the shared
``in_action_vocabulary`` helper. The wiring half - one ``run:`` step
in the ``workflow-paths`` job of ``actionlint.yml`` - is specified in
issue #1194 and needs a workflows-capable lane or a maintainer to
land (this lane's token cannot push workflow files).

Until that step lands, the gate's only live surface is its regression
suite's real-repo test (the daily ``validate-formulae`` unittest
discovery), and the three documents that describe that surface must
say exactly that - not read as immediate main-side CI coverage. These
tests hold all three to the pending-wiring convention, in both
directions (the shape ``scripts/test_check_mode_arm_lockstep_doc_drift.py``
established for its gate):

- while no executed line of ``actionlint.yml`` runs the gate script,
  ``CONTRIBUTING.md``'s local-gates entry must carry the
  no-workflow-step wording naming the gate's actual surface, and the
  ``docs/slo.md`` and runbook entries must name the daily
  discovery as the gate's only CI surface;
- once a step that runs the script lands, the pending wording must be
  dropped/reworded in the same PR that lands it.

Detection is deliberately on the wiring act - a non-comment line of
the workflow carrying the script's invocation - not on step names, so
any wiring shape that runs the gate flips the state. All three pins
are anchored to this gate's own subject (the script path or its own
distinct pending phrases) and phrased distinctly from every sibling
gate's pending clause (#884's anchor rule: distinct wording per gate,
not just distinct placement). The shared helpers live in
``scripts/lib_wiring_doc_drift.py`` (the single home the jscpd
ratchet's baseline-0 policy demands).

Standard-library ``unittest`` only; run standalone or through the
discovery ``scripts/unittest_summary.sh`` runs in
``validate-formulae.yml``.
"""

import re
import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

_HERE = Path(__file__).resolve().parent
ACTIONLINT = _HERE.parent / ".github" / "workflows" / "actionlint.yml"
CONTRIBUTING = _HERE.parent / "CONTRIBUTING.md"

GATE_SCRIPT = Path("scripts/check_action_vocabulary_derivation.py")

# The wiring act: a non-comment line of actionlint.yml invoking the
# gate script (a comment-only mention would satisfy the naive regex).
_SCRIPT_LINE_RE = re.compile(r"check_action_vocabulary_derivation\.py")

# The pending wording CONTRIBUTING.md's local-gates entry must carry
# while the gate is unwired, phrased distinctly from every sibling
# gate's pending clause (see the module docstring). The entry lives
# inside a bash comment block, so its wrapped lines each carry a
# leading ``#`` the whitespace-flexible pin must bridge.
CONTRIBUTING_PENDING_RE = lib.reflow_safe(
    "No workflow step runs it (its live surface is # its suite's "
    "real-repo test in the daily validate-formulae unittest "
    "# discovery, the #1042-before-wiring shape)"
)
# The SLO entry's surface claim: names the daily discovery as where
# the gate's suite runs. Once the actionlint step lands, the entry
# must gain the step's immediate main-side coverage in the same PR
# (the flip the wired branch enforces by rejecting a doc that still
# carries only-discovery wording for the tested-in clause).
SLO_PENDING_RE = lib.reflow_safe(
    "which runs in the daily `validate-formulae` unittest discovery"
)
# The runbook's where-it-runs clause for triage step 21.
RUNBOOK_PENDING_RE = lib.reflow_safe(
    "The gate runs in the daily `validate-formulae` unittest discovery "
    "through its real-repo test"
)


class ActionVocabularyDerivationGateWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contributing_text = CONTRIBUTING.read_text(encoding="utf-8")
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = lib.RUNBOOK.read_text(encoding="utf-8")
        cls.actionlint_text = ACTIONLINT.read_text(encoding="utf-8")
        cls.wired = bool(lib.invocation_lines(cls.actionlint_text, _SCRIPT_LINE_RE))

    def test_no_comment_only_reference_hides_unwired_state(self):
        # The detector's self-check: actionlint.yml mentioning the
        # gate script only inside comments would leave ``wired``
        # false while the naive hit list is non-empty, so assert the
        # list is empty in that state. A rename of the script must
        # trip here rather than silently flipping every other case to
        # the "wired" branch through a failed regex; a script rename
        # updates this file in the same PR.
        if self.wired:
            self.assertNotEqual(
                lib.invocation_lines(self.actionlint_text, _SCRIPT_LINE_RE),
                [],
                "wired is true but no non-comment line runs "
                "check_action_vocabulary_derivation.py; the regex in "
                "this module no longer matches the workflow's wiring "
                "shape",
            )
        else:
            self.assertEqual(
                lib.invocation_lines(self.actionlint_text, _SCRIPT_LINE_RE),
                [],
                "actionlint.yml names check_action_vocabulary_derivation.py "
                "only in comments; if the script was renamed, update "
                "the regex in scripts/test_check_action_vocabulary_"
                "derivation_doc_drift.py in the same PR",
            )

    def test_gate_script_and_test_exist(self):
        # The docs name both files; neither may silently disappear.
        for path in (
            _HERE / GATE_SCRIPT.name,
            _HERE / "test_check_action_vocabulary_derivation.py",
        ):
            with self.subTest(path=path.name):
                self.assertTrue(
                    path.is_file(),
                    f"{path.name} does not exist: the {GATE_SCRIPT} "
                    "entries in CONTRIBUTING.md, docs/slo.md and the "
                    "failure runbook describe a gate that is gone; "
                    "update them together in the same PR",
                )

    def test_contributing_matches_wiring_state(self):
        # Anchored to this gate's own entry, both directions.
        if self.wired:
            self.assertNotRegex(
                self.contributing_text,
                CONTRIBUTING_PENDING_RE,
                "actionlint.yml runs check_action_vocabulary_derivation.py "
                "but CONTRIBUTING.md's local-gates entry still carries "
                "the no-workflow-step wording: drop it in the same PR "
                "that landed the wiring",
            )
        else:
            self.assertRegex(
                self.contributing_text,
                CONTRIBUTING_PENDING_RE,
                "actionlint.yml runs no check_action_vocabulary_derivation.py "
                "step but CONTRIBUTING.md's local-gates entry lacks the "
                "no-workflow-step wording for it (an entry that reads as "
                "live CI coverage for an unwired gate); add the pending "
                "clause in the same PR that adds the gate",
            )

    def test_slo_doc_matches_wiring_state(self):
        # While unwired, the SLO entry must name the daily discovery
        # as the gate's CI surface; once wired, the entry must not
        # still carry the discovery-only wording (the wiring PR
        # replaces it with the step's immediate main-side coverage).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml runs check_action_vocabulary_derivation.py "
                "but docs/slo.md still describes the gate's test surface "
                "as the daily discovery alone; name the step's immediate "
                "main-side coverage in the same PR that landed the "
                "wiring",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml runs no check_action_vocabulary_derivation.py "
                "step but docs/slo.md does not name the daily "
                "validate-formulae unittest discovery as the gate's "
                "suite surface; the entry would read as live CI "
                "coverage for an unwired gate",
            )

    def test_runbook_matches_wiring_state(self):
        # Same both-directions pin, runbook triage step 21 side.
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml runs check_action_vocabulary_derivation.py "
                "but the failure runbook's triage step 21 still says the "
                "gate runs only in the daily discovery; name the "
                "workflow-paths step in the same PR that landed the "
                "wiring",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml runs no check_action_vocabulary_derivation.py "
                "step but the failure runbook's triage step 21 does not "
                "state where the gate runs; the entry teaches a check "
                "the workflow-paths job does not run",
            )

    def test_docs_name_the_banner(self):
        # Both documents must keep naming the banner the gate prints,
        # so a maintainer triaging the failure can key on it whether
        # the red came from the daily suite or (once wired) the job.
        banner = "action-vocabulary derivation gate: FAIL"
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    banner,
                    text,
                    f"{name} no longer names the action-vocabulary "
                    "derivation gate's failure banner; the triage entry "
                    "and the SLO entry are keyed on it",
                )

    def test_docs_name_the_tracker(self):
        # The two operations documents must keep pointing at the
        # finding record that carries the gate's spec (#1192 for the
        # gate and its guards), so an applier who needs it can find
        # it. CONTRIBUTING.md cites the issue inline as "(issue
        # #1192)" rather than as a link.
        for name, text, needle in (
            ("docs/slo.md", self.slo_text, "issues/1192"),
            ("runbook", self.runbook_text, "issues/1192"),
            ("CONTRIBUTING.md", self.contributing_text, "#1192"),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    needle,
                    text,
                    f"{name} no longer cites #1192; the derivation "
                    "gate's finding record (the spec source for the "
                    "gate and its guards) is the spec for the script "
                    "half",
                )

    def test_runbook_keeps_the_manual_reproduction_while_unwired(self):
        # While the gate is unwired, the runbook must keep the
        # one-line local reproduction, so a maintainer reading the
        # triage entry can still run the check the banner belongs to.
        if self.wired:
            self.skipTest("gate is wired; the workflow step runs it")
        self.assertIn(
            "python3 scripts/check_action_vocabulary_derivation.py",
            self.runbook_text,
            "the runbook's triage entry no longer carries the local "
            "reproduction command for the unwired derivation gate; a "
            "reader cannot run the check the entry describes",
        )


if __name__ == "__main__":
    unittest.main()
