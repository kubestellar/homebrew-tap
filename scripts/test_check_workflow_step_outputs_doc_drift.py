#!/usr/bin/env python3
r"""Drift tests pinning the step-output gate's doc entries to
``actionlint.yml``'s actual wiring state.

The workflow step-output gate
(``scripts/check_workflow_step_outputs.py``, the script half of the
#1034 finding) checks every ``steps.<id>.outputs.<key>`` read against
the writes of the id's step - GitHub Actions renders a read of an
unwritten key as the empty string with no error, so an
``|| 'default'`` fallback silently converts the dead hand-off into a
plausible-looking value (the live instance: alert-canary.yml's #971
wiring bound ``RUN_COUNT`` from ``steps.alert-liveness.outputs.
run_count`` the alert-liveness step has never written, and the
binding read ``unknown`` in the step env of every canary run since
2026-12-11, papered over only by the summary step's own re-query).

The script half lands first (the two-half shape every gate in this
family has taken: mode-env #991/#1008, count-drift #970/#997). Until
a workflows-capable lane lands the one CI run line in the
``workflow-paths`` job of ``actionlint.yml``, the gate's only live
surface is this suite's real-repo test (the daily
``validate-formulae`` unittest discovery), and the two operations
documents must say exactly that - not read as live CI coverage.

These tests hold both docs to the pending-wiring convention, in both
directions (the same shape
``scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py``
established for its gate):

- while no executed line of ``actionlint.yml`` runs the gate script,
  the ``docs/slo.md`` "Workflow-lint health" bullet must carry the
  not-yet-wired wording naming the gate's actual surface, and the
  runbook's "Immediate Triage" step 15 must state where the gate
  actually runs;
- once a step that runs the script lands, the not-yet wording must be
  dropped in the same PR that lands it.

Detection is deliberately on the wiring act - a non-comment line of
the workflow carrying the script's invocation - not on step names, so
any wiring shape that runs the gate flips the state. Both doc pins are
anchored to this gate's own subject (the script path) on both sides of
the flip (#884: an un-anchored assertNotRegex over the whole document
trips a sibling entry's correct pending clause).
"""

import re
import unittest
from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

RUNBOOK = runbook_pages()
_HERE = Path(__file__).resolve().parent
SLO_DOC = _HERE.parent / "docs" / "slo.md"
ACTIONLINT = _HERE.parent / ".github" / "workflows" / "actionlint.yml"

GATE_SCRIPT = Path("scripts/check_workflow_step_outputs.py")

# The wiring act: a non-comment line of actionlint.yml invoking the
# gate script (a comment-only mention would satisfy the naive regex).
_SCRIPT_LINE_RE = re.compile(r"check_workflow_step_outputs\.py")


def _invocation_lines(workflow_text: str) -> list[str]:
    """Non-comment lines of ``workflow_text`` that run the gate script."""
    hits = []
    for line in workflow_text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if _SCRIPT_LINE_RE.search(line):
            hits.append(line)
    return hits


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Whitespace-flexible regex for a wrapped doc phrase."""
    joined = r"\s+".join(re.escape(word) for word in phrase.split())
    return re.compile(joined)


# The pending wording both docs must carry while the gate is unwired,
# anchored to this gate's own subject (the script path) so a sibling
# entry's pending clause cannot satisfy or trip either branch (#884).
SLO_PENDING_RE = _reflow_safe(
    "not yet wired into `actionlint.yml`: its live surface today is "
    "the real-repo test of"
)
RUNBOOK_PENDING_RE = _reflow_safe(
    "The gate is not yet wired into `actionlint.yml` (this lane's "
    "token cannot push workflow files); until that step lands, the "
    "banner reaches a maintainer only through the daily"
)


class StepOutputGateWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.actionlint_text = ACTIONLINT.read_text(encoding="utf-8")
        cls.wired = bool(_invocation_lines(cls.actionlint_text))

    def test_no_comment_only_reference_hides_unwired_state(self):
        # The detector itself: a comment-only mention of the script
        # would leave ``wired`` false with a non-empty hit list. A
        # rename of the script must trip here rather than silently
        # flipping every other case to the "wired" branch.
        if self.wired:
            self.assertNotEqual(
                _invocation_lines(self.actionlint_text),
                [],
                "wired is true but no non-comment line runs "
                "check_workflow_step_outputs.py; the regex in this "
                "module no longer matches the workflow's wiring shape",
            )
        else:
            self.assertEqual(
                _invocation_lines(self.actionlint_text),
                [],
                "actionlint.yml appears to reference "
                "check_workflow_step_outputs.py only in comments; if "
                "the script was renamed, update the regex in "
                "scripts/test_check_workflow_step_outputs_doc_drift.py "
                "in the same PR",
            )

    def test_gate_script_and_test_exist(self):
        # The docs name both files; neither may silently disappear.
        for path in (_HERE / GATE_SCRIPT.name, _HERE / "test_check_workflow_step_outputs.py"):
            with self.subTest(path=path.name):
                self.assertTrue(
                    path.is_file(),
                    f"{path.name} does not exist: the {GATE_SCRIPT} "
                    "entries in docs/slo.md and the failure runbook "
                    "describe a gate that is gone; update them together "
                    "in the same PR",
                )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this gate's own subject on both sides (#884).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml runs the step-output gate but "
                "docs/slo.md still describes it as unwired; update the "
                "Workflow-lint health bullet in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml runs no step-output gate step but "
                "docs/slo.md's Workflow-lint health bullet does not "
                "state that; the gate is being documented as live CI "
                "coverage while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml runs the step-output gate but the "
                "runbook's triage step 15 still says it is unwired; "
                "drop the where-it-runs clause in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's triage step 15 does not state "
                "where the step-output gate runs while actionlint.yml "
                "carries no step for it; the entry teaches a check the "
                "workflow-paths job does not run",
            )

    def test_docs_name_the_banner(self):
        # Both documents must keep naming the banner the gate prints,
        # so a maintainer triaging the failure can key on it whether
        # the red came from the daily suite or (once wired) the job.
        banner = "workflow step-output gate: FAIL"
        for name, text in (("docs/slo.md", self.slo_text), ("runbook", self.runbook_text)):
            with self.subTest(doc=name):
                self.assertIn(
                    banner,
                    text,
                    f"{name} no longer names the step-output gate's "
                    "failure banner; the triage entry and the SLO "
                    "bullet are keyed on it",
                )

    def test_runbook_names_the_manual_reproduction(self):
        # While the gate is unwired, the runbook must keep the
        # one-line local reproduction, so a maintainer reading the
        # triage entry can still run the check the banner belongs to.
        if self.wired:
            self.skipTest("gate is wired; manual line optional")
        self.assertIn(
            f"python3 {GATE_SCRIPT.as_posix()}",
            self.runbook_text,
            "the runbook's triage entry no longer carries the local "
            "reproduction command for the unwired step-output gate; a "
            "reader cannot run the check the entry describes",
        )

    def test_docs_name_the_tracker(self):
        # Both docs must keep pointing at the issue that carries the
        # wiring's record, in either state, so an applier who needs
        # the step's spec can find it.
        for name, text in (("docs/slo.md", self.slo_text), ("runbook", self.runbook_text)):
            with self.subTest(doc=name):
                self.assertIn(
                    "issues/1034",
                    text,
                    f"{name} no longer links #1034; the step-output "
                    "gate's finding record (the spec source for the "
                    "wiring line and the run_count fix) is the spec "
                    "for both halves",
                )


if __name__ == "__main__":
    unittest.main()
