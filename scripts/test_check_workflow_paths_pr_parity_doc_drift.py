#!/usr/bin/env python3
"""Drift tests for the PR-filter-parity gate's entries in the operations docs.

``scripts/check_workflow_paths.py --pr-filter-parity`` (the second mode of
the workflow path-filter gate module, added for the #866 drift class where
a workflow's dorny/paths-filter list and its ``on.push.paths`` list
diverge — the #731 shape) is accompanied by documentation:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate
   mode, its test module, and the banner it prints on failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 11 names the same banner and the check/job that prints it, so a
   maintainer triaging the failure knows what to do without reading the
   gate script's source.

These tests exist so the docs and the files they describe cannot drift
apart silently: the parity mode can be renamed or re-homed, and a reader
of either document would be left mis-stating CI behaviour. If any pinned
fact changes, the docs and these tests must change together in the same
PR.

Written as a standalone ``unittest`` module (no third-party
dependencies, same discipline as
``scripts/test_check_workflow_timeouts_doc_drift.py``) so it is
discovered by ``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml``.
"""
from __future__ import annotations

import unittest
from pathlib import Path


# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
GATE_SCRIPT = REPO_ROOT / "scripts" / "check_workflow_paths.py"
GATE_TEST = REPO_ROOT / "scripts" / "test_check_workflow_paths.py"
SLO_DOC = slo_pages()

GATE_SCRIPT_PATH = "scripts/check_workflow_paths.py"
GATE_TEST_PATH = "scripts/test_check_workflow_paths.py"
GATE_JOB_NAME = "path filters cover invoked files"
GATE_BANNER = "workflow PR-filter parity gate: FAIL"
GATE_MODE = "--pr-filter-parity"


class CheckWorkflowPathsPrParityDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        # The files both documents describe; read once so the existence
        # check below and the needle checks share the same tuple.
        cls.described_paths = (GATE_SCRIPT, GATE_TEST)

    # ------------------------------------------------------------------
    # 1. The facts the docs state still hold in the repository.
    # ------------------------------------------------------------------
    def test_gate_script_and_test_exist(self):
        for path in self.described_paths:
            self.assertTrue(
                path.is_file(),
                f"{path.name} does not exist: the PR-filter-parity "
                "entries in docs/slo.md and the failure runbook "
                "describe a gate mode that is gone; update them "
                "together in the same PR",
            )

    def test_gate_still_prints_the_banner(self):
        # Both documents name the exact banner the gate prints on
        # failure; the runbook's triage entry is keyed on it. The gate
        # assembles it from a `banner` variable plus the literal
        # ": FAIL" suffix, so the variable's value is pinned here.
        self.assertIn(
            '"workflow PR-filter parity gate"',
            self.gate_text,
            "the gate no longer prints the banner the docs name: keep "
            "scripts/check_workflow_paths.py, docs/slo.md and the "
            "runbook's step 11 in sync in the same PR",
        )
        self.assertIn(
            'f"{banner}: FAIL"',
            self.gate_text,
            "the gate no longer prints the ': FAIL' banner suffix the "
            "docs name: keep the gate, the docs and this test in sync "
            "in the same PR",
        )

    def test_gate_mode_flag_still_exists(self):
        # The docs name the exact flag a maintainer runs locally to
        # reproduce the check outside CI.
        self.assertIn(
            f'"{GATE_MODE}"',
            self.gate_text,
            "the gate no longer takes the mode flag the docs name; keep "
            "the flag, the docs and this test in sync in the same PR",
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
            GATE_MODE,
        ):
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    self.slo_text,
                    f"docs/slo.md no longer mentions {needle!r}: its "
                    "PR-filter-parity bullet would misstate the "
                    "workflow-lint signal surface",
                )

    def test_runbook_triage_entry_names_the_gate(self):
        for needle in (GATE_BANNER, GATE_JOB_NAME, GATE_SCRIPT_PATH, GATE_MODE):
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    self.runbook_text,
                    f"the failure runbook no longer mentions {needle!r} "
                    "in its PR-filter-parity triage entry: a maintainer "
                    "triaging this failure would have to read the gate "
                    "script's source",
                )


if __name__ == "__main__":
    unittest.main()
