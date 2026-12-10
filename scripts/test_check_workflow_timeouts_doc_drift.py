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

Run standalone (``python3 scripts/test_check_workflow_timeouts_doc_drift.py``)
or through discovery. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``),
extracted from this file - the family's first member - when the
action-pin and push-concurrency suites joined it; each suite file
carries only its gate's constants. This gate's triage entry (step 8)
teaches the remedy inside the banner paragraph itself, so the
factory's separate remedy check is off here.
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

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

if __name__ == "__main__":
    import unittest

    unittest.main()
