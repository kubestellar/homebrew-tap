#!/usr/bin/env python3
r"""Shared step-slicing helper for the alarm-filing step-wiring suites.

Two suites pin the merged ``file-alarm`` filing steps issue
[#1092](https://github.com/kubestellar/homebrew-tap/issues/1092)
landed (``scripts/test_patrol_filing_step_wiring.py`` for
``startup-failure-patrol.yml``'s burst arm, slice B, and
``scripts/test_alert_workflow_filing_step_wiring.py`` for
``scheduled-workflow-failure-issue.yml``'s filing arm, slice C), and
both need the same thing first: the text of ONE step, from its
``- name:`` line to the next step or job key at the same or lower
indentation. Extracted here (the ``lib_alert_canary_step`` /
``lib_wiring_doc_drift`` convention) because the two suites' inline
copies were byte-identical for 12 lines, which the jscpd ratchet
(baseline 0) rejects on merge.

Membership in the 100% coverage ratchet (``.coveragerc``) follows the
discovery-imported duty source ``lib_alert_canary_step`` established:
this module is imported only by discovered test suites, so the
workflow-named membership source cannot see it.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# The indentation grammar of a GitHub Actions job: a step's own keys
# (``name:``/``env:``/``run:``) sit at 6 spaces, the next step's
# ``- name:`` bullet at 6 spaces, and a job-level key (``timeout-minutes``,
# the next job's name) at 4. The first of either that follows a step's
# start ends that step's body.
_STEP_END_RE = re.compile(r"\n(      - name: |    [a-zA-Z])")


def step_body(workflow_text: str, step_name: str) -> str:
    """Return one step's own lines, from its ``- name:`` to the next
    ``- name:``/job key at the same or lower indentation (or EOF).

    ``step_name`` is the ``- name:`` line's literal text (``"- name:
    File or comment on the burst-tracking issue"``). An absent step
    yields ``""`` so a suite's existence assertion (not this helper)
    reports the gap with its own rename guidance.
    """
    start = workflow_text.find(step_name)
    if start == -1:
        return ""
    tail = workflow_text[start:]
    end = _STEP_END_RE.search(tail[1:])
    if end:
        return tail[: end.start() + 1]
    return tail
