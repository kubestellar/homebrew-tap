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

import unittest
from pathlib import Path

from lib_gate_doc_drift import make_gate_doc_drift_tests
from lib_runbook_pages import signatures_table_body_span

REPO_ROOT = Path(__file__).resolve().parent.parent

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
# The Known Recurring Failure Signatures table row (the responder's
# first lookup per Immediate Triage step 2) for the twin-landing count
# race, which reddened ``main`` twice (2026-12-13 and 2026-12-31).
# The row is the gate-family pin the file-size ratchet's seed race
# established (``test_check_file_size_ratchet_doc_drift.py``'s
# SIGNATURE_ROW_* constants): the run ids and trackers make the
# instances verifiable from the table a responder is sent to first.
SIGNATURE_ROW_RUNS = (
    "49065275590",
    "52901357695",
    "52901357660",
)
SIGNATURE_ROW_TRACKERS = (
    "issues/995",
    "issues/1285",
    "issues/1286",
)

_RUNBOOK_INDEX = (
    REPO_ROOT
    / "runbooks"
    / "scheduled-workflow-failure"
    / "README.md"
)


class CheckContributingCountDriftSignatureRowTests(unittest.TestCase):
    """Pin the signatures-table row for the twin-landing count race.

    The factory above pins the SLO bullet and the triage step; this
    class pins the table row Immediate Triage step 2 sends a responder
    to first. Without it, a rewrite that drops or orphans the row
    leaves both factory tests green while the responder's first lookup
    silently loses the class (the omission the row's absence on
    2026-12-31 demonstrated: the race fired twice with no row to look
    up, and both responses re-derived it from scratch).
    """

    def test_signatures_table_records_both_instances(self):
        readme_text = _RUNBOOK_INDEX.read_text(encoding="utf-8")
        for needle in SIGNATURE_ROW_RUNS + SIGNATURE_ROW_TRACKERS:
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    readme_text,
                    f"the Known Recurring Failure Signatures table no "
                    f"longer cites {needle!r} for the twin-landing "
                    "count race; without the run ids and the trackers "
                    "the instances are unverifiable from the table a "
                    "responder is sent to first",
                )

    def test_signatures_table_row_joins_the_table_body(self):
        # The row must sit inside the contiguous ``|``-prefixed body
        # that starts at the header row: GFM terminates a table body
        # at the first blank line, so a row separated from the body
        # renders as a raw paragraph (the #1236/#1282 shape the
        # list-runs row landing shipped). The span walk is the shared
        # helper in ``lib_runbook_pages`` (its third user).
        lines = _RUNBOOK_INDEX.read_text(encoding="utf-8").splitlines()
        span = signatures_table_body_span(lines)
        self.assertIsNotNone(
            span,
            "the Known Recurring Failure Signatures table's header "
            "row is gone from the index page; a renamed or reformat "
            "of the table must update this suite in the same change",
        )
        row_index = next(
            (
                i
                for i, line in enumerate(lines)
                if "contributing-count-drift:" in line
                and line.startswith("|")
            ),
            None,
        )
        self.assertIsNotNone(
            row_index,
            "the Known Recurring Failure Signatures table carries no "
            "row for the contributing-count-drift banner; the "
            "twin-landing race reddened main twice (2026-12-13 and "
            "2026-12-31) and Immediate Triage step 2 sends a "
            "responder to this table first",
        )
        self.assertTrue(
            span[0] < row_index <= span[1],
            "the count-drift table row is separated from the Known "
            "Recurring Failure Signatures table body by a blank line, "
            "so it renders as a raw paragraph instead of a table row "
            "(join the row to the table body, or the header must move "
            "with it)",
        )

    def test_span_walk_reports_a_missing_header_as_none(self):
        # The helper's absent-header contract (its ``None`` arm): a
        # renamed or reformatted table must return ``None`` so both
        # callers fail their ``assertIsNotNone`` with the rename
        # instruction, never silently pass on a table they cannot
        # find. The real-tree tests above only ever pass the index
        # page, whose header exists, so this synthetic case is the
        # arm's only coverage (the 100% coverage gate the unit-test
        # job enforces caught its absence).
        self.assertIsNone(
            signatures_table_body_span(
                ["# Not the signatures table", "", "| some | row |"]
            ),
            "a page with no signatures-table header must read as "
            "None, not as a span over unrelated table rows",
        )
        # And the contiguous-body walk stops at the first blank line:
        # a row after the gap is outside the span (the #1236/#1282
        # orphaned-row shape).
        span = signatures_table_body_span(
            [
                "| Signature | Root cause | Expected outcome |",
                "| --- | --- | --- |",
                "| kept | row | here |",
                "",
                "| orphaned | row | outside |",
            ]
        )
        self.assertEqual(
            span,
            (0, 2),
            "the span must end at the blank line that terminates the "
            "table body, never include a row after the gap",
        )


CheckContributingCountDriftDocDriftTests.__module__ = __name__

if __name__ == "__main__":
    import unittest

    unittest.main()
