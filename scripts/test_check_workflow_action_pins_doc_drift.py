#!/usr/bin/env python3
"""Drift tests for the action-pin-gate entries in ``docs/slo.md`` and
``runbooks/scheduled-workflow-failure.md``.

The workflow action-pin gate
(``scripts/check_workflow_action_pins.py``, landed for the #842 class
where one hex digit of an ``actions/checkout`` pin made the patrol
itself fail ``startup_failure``) runs in the ``workflow-paths`` job of
``actionlint.yml`` as a sibling of the path-filter, job-timeout,
push-concurrency and PR-filter-parity gates, and the two operations
documents describe that wiring:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   the job that runs it, its test module, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 9 names the same banner and the check/job that prints it, so a
   maintainer triaging the failure knows what to do without reading
   the gate script's source.

The runbook half landed with the gate, but no drift suite holds either
document to the wiring: the gate can be re-homed to another job or
renamed, and the wiring step is a single ``run:`` line in
``actionlint.yml`` whose removal would leave both documents misstating
CI behaviour with no failing test - the exact silence
``scripts/test_check_workflow_timeouts_doc_drift.py`` breaks for the
job-timeout sibling. These tests close that hole for this gate. If any
pinned fact changes, the docs and these tests must change together in
the same PR.

Standard-library ``unittest`` only; run standalone
(``python3 scripts/test_check_workflow_action_pins_doc_drift.py``) or
through discovery, which ``.github/workflows/validate-formulae.yml``
runs daily. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``), the
same one the timeout and push-concurrency siblings use; this file
carries only this gate's constants. Two of them are this gate's own
shape: it assembles its banner from the ``_GATE_NAME`` constant plus a
``": FAIL"`` literal rather than printing one string constant (its
timeout sibling prints the whole banner literally), so the banner pin
checks both halves; and its remedy needles pin the runbook's step 9
teaching that every occurrence is re-pinned to the same SHA with the
version comment kept in sync.
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

CheckWorkflowActionPinsDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckWorkflowActionPins",
    gate_script_path="scripts/check_workflow_action_pins.py",
    gate_test_path="scripts/test_check_workflow_action_pins.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="workflow action-pin gate: FAIL",
    banner_needles=('"workflow action-pin gate"', "{_GATE_NAME}: FAIL"),
    remedy_needles=("same SHA",),
)
CheckWorkflowActionPinsDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
