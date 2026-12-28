#!/usr/bin/env python3
r"""Drift tests pinning the ``SCAN_SUMMARY`` record's coverage claim to
the three SLI workflows' actual wiring state (folded finding, dedupe
checklist issue 1049).

``scripts/scan_summary.sh`` emits the bounded ``SCAN_SUMMARY:`` record
(status, job, language_count) so a green CodeQL / Scorecard / Stale
run leaves a grep-able outcome behind, and - the sharpest half - a
failed stale sweep (whose reusable ``actions/stale`` step is
``continue-on-error: true``) stops concluding green-with-no-artifact:
the record's ``status`` leg is that failure's only grep-able
observable. The script's behavior is regression-tested in
``scripts/test_scan_summary.sh``; the wiring act that makes the record
live is one ``run:`` step per workflow under ``.github/workflows/``
(``codeql.yml``, ``scorecard.yml``, ``stale.yml``), which needs a
workflows-capable lane or a maintainer, so the script landed
script-first (the same two-half shape the audit summary (#957),
canary summary (#971) and weekly-liveness (#977) entries took) and the
docs describe it as pending.

This suite is the wiring-doc drift family's record half for that
script. It is the family's first three-workflow member: the older
siblings' detectors read one workflow file each (the canary, the
patrol, actionlint.yml), while this record's wiring act is one step in
each of three separate workflow files, so the state is wired only when
all three invoke the script and pending while any one does not - a
partial landing (two of three steps) must keep the docs' pending
wording, because the SLI row's claim ("every run leaves a record")
would be false for the third workflow. Detection keys on a non-comment
line of the workflow invoking ``scan_summary.sh`` (the same
comment-does-not-wire rule every sibling applies); a comment
mentioning the script does not wire it, and a future wiring shape that
spells the path differently still flips the state.

Both directions are pinned, the family's standard shape:

- while any of the three workflows lacks an executed line invoking
  ``scan_summary.sh``, ``docs/slo.md``'s three SLI rows must carry the
  not-yet wording anchored to this entry's own subject (the
  ``SCAN_SUMMARY:`` record);
- once the last step lands, the not-yet wording must be dropped in the
  same PR, so a landed record cannot stay described as absent.

The pending pins are anchored to the record's own subject on BOTH
sides of the flip (#892, the #884 class): ``docs/slo.md`` carries
several near-identical "not yet invoked/wired" clauses whose own steps
stay genuinely unwired, and an un-anchored wired-branch assertNotRegex
scans the whole document, so the day this entry flips a sibling
entry's correct pending clause fails the suite on a doc that is right.
Each pin pairs the clause with the ``SCAN_SUMMARY:`` record this entry
is about.

Discovery is the family's standard: stdlib ``unittest`` only, run by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml`` (daily scheduled runs included, so doc-only
PRs the dorny paths filter skips still execute it).
"""

import re
import unittest
from pathlib import Path

from lib_slo_pages import slo_pages

from lib_wiring_doc_drift import invocation_lines, reflow_safe

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
SLO_DOC = slo_pages()

# The three workflows the folded finding names and any wiring must
# cover completely: the SLI rows point at codeql.yml and scorecard.yml
# (Weekly security-scan health) and stale.yml (Stale-triage health).
# A partial wiring keeps the docs' pending wording.
WORKFLOW_FILES = ("codeql.yml", "scorecard.yml", "stale.yml")

# The wiring act: a non-comment line of a workflow invoking the
# script. The command must name the script (so a mention of some other
# summary script does not count) on an executed line.
_WIRING_ACT_RE = re.compile(r"scan_summary\.sh")


def _workflow_text(name: str) -> str:
    return (WORKFLOWS_DIR / name).read_text(encoding="utf-8")


def _wired_workflows() -> list[str]:
    """The subset of the three workflows whose non-comment lines invoke
    ``scan_summary.sh`` (the wiring act)."""
    return [
        name
        for name in WORKFLOW_FILES
        if invocation_lines(_workflow_text(name), _WIRING_ACT_RE)
    ]


# The pending pin, anchored to the SCAN_SUMMARY record this entry is
# about on both sides of the flip (the #892 lesson). The SLO doc's
# three SLI rows carry this sentence in their Source cell while the
# steps are unwired. The backticks are part of the pinned phrase: the
# record's name is code-formatted in the doc, and a whitespace-flexible
# join cannot span a literal backtick, so the phrase carries them.
SLO_PENDING_RE = reflow_safe(
    "no `SCAN_SUMMARY:` record until the workflow half of the folded "
    "finding lands"
)


class ScanSummaryWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.wired_workflows = _wired_workflows()
        cls.wired = len(cls.wired_workflows) == len(WORKFLOW_FILES)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either every one of the three workflows
        # invokes scan_summary.sh on an executed line, or at least one
        # does not. This assertion exists so a rename of the script (or
        # of any of the three workflow files) trips here rather than
        # silently flipping every other case to the "wired" branch
        # through a failed read. A rename must update this file in the
        # same PR.
        for name in WORKFLOW_FILES:
            self.assertTrue(
                (WORKFLOWS_DIR / name).is_file(),
                f"{name} no longer exists under .github/workflows/ - the "
                "wiring detector this suite branches on cannot anchor; "
                "update scripts/test_scan_summary_wiring_doc_drift.py "
                "in the same PR",
            )
        self.assertIn(
            "scripts/scan_summary.sh",
            str(REPO_ROOT / "scripts" / "scan_summary.sh"),
            "the script this suite pins the docs to must exist",
        )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "all three SLI workflows invoke scan_summary.sh but "
                "docs/slo.md still says no SCAN_SUMMARY: record exists "
                "until the workflow half lands; update the three SLI "
                "rows to the live-record wording in the wiring PR",
            )
        else:
            missing = [
                name for name in WORKFLOW_FILES if name not in self.wired_workflows
            ]
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's scan-summary entry does not state that no "
                "SCAN_SUMMARY: record exists until the workflow half "
                "lands, while the wiring is incomplete (missing: "
                f"{', '.join(missing)}); the script's record contract "
                "is being documented as live coverage",
            )

    def test_partial_wiring_keeps_pending_wording(self):
        # The three-workflow member's own case: a landing of one or two
        # of the three steps must keep the pending wording, because the
        # SLI claim ("every run leaves a record") is false for the
        # unwired workflow. This is the assert the wired/not-wired
        # branch above cannot express on its own.
        if 0 < len(self.wired_workflows) < len(WORKFLOW_FILES):
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the scan-summary wiring landed on only "
                f"{len(self.wired_workflows)} of {len(WORKFLOW_FILES)} "
                "workflows, so docs/slo.md's pending wording must stay "
                "until the last step lands",
            )


if __name__ == "__main__":
    unittest.main()
