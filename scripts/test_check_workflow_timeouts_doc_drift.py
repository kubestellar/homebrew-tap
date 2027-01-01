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

The factory's needles are wording-level (banner, job name, script
path); they cannot see the two example budgets step 8 teaches beside
them (``brew-ci.yml``'s matrix job and ``validate-formulae.yml``'s
main job), and those numbers drift on their own: 2a60f87 raised the
validate-formulae cap 10 -> 20 without touching the runbook, and the
suite stayed green. ``TimeoutBudgetDocDriftTests`` below closes that
gap by deriving each named workflow's real ``timeout-minutes`` values
from the tree and pinning the sentence's numbers to them in both
directions: a budget change without a runbook edit fails, and a
runbook edit that misstates a budget fails too.

Run standalone (``python3 scripts/test_check_workflow_timeouts_doc_drift.py``)
or through discovery. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``),
extracted from this file - the family's first member - when the
action-pin and push-concurrency suites joined it; each suite file
carries only its gate's constants. This gate's triage entry (step 8)
teaches the remedy inside the banner paragraph itself, so the
factory's separate remedy check is off here.
"""

from __future__ import annotations

import re
import unittest

from lib_gate_doc_drift import make_gate_doc_drift_tests, REPO_ROOT, RUNBOOK

CheckWorkflowTimeoutsDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckWorkflowTimeouts",
    gate_script_path="scripts/check_workflow_timeouts.py",
    gate_test_path="scripts/test_check_workflow_timeouts.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="workflow job-timeout gate: FAIL",
    banner_needles=("workflow job-timeout gate: FAIL",),
    run_remedy_check=False,
)
CheckWorkflowTimeoutsDocDriftTests.__module__ = __name__

# The two longer-budget examples step 8 names, as (workflow file, job
# key, sentence fragment). The short-job budget (5) is pinned by the
# tree-derived parity check below, not listed here, because step 8
# names four workflows for it in prose.
BUDGET_EXAMPLES: tuple[tuple[str, str, str], ...] = (
    ("brew-ci.yml", "brew-audit-and-install", "matrix job uses 30"),
    ("validate-formulae.yml", "validate-formulae", "main job 20"),
)

# The four short jobs step 8 names as the `5` budget examples.
SHORT_JOB_WORKFLOWS: tuple[str, ...] = (
    "actionlint.yml",
    "alert-canary.yml",
    "pr-verifier.yml",
    "scheduled-workflow-failure-issue.yml",
)

TIMEOUT_VALUE_RE = re.compile(r"^    timeout-minutes:\s*(\d+)\s*$")


def _job_timeouts(workflow_file: str) -> dict[str, int]:
    """Map each normal job in a workflow to its ``timeout-minutes`` value.

    A job-property-indented ``timeout-minutes: N`` line belongs to the
    most recent two-space job key above it, so one line walk attributes
    every value to its owning job - the same conservative, four-space
    property indent the gate's own parser reads.
    """
    text = (REPO_ROOT / ".github" / "workflows" / workflow_file).read_text(
        encoding="utf-8"
    )
    budgets: dict[str, int] = {}
    current: str | None = None
    job_key_re = re.compile(r"^  ([A-Za-z_][\w-]*):")
    for line in text.splitlines():
        job_match = job_key_re.match(line)
        if job_match:
            current = job_match.group(1)
            continue
        value_match = TIMEOUT_VALUE_RE.match(line)
        if value_match and current is not None:
            budgets[current] = int(value_match.group(1))
    return budgets


class TimeoutBudgetDocDriftTests(unittest.TestCase):
    """Pin step 8's example budgets to the workflow tree, both directions."""

    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")

    def test_named_longer_budget_examples_match_the_tree(self):
        for workflow_file, job_key, fragment in BUDGET_EXAMPLES:
            with self.subTest(workflow=workflow_file, job=job_key):
                budgets = _job_timeouts(workflow_file)
                self.assertIn(
                    job_key,
                    budgets,
                    f".github/workflows/{workflow_file} has no normal job "
                    f"'{job_key}': step 8's budget example names a job the "
                    "tree no longer carries; update the runbook sentence and "
                    "BUDGET_EXAMPLES together",
                )
                self.assertIn(
                    fragment,
                    self.runbook_text,
                    f"the runbook's step 8 no longer carries the budget "
                    f"example '{fragment}': a maintainer triaging the "
                    "job-timeout banner would lose the budget guidance",
                )
                self.assertIn(
                    str(budgets[job_key]),
                    fragment,
                    f"step 8's budget example '{fragment}' disagrees with "
                    f".github/workflows/{workflow_file}'s job '{job_key}' "
                    f"(tree says {budgets[job_key]}): update the runbook "
                    "sentence and this example together in the same PR",
                )

    def test_short_job_examples_still_use_the_five_minute_budget(self):
        for workflow_file in SHORT_JOB_WORKFLOWS:
            with self.subTest(workflow=workflow_file):
                budgets = _job_timeouts(workflow_file)
                self.assertTrue(
                    budgets,
                    f".github/workflows/{workflow_file} has no normal job "
                    "with a timeout-minutes: step 8 names it as a `5`-minute "
                    "example; update the runbook sentence and "
                    "SHORT_JOB_WORKFLOWS together",
                )
                for job_key, budget in budgets.items():
                    self.assertEqual(
                        budget,
                        5,
                        f".github/workflows/{workflow_file}'s job "
                        f"'{job_key}' now budgets {budget} minutes, not the "
                        "`5` step 8 teaches for it: update the runbook "
                        "sentence and SHORT_JOB_WORKFLOWS together",
                    )

    def test_runbook_sentence_names_the_five_minute_budget(self):
        self.assertIn(
            "`5` matches every other short",
            self.runbook_text,
            "the runbook's step 8 no longer teaches the short-job budget "
            "`5`: a maintainer triaging the job-timeout banner would have "
            "to read each workflow to learn it",
        )


if __name__ == "__main__":
    unittest.main()
