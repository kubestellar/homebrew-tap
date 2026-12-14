#!/usr/bin/env python3
"""Drift tests for the download-digest-gate entries in ``docs/slo.md``
and ``runbooks/scheduled-workflow-failure.md``.

The workflow download-digest gate
(``scripts/check_workflow_download_digests.py``, landed with #1009's
option-A ruling: a run-time release-asset or installer fetch executed
without same-step digest verification, the class #527 filed and #528
half-fixed) runs in the ``workflow-paths`` job of ``actionlint.yml``
as a sibling of the path-filter, job-timeout, push-concurrency,
action-pin and mode-env gates, and the two operations documents
describe that wiring:

1. ``docs/slo.md`` has a "Workflow-lint health" bullet naming the gate,
   the job that runs it, its test module, and the banner it prints on
   failure.
2. ``runbooks/scheduled-workflow-failure.md``'s "Immediate Triage"
   step 14 names the same banner and the check/job that prints it, so
   a maintainer triaging the failure knows what to do without reading
   the gate script's source.

These tests close the doc-drift hole the sibling gates' suites close
for theirs (the shared factory ``lib_gate_doc_drift.py``); if any
pinned fact changes, the docs and these tests must change together in
the same PR.
"""

from lib_gate_doc_drift import make_gate_doc_drift_tests

CheckWorkflowDownloadDigestsDocDriftTests = make_gate_doc_drift_tests(
    gate_label="CheckWorkflowDownloadDigests",
    gate_script_path="scripts/check_workflow_download_digests.py",
    gate_test_path="scripts/test_check_workflow_download_digests.py",
    gate_job_name="path filters cover invoked files",
    gate_banner="workflow download-digest gate: FAIL",
    banner_needles=('"workflow download-digest gate"', '{_GATE_NAME}: FAIL'),
    remedy_needles=("same step", "checksums file"),
)
CheckWorkflowDownloadDigestsDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
