#!/usr/bin/env python3
r"""Shared step-slicing helper for ``alert-canary.yml`` step-wiring suites.

Two suites pin individual steps of ``alert-canary.yml`` to facts about
their landed shapes (``scripts/test_alert_canary_patrol_step_wiring.py``
for the patrol-liveness step, #837's workflow half, and
``scripts/test_alert_canary_summary_weekly_step_wiring.py`` for the
summary step's token binding and the weekly-stale step's export
ordering, #982/#983), and both need the same thing first: the text of
ONE step, from its ``- name:`` line to the next step or job key at the
same or lower indentation. Extracted originally here (the ``lib_wiring_doc_drift``
/ ``lib_gate_doc_drift`` convention) because the two suites' inline
copies were byte-identical for 11 lines, which the jscpd ratchet
(baseline 0) rejects on merge; the slicer itself now lives in
``lib_filing_step.py`` (issue #1092's filing-step suites needed the
same cut generic over the workflow, and a second byte-identical copy
would have tripped the same ratchet), with this module re-exporting
it so its importers are unchanged.

Membership in the 100% coverage ratchet (``.coveragerc``) follows the
discovery-imported duty source ``lib_wiring_doc_drift`` established:
this module is imported only by discovered test suites, so the
workflow-named membership source cannot see it.
"""

from pathlib import Path

# The generic step slicer (issue #1092's slices B and C, the same
# extraction this module was) now owns the one-step body cut; this
# module keeps its public name and delegates, so the eight suites
# that import ``step_body`` from here need no change.
from lib_filing_step import step_body  # noqa: F401  (re-export)

REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"


def read_alert_canary() -> str:
    """Read ``alert-canary.yml`` once for every suite that pins it."""
    return ALERT_CANARY.read_text(encoding="utf-8")
