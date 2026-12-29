#!/usr/bin/env python3
r"""Drift tests pinning the ``ALERT_ISSUE_SUMMARY`` record's coverage
claim to the alert dispatch workflow's actual wiring state (issue
#1113, the console-marketplace #1428 class's tap instance).

``scripts/alert_issue_summary.sh`` emits the bounded
``ALERT_ISSUE_SUMMARY:`` record (status, job, action, watched_count)
so an alert-dispatch run - firing, failing or correctly-gated-out
(``skipped``, the newest 600 runs' unanimous state) - leaves a
grep-able outcome behind, and the ``action`` leg names what the filing
arm did (``comment``/``issue``, the file-alarm mode's write-ahead
words, re-published by the calling step) instead of dying in the step
log. The script's behavior is regression-tested in
``scripts/test_alert_issue_summary.sh``; the wiring act that makes the
record live is one ``run:`` step in
``.github/workflows/scheduled-workflow-failure-issue.yml``, which
needs a workflows-capable lane or a maintainer, so the script landed
script-first (the same two-half shape ``scan_summary.sh`` (#1049),
``canary-summary`` (#839/#971) and every member of the #1019 record
family took) and the docs describe it as pending.

This suite is the wiring-doc drift family's record half for that
script, the shape ``test_audit_summary_wiring_doc_drift.py``
established: both docs (``docs/slo.md`` and the split runbook, read as
one document) carry the not-yet wording while the workflow carries no
executed line invoking the script, and the wiring PR that lands the
step must drop both wordings in the same change. Detection keys on a
non-comment line of the workflow invoking ``alert_issue_summary.sh``
(the same comment-does-not-wire rule every sibling applies); a comment
mentioning the script does not wire it, and a future wiring shape that
spells the path differently still flips the state.

Both directions are pinned, the family's standard shape:

- while the workflow carries no executed line invoking
  ``alert_issue_summary.sh``, both docs must carry the not-yet wording
  anchored to this entry's own subject (the ``ALERT_ISSUE_SUMMARY:``
  record);
- once the step lands, the not-yet wording must be dropped from both
  docs in the same PR, so a landed record cannot stay described as
  absent.

The pending pins are anchored to the record's own subject on BOTH
sides of the flip (#892, the #884 class): both docs carry several
near-identical "not yet invoked/wired" clauses whose own steps stay
genuinely unwired, and an un-anchored wired-branch assertNotRegex
scans the whole document, so the day this entry flips a sibling
entry's correct pending clause fails the suite on a doc that is right.
Each pin pairs the clause with the ``ALERT_ISSUE_SUMMARY:`` record
this entry is about.

Stdlib ``unittest`` only (no third-party imports). The suite is
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob,
which ``validate-formulae.yml`` runs on its daily schedule too, so
doc-only PRs the dorny paths filter skips still execute it.
"""

import re
import unittest
from pathlib import Path

# The shared helpers of the wiring-state doc-drift family: the
# comment-does-not-wire invocation reader and the whitespace-flexible
# phrase pin.
from lib_wiring_doc_drift import invocation_lines, reflow_safe

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
SLO_DOC = slo_pages()

# The one workflow this record covers: the alert layer's dispatch
# workflow, whose runs file every workflow-failure tracker the records
# of the workflows it watches justify (issue #1113's subject).
WORKFLOW_FILES = ("scheduled-workflow-failure-issue.yml",)

# The wiring act: a non-comment line of the workflow invoking the
# script. The command must name the script (so a mention of some other
# summary script does not count) on an executed line.
_WIRING_ACT_RE = re.compile(r"alert_issue_summary\.sh")


def _workflow_text(name: str) -> str:
    return (WORKFLOWS_DIR / name).read_text(encoding="utf-8")


def _wired_workflows() -> list[str]:
    """The subset of the workflow set whose non-comment lines invoke
    ``alert_issue_summary.sh`` (the wiring act)."""
    return [
        name
        for name in WORKFLOW_FILES
        if invocation_lines(_workflow_text(name), _WIRING_ACT_RE)
    ]


