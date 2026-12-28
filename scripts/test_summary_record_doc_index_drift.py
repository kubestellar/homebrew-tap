#!/usr/bin/env python3
r"""Drift tests holding the doc index of two wired summary records to
the tree's actual wiring state (issue #1097, the record-without-docs
class the #1419/console-marketplace family established here).

``scripts/verify_pr_title.sh`` (the "Validate PR title" step of
``pr-verifier.yml``) emits ``VERIFY_PR_TITLE_SUMMARY`` and
``scripts/brew_audit_all.sh`` (the "brew audit --strict (all
formulae)" step of ``brew-ci.yml``) emits ``BREW_AUDIT_SUMMARY`` -
both live on every run of their workflows (since #735, 2026-10-13,
and #544, 2026-09-23, respectively; both landings were scripts-only,
each step already running its script), and both records shipped with
zero documentation surface: no ``docs/slo.md`` entry, no runbook row,
no ``CONTRIBUTING.md`` mention, while every sibling record in the
family carries at least an SLO entry held there by a doc-drift suite.
This suite is that index pin: the family's record half, keyed on the
wiring act every wiring-state sibling keys on.

Both records' wiring is already live, so unlike the pending-shaped
siblings (``test_scan_summary_wiring_doc_drift.py``,
``test_audit_summary_wiring_doc_drift.py``) this suite's wired branch
is the only branch today - but both directions are still pinned, the
family's standard shape, so the docs cannot rot in either direction:
while a record is wired, ``docs/slo.md`` must name it (and, for the
title record, ``CONTRIBUTING.md``'s local-gates section must name the
script and its record); if a record's wiring is ever removed (the
script deleted or its workflow no longer invoking it), the doc
sentences must flip in the same change, because a described record
that no longer emits is the same drift mirrored.

The wiring act is the family's: a non-comment line of the record's
workflow invoking its script. A comment mentioning the script does
not wire it, and a rename of either half trips the
existence-checking arm rather than silently flipping the state.

The doc pins are anchored to each record's own name on both sides of
the flip (#892, the #884 class): ``docs/slo.md`` carries several
near-identical "structured-summary record" clauses, and an unanchored
assertRegex scans the whole document, so a sibling entry's correct
wording must neither satisfy nor trip this pin. Each pin pairs the
clause with the record this entry is about.

Standard-library ``unittest`` only. Discovery is the family's
standard: ``scripts/unittest_summary.sh`` runs this file through its
``test_*.py`` glob from ``validate-formulae.yml``, whose daily
scheduled run exercises it even on doc-only PRs the dorny
paths filter skips.
"""

import re
import unittest
from pathlib import Path

from lib_slo_pages import slo_pages

from lib_wiring_doc_drift import invocation_lines, reflow_safe

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
SLO_DOC = slo_pages()
CONTRIBUTING = REPO_ROOT / "CONTRIBUTING.md"
SCRIPTS_DIR = REPO_ROOT / "scripts"

# The two records this suite indexes (issue #1097): the emitting
# script, the workflow that invokes it, and the doc surface each must
# be named on. The title record carries a second surface -
# CONTRIBUTING.md's local-gates section - because that section's
# stated purpose is to let a contributor reproduce each CI check
# before pushing, and the title gate is the one every PR runs first.
RECORDS = {
    "VERIFY_PR_TITLE_SUMMARY": {
        "script": "verify_pr_title.sh",
        "workflow": "pr-verifier.yml",
        "contributing": True,
    },
    "BREW_AUDIT_SUMMARY": {
        "script": "brew_audit_all.sh",
        "workflow": "brew-ci.yml",
        "contributing": False,
    },
}

# The doc clauses each wired record must carry. Anchored to the
# record's own name (the #892 lesson): a sibling record's
# structured-summary clause must not satisfy either pin. The phrases
# are whitespace-flexible joins, so a cosmetic re-wrap of the doc
# still matches while dropping or rewording the phrase trips the
# assertion. The backticks are part of each pinned phrase (the
# record's name is code-formatted in the doc, and a whitespace-flexible
# join cannot span a literal backtick).
SLO_CLAUSES = {
    "VERIFY_PR_TITLE_SUMMARY": reflow_safe(
        "emits a bounded `VERIFY_PR_TITLE_SUMMARY:` line"
    ),
    "BREW_AUDIT_SUMMARY": reflow_safe(
        "emits a bounded `BREW_AUDIT_SUMMARY:` line"
    ),
}

CONTRIBUTING_CLAUSES = {
    "VERIFY_PR_TITLE_SUMMARY": reflow_safe(
        "the same `VERIFY_PR_TITLE_SUMMARY:` record the \"Validate PR"
        " title\" step emits"
    ),
}


def _wired(record: dict) -> bool:
    """True when the record's script exists and its workflow invokes
    it on an executed ``run:`` line (the wiring act).

    Tighter than the family's non-comment filter
    (``lib_wiring_doc_drift.invocation_lines``): ``brew-ci.yml``'s
    ``on.push.paths`` and dorny filter lists legitimately name
    ``brew_audit_all.sh`` on non-comment YAML list entries without
    executing anything, so a bare name-mention detector would read
    the record as wired the day its ``run:`` invocation is dropped -
    exactly the flip this suite's unwired branch exists to catch. The
    sibling suites never faced this (their scripts appear only on
    ``run:`` lines); scoping to the ``run:`` invocation keeps the
    detector on the executed act itself. A ``uses:`` shape or a
    multi-line ``run: |`` block spelling the script on its own line
    still wires (the regex allows anything between ``run:`` and the
    name on the same line, and a shell continuation keeps the act on
    one line); a comment mentioning the script does not (the
    ``run:`` prefix itself sits on an executed line).
    """
    script = SCRIPTS_DIR / record["script"]
    if not script.is_file():
        return False
    workflow = WORKFLOWS_DIR / record["workflow"]
    if not workflow.is_file():
        return False
    act = re.compile(r"run:[^\n#]*" + re.escape(record["script"]))
    return bool(invocation_lines(workflow.read_text(encoding="utf-8"), act))


class SummaryRecordDocIndexDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.contributing_text = CONTRIBUTING.read_text(encoding="utf-8")

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector's anchors: both scripts, both workflows and both
        # doc files must exist, or this suite cannot decide the state.
        # A rename of any half must trip here (with this suite's name
        # in the message) rather than silently flipping every other
        # case to the "unwired" branch through a failed read.
        for name, record in RECORDS.items():
            for label, path in (
                ("script", SCRIPTS_DIR / record["script"]),
                ("workflow", WORKFLOWS_DIR / record["workflow"]),
            ):
                self.assertTrue(
                    path.is_file(),
                    f"the {label} this suite pins the {name} doc index to "
                    f"({path.relative_to(REPO_ROOT)}) no longer exists - "
                    "the wiring detector cannot anchor; update "
                    "scripts/test_summary_record_doc_index_drift.py "
                    "in the same PR",
                )
        # The SLO doc is the #1256 split directory read as one text
        # through SloPages; its anchor check is the view's own
        # is_file (every page exists), cited by the view's name
        # (slo.md) rather than a path-relative display.
        for label, path in (("doc", SLO_DOC), ("doc", CONTRIBUTING)):
            self.assertTrue(
                path.is_file(),
                f"{getattr(path, 'name', path)} no longer exists - the "
                "doc index this suite holds cannot anchor; update "
                "scripts/test_summary_record_doc_index_drift.py in the "
                "same PR",
            )

    def test_slo_names_every_wired_record(self):
        # The wired branch, per record: a record whose script runs from
        # its workflow on every run must be named in docs/slo.md, or a
        # triager grepping its line in a run log has no doc that says
        # what the legs mean (the #1097 finding's exact shape: both
        # records were live for months with zero doc surface).
        for name, record in RECORDS.items():
            if not _wired(record):
                continue
            self.assertRegex(
                self.slo_text,
                SLO_CLAUSES[name],
                f"{name} is wired ({record['script']} runs from "
                f"{record['workflow']}) but docs/slo.md carries no "
                "structured-summary entry naming the record - a live "
                "record with no doc index is the issue #1097 class; "
                "add the entry (the sibling records' bullet shape)",
            )

    def test_slo_drops_unwired_records(self):
        # The unwired branch, per record: a record whose wiring is gone
        # must not stay described as emitting on every run, or the doc
        # describes coverage that no longer exists (the mirrored half
        # of the same drift). A removed script or a dropped workflow
        # invocation flips this arm red until the doc sentence goes.
        for name, record in RECORDS.items():
            if _wired(record):
                continue
            self.assertNotRegex(
                self.slo_text,
                SLO_CLAUSES[name],
                f"{name} is not wired ({record['script']} is not invoked "
                f"by {record['workflow']} on an executed line) but "
                "docs/slo.md still describes the record as emitting - "
                "drop or reword the entry in the same change that "
                "removed the wiring",
            )

    def test_contributing_names_the_wired_title_record(self):
        # CONTRIBUTING.md's local-gates contract (its own stated
        # purpose: "Each command below reproduces one of those CI
        # checks locally, so a red check can be reproduced before
        # pushing"): the title gate's check is reproducible with the
        # same script the workflow runs, so while the record is wired
        # the section must name both the script and the record it
        # prints - the #1097 finding's CONTRIBUTING half.
        name = "VERIFY_PR_TITLE_SUMMARY"
        record = RECORDS[name]
        if not _wired(record):
            self.skipTest(f"{name} is not wired; the CONTRIBUTING pin applies only while it is")
        self.assertRegex(
            self.contributing_text,
            CONTRIBUTING_CLAUSES[name],
            "CONTRIBUTING.md's local-gates section does not name the "
            f"{name} record or the script that prints it, while "
            "pr-verifier.yml runs that script on every PR - a "
            "contributor cannot reproduce the first check their PR "
            "runs (the issue #1097 CONTRIBUTING half)",
        )

    def test_contributing_command_form_present(self):
        # The local-gates reproduction command itself: the section
        # teaches `PR_TITLE='<title>' scripts/verify_pr_title.sh`, the
        # fixed command form the workflow's env binding matches (the
        # step passes PR_TITLE the same way). Pinned separately from
        # the record-name clause so a reworded sentence cannot drop
        # the one-line reproduction a contributor copies.
        name = "VERIFY_PR_TITLE_SUMMARY"
        record = RECORDS[name]
        if not _wired(record):
            self.skipTest(f"{name} is not wired; the CONTRIBUTING pin applies only while it is")
        self.assertIn(
            "PR_TITLE='fix: correct typo' scripts/verify_pr_title.sh",
            self.contributing_text,
            "CONTRIBUTING.md's local-gates bash block must carry the "
            "fixed command form for the title check "
            "(PR_TITLE='<title>' scripts/verify_pr_title.sh), the "
            "same invocation shape pr-verifier.yml's step uses",
        )


if __name__ == "__main__":
    unittest.main()
