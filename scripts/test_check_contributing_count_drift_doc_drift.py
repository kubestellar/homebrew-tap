#!/usr/bin/env python3
"""Drift tests for the count-drift-gate entries in ``docs/slo.md`` and
``runbooks/scheduled-workflow-failure.md``.

The contributing count-drift gate
(``scripts/check_contributing_count_drift.py``, script half landed in
#970 for the #969 class, wired into the ``workflow-paths`` job of
``actionlint.yml` in #997) is described by the two operations
documents:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   its test module, the job that runs it, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 12 names the same banner and the check/job that prints it, so
   a maintainer triaging the failure knows what to do without reading
   the gate script's source.

Both gates that joined the ``workflow-paths`` family on 2026-12-13
(this one, wired by #997, and the mode-env gate, wired by #1008)
landed their workflow step without the family's three surfaces: no
slo.md bullet, no runbook triage step, no drift suite - the exact
omission class #935 filed for the push-concurrency gate and PR #936
closed by adding the missing cells. This suite (and its mode-env
sibling) closes the same gap for this gate's generation. If any
pinned fact changes, the docs and these tests must change together in
the same PR.

Standard-library ``unittest`` only; run standalone
(``python3 scripts/test_check_contributing_count_drift_doc_drift.py``)
or through discovery, which ``.github/workflows/validate-formulae.yml``
runs daily. The suite body is built by the shared factory
``scripts/lib_gate_doc_drift.py`` (``make_gate_doc_drift_tests``), the
same one the timeout, action-pin and push-concurrency siblings use;
this file carries only this gate's constants. Two of them are this
gate's own shape: it prints its banner as a ``contributing-count-drift:``
prefix followed by different text on the OK and FAIL paths (unlike the
sibling gates' single ``: FAIL`` literal), so the docs and the banner
pin use the stable prefix, and the remedy needles pin the runbook's
step 12 teaching that the suite's number is the fact to write into
CONTRIBUTING.md's local-gates comment (never a gate edit to make a
count pass).
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

CheckContributingCountDriftDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckContributingCountDrift",
    gate_script_path="scripts/check_contributing_count_drift.py",
    gate_test_path="scripts/test_check_contributing_count_drift.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="contributing-count-drift:",
    banner_needles=(
        '"contributing-count-drift: CONTRIBUTING.md\'s suite counts "',
    ),
    remedy_needles=(
        "local-gates comment",
        "count pass",
    ),
)
CheckContributingCountDriftDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