# Both pending pins, anchored to the ALERT_ISSUE_SUMMARY record this
# entry is about on both sides of the flip (the #892 lesson). The
# backticks are part of the pinned phrase: the record's name is
# code-formatted in the doc, and a whitespace-flexible join cannot
# span a literal backtick, so the phrase carries them.
SLO_PENDING_RE = reflow_safe(
    "no `ALERT_ISSUE_SUMMARY:` record until the workflow half of "
    "#1113 lands"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "The alert dispatch workflow's own runs leave no structured "
    "record yet**"
)
RUNBOOK_GREP_RE = reflow_safe(
    "grep a dispatch run's log for `ALERT_ISSUE_SUMMARY:` and you "
    "find only the test suite"
)


class AlertIssueSummaryWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.wired_workflows = _wired_workflows()
        cls.wired = len(cls.wired_workflows) == len(WORKFLOW_FILES)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either the workflow invokes
        # alert_issue_summary.sh on an executed line, or it does not.
        # This assertion exists so a rename of the script (or of the
        # workflow file) trips here rather than silently flipping
        # every other case to the "wired" branch through a failed
        # read. A rename must update this file in the same PR.
        for name in WORKFLOW_FILES:
            self.assertTrue(
                (WORKFLOWS_DIR / name).is_file(),
                f"{name} no longer exists under .github/workflows/ - the "
                "wiring detector this suite branches on cannot anchor; "
                "update scripts/test_alert_issue_summary_wiring_doc_drift.py "
                "in the same PR",
            )
        self.assertTrue(
            (REPO_ROOT / "scripts" / "alert_issue_summary.sh").is_file(),
            "scripts/alert_issue_summary.sh no longer exists - the script "
            "this suite pins the docs to must exist; update "
            "scripts/test_alert_issue_summary_wiring_doc_drift.py in the "
            "same PR",
        )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the alert dispatch workflow invokes "
                "alert_issue_summary.sh but docs/slo.md still says no "
                "ALERT_ISSUE_SUMMARY: record exists until the workflow "
                "half lands; update the alert-dispatch-health bullet to "
                "the live-record wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's alert-dispatch-health entry does not state "
                "that no ALERT_ISSUE_SUMMARY: record exists until the "
                "workflow half lands, while the wiring is absent; the "
                "script's record contract is being documented as live "
                "coverage",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the alert dispatch workflow invokes "
                "alert_issue_summary.sh but the runbook still says the "
                "alert dispatch workflow's own runs leave no structured "
                "record yet; update the dispatch-record paragraph in the "
                "wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's dispatch-record paragraph does not "
                "state that the alert dispatch workflow's own runs leave "
                "no structured record yet, while the workflow invokes no "
                "alert_issue_summary.sh step; the paragraph is teaching a "
                "live record that does not exist",
            )

    def test_runbook_grep_diagnostic_matches_wiring_state(self):
        # The runbook paragraph's own diagnostic for the unwired state
        # ("grep a dispatch run's log for ALERT_ISSUE_SUMMARY: and you
        # find only the test suite") is a factual claim about the
        # repository. While the step is unwired it must hold; once the
        # step lands it is false as written and must be rewritten in
        # the same change (the guard shape
        # test_audit_summary_wiring_doc_drift.py holds for the
        # AUDIT_SUMMARY entry's diagnostic).
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_GREP_RE,
                "the alert dispatch workflow invokes "
                "alert_issue_summary.sh but the runbook still tells the "
                "reader a grep for ALERT_ISSUE_SUMMARY finds only the "
                "test suite; the diagnostic is false as written once the "
                "step lands",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_GREP_RE,
                "the runbook's dispatch-record paragraph no longer "
                "carries its grep-for-the-record diagnostic while the "
                "workflow invokes no alert_issue_summary.sh step; the "
                "paragraph's verification path for the unwired state "
                "was dropped",
            )

    def test_partial_wiring_keeps_pending_wording(self):
        # The family's standard partial case: a landing that wires the
        # step on some but not all of the workflow set must keep the
        # pending wording, because the coverage claim would be false
        # for the unwired workflow. With a one-member set this arm is
        # vacuous today (0 or 1 wired are the only states), and the
        # assertion reads as the both-directions guard it is the
        # moment a second workflow joins the set.
        if 0 < len(self.wired_workflows) < len(WORKFLOW_FILES):
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the alert-issue-summary wiring landed on only "
                f"{len(self.wired_workflows)} of {len(WORKFLOW_FILES)} "
                "workflows, so docs/slo.md's pending wording must stay "
                "until the last step lands",
            )


if __name__ == "__main__":
    unittest.main()
