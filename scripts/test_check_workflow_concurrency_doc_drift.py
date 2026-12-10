#!/usr/bin/env python3
"""Drift tests for the push-concurrency-gate entries in ``docs/slo.md`` and
``runbooks/scheduled-workflow-failure.md``.

The workflow push-concurrency gate
(``scripts/check_workflow_concurrency.py``, script half landed in #870,
wired into the ``workflow-paths`` job of ``actionlint.yml`` in 366ac8d5)
is described by the two operations documents:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   the job that runs it, its test module, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 10 names the same banner and the check/job that prints it, so a
   maintainer triaging the failure knows what to do without reading
   the gate script's source.

The gate landed without the runbook half (its wiring predates the full
gate-family convention; the timeout gate's #812 pattern and the parity
gate's #883 landing both carry the triage step and a drift suite, and
the concurrency gate's did not), so a red ``path filters cover invoked
files`` check caused by this gate reached a maintainer with no runbook
entry to read while its slo.md bullet was held to nothing. These tests
exist so the docs and the files they describe cannot drift apart
silently: the gate can be re-homed to another job or renamed, and the
wiring step is a single ``run:`` line in ``actionlint.yml`` whose
removal would leave both documents misstating CI behaviour. If any
pinned fact changes, the docs and these tests must change together in
the same PR.

Standard-library ``unittest`` only; run standalone
(``python3 scripts/test_check_workflow_concurrency_doc_drift.py``) or
through discovery, which ``.github/workflows/validate-formulae.yml``
runs daily. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``), the
same one the timeout and action-pin siblings use; this file carries
only this gate's constants. The remedy needles pin the runbook's step
10 teaching: a push-triggered workflow needs a top-level
``cancel-in-progress: true`` group, and a ``pull_request``-only
workflow is out of the gate's scope, so a maintainer does not add a
group there to quiet the gate.
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

CheckWorkflowConcurrencyDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckWorkflowConcurrency",
    gate_script_path="scripts/check_workflow_concurrency.py",
    gate_test_path="scripts/test_check_workflow_concurrency.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="workflow push-concurrency gate: FAIL",
    banner_needles=("workflow push-concurrency gate: FAIL",),
    remedy_needles=("cancel-in-progress: true", "pull_request"),
)
CheckWorkflowConcurrencyDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
