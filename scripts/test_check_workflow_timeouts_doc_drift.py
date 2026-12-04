#!/usr/bin/env python3
"""Drift tests for the job-timeout-gate entries in ``docs/slo.md`` and
``runbooks/scheduled-workflow-failure.md``.

The workflow job-timeout gate
(``scripts/check_workflow_timeouts.py``, landed in #807) is wired into
the ``workflow-paths`` job of ``actionlint.yml`` (#812), and the two
operations documents describe that wiring:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   the job that runs it, its test module, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 8 names the same banner and the check/job that prints it, so a
   maintainer triaging the failure knows what to do without reading
   the gate script's source.

These tests exist so the docs and the files they describe cannot drift
apart silently: the gate can be re-homed to another job or renamed, and
the wiring step is a single ``run:`` line in ``actionlint.yml`` whose
removal would leave both documents misstating CI behaviour. If any
pinned fact changes, the docs and these tests must change together in
the same PR.

Written as a standalone ``unittest`` module (no third-party
dependencies, same discipline as
``scripts/test_pr_target_startup_failure_doc_drift.py``) so it is
discovered by ``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml``.
"""

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
ACTIONLINT_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "actionlint.yml"
GATE_SCRIPT = REPO_ROOT / "scripts" / "check_workflow_timeouts.py"
GATE_TEST = REPO_ROOT / "scripts" / "test_check_workflow_timeouts.py"
SLO_DOC = REPO_ROOT / "docs" / "slo.md"
RUNBOOK = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"

GATE_SCRIPT_PATH = "scripts/check_workflow_timeouts.py"
GATE_TEST_PATH = "scripts/test_check_workflow_timeouts.py"
GATE_JOB_NAME = "path filters cover invoked files"
GATE_BANNER = "workflow job-timeout gate: FAIL"


class CheckWorkflowTimeoutsDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow_text = ACTIONLINT_WORKFLOW.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The facts the docs state still hold in the repository.
    # ------------------------------------------------------------------
    def test_gate_script_and_test_exist(self):
        for path in (GATE_SCRIPT, GATE_TEST):
            with self.subTest(path=path.name):
                self.assertTrue(
                    path.is_file(),
                    f"{path.name} does not exist: the job-timeout-gate "
                    "entries in docs/slo.md and the failure runbook "
                    "describe a gate that is gone; update them together "
                    "in the same PR",
                )

    def test_gate_still_runs_in_the_workflow_paths_job(self):
        # The docs name the `workflow-paths` job ("path filters cover
        # invoked files") as the gate's home. The wiring is one `run:`
        # step inside that job (#812); its removal would leave both
        # documents misstating CI behaviour.
        self.assertIn(
            f"run: python3 {GATE_SCRIPT_PATH}",
            self.workflow_text,
            "actionlint.yml no longer runs the job-timeout gate: the "
            "docs/slo.md bullet and the runbook's step 8 describe "
            "wiring that is not there; update the docs and this test "
            "in the same PR",
        )

    def test_gate_banner_text_is_unchanged(self):
        # Both documents name the exact banner the gate prints on
        # failure; the runbook's triage entry is keyed on it.
        self.assertIn(
            GATE_BANNER,
            GATE_SCRIPT.read_text(encoding="utf-8"),
            "the gate no longer prints the banner the docs name: keep "
            "scripts/check_workflow_timeouts.py, docs/slo.md and the "
            "runbook's step 8 in sync in the same PR",
        )

    # ------------------------------------------------------------------
    # 2. The docs still carry their entries.
    # ------------------------------------------------------------------
    def test_slo_doc_mentions_the_gate(self):
        for needle in (
            GATE_SCRIPT_PATH,
            GATE_TEST_PATH,
            GATE_JOB_NAME,
            GATE_BANNER,
        ):
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    self.slo_text,
                    f"docs/slo.md no longer mentions {needle!r}: its "
                    "job-timeout-gate bullet would misstate the "
                    "workflow-lint signal surface",
                )

    def test_runbook_triage_entry_names_the_gate(self):
        for needle in (GATE_BANNER, GATE_JOB_NAME, GATE_SCRIPT_PATH):
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    self.runbook_text,
                    f"the failure runbook no longer mentions {needle!r} "
                    "in its job-timeout triage entry: a maintainer "
                    "triaging this failure would have to read the gate "
                    "script's source",
                )


if __name__ == "__main__":
    unittest.main()
