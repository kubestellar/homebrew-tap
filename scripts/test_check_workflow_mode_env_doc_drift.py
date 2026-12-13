#!/usr/bin/env python3
"""Drift tests for the mode-env-gate entries in ``docs/slo.md`` and
``runbooks/scheduled-workflow-failure.md``.

The workflow mode-env gate
(``scripts/check_workflow_mode_env.py``, script half landed in #991
for the #989 class, wired into the ``workflow-paths`` job of
``actionlint.yml`` in #1008) is described by the two operations
documents:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   its test module, the job that runs it, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 13 names the same banner and the check/job that prints it, so
   a maintainer triaging the failure knows what to do without reading
   the gate script's source.

Both gates that joined the ``workflow-paths`` family on 2026-12-13
(the count-drift gate, wired by #997, and this one, wired by #1008)
landed their workflow step without the family's three surfaces: no
slo.md bullet, no runbook triage step, no drift suite - the exact
omission class #935 filed for the push-concurrency gate and PR #936
closed by adding the missing cells. This suite (and its count-drift
sibling) closes the same gap for this gate's generation. If any
pinned fact changes, the docs and these tests must change together in
the same PR.

Standard-library ``unittest`` only; run standalone
(``python3 scripts/test_check_workflow_mode_env_doc_drift.py``) or
through discovery, which ``.github/workflows/validate-formulae.yml``
runs daily. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``), the
same one the timeout, action-pin and push-concurrency siblings use;
this file carries only this gate's constants. The remedy needles pin
the runbook's step 13 teaching that the fix binds the missing var in
the step's env block (never a ``require`` deletion to quiet the gate)
and that runner-default vars never report.
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

CheckWorkflowModeEnvDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckWorkflowModeEnv",
    gate_script_path="scripts/check_workflow_mode_env.py",
    gate_test_path="scripts/test_check_workflow_mode_env.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="workflow mode-env gate: FAIL",
    banner_needles=("workflow mode-env gate: FAIL",),
    remedy_needles=(
        "`env:` block",
        "RUNNER_DEFAULT_ENV",
    ),
)
CheckWorkflowModeEnvDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
