#!/usr/bin/env python3
r"""Drift tests pinning the ``AUDIT_SUMMARY`` record's coverage claim to
``startup-failure-patrol.yml``'s actual wiring state (issue #957).

``scripts/check_burst_tracker_closes.py --summary`` emits the bounded
``AUDIT_SUMMARY:`` record (status, tracker_count, close_count,
violation_count) so a green patrol close-audit step leaves a grep-able
outcome behind and a dead query cannot read as a clean audit. The flag's
behavior is regression-tested in ``scripts/test_check_burst_tracker_closes.py``
(``AuditSummaryRecordTests``); the wiring act that makes the record live is
one word of argv in ``startup-failure-patrol.yml``'s "Audit closed burst
trackers" step, which lives under ``.github/workflows/`` and needs a
workflows-capable lane or a maintainer, so the flag landed script-first
(the same two-half shape the patrol-liveness (#837/#872), weekly-liveness
(#877) and canary-summary (#865) entries took) and the docs describe it
as pending.

This suite is the wiring-doc drift family's record half for that flag.
It is the family's fifth member, with a wiring act the four older
siblings' mode-invocation and watch-list readers do not cover: the
script already runs from the workflow (the step's argv names it), so
detection keys on the **flag**, not on a mode name or a list entry -
a non-comment line of the workflow invoking the audit script with
``--summary`` in the same command. A comment mentioning the flag does
not wire it (the same comment-does-not-wire rule every sibling
applies), and a future wiring shape that passes the flag in any
equivalent spelling the regex matches still flips the state.

Both directions are pinned, the family's standard shape:

- while no executed line of the workflow passes ``--summary`` to the
  audit script, both docs must carry the not-yet wording anchored to
  this entry's own subject (the ``AUDIT_SUMMARY:`` record);
- once the argv edit lands, the not-yet wording must be dropped in the
  same PR, so a landed flag cannot stay described as absent.

The pending pins are anchored to the record's own subject on BOTH
sides of the flip (#892, the #884 class): ``docs/slo.md`` and the
runbook carry several near-identical "not yet invoked/wired" clauses
whose own steps stay genuinely unwired (CANARY_SUMMARY, weekly-stale,
patrol-liveness), and an un-anchored wired-branch assertNotRegex scans
the whole document, so the day this entry flips a sibling entry's
correct pending clause fails the suite on a doc that is right. Each
pin pairs the clause with the ``AUDIT_SUMMARY:`` record this entry is
about.

Standard-library ``unittest`` only; picked up through the
``test_*.py`` glob ``scripts/unittest_summary.sh`` runs for
``validate-formulae.yml``, whose daily scheduled run exercises this
file even on doc-only PRs the dorny paths filter skips.
"""

import re
import unittest
from pathlib import Path

from lib_wiring_doc_drift import reflow_safe

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
PATROL_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "startup-failure-patrol.yml"
SLO_DOC = slo_pages()

# The wiring act: a non-comment line of the patrol workflow invoking
# the audit script with the --summary flag. The command must name the
# script (so a --summary flag on some other command does not count)
# and the flag (so the bare --audit argv the step runs today does not
# count either). Whitespace between the script name and the flag is
# flexible (line continuations, quote boundaries).
_WIRING_ACT_RE = re.compile(
    r"check_burst_tracker_closes\.py[^\n#]*--summary"
)

# The argv-order act (kubestellar/homebrew-tap#985): the audit script's
# parser takes ``--audit REPOSITORY`` (a flag that consumes a value),
# so ``--audit --summary "$REPOSITORY"`` makes argparse read ``--summary``
# as ``--audit``'s argument and then reject the trailing repository with
# "argument --audit: expected one argument" (exit 2) - the wiring act's
# regex is satisfied by the broken order because it only checks that the
# flag appears on the command line, never that the argv is valid for the
# parser. The wiring PR's CI never executes the scheduled path it lands,
# so only the scheduled run itself proved the argv shape (#982/#983's
# class, this repository's third first-fire failure of wiring PR #972).
# The rule: ``--summary`` must not sit between ``--audit`` and its
# repository value; any of ``--summary --audit <repo>``,
# ``--audit <repo> --summary``, or ``--summary=<...}`` forms are valid
# for the parser, the broken order is not.
_ARGV_ORDER_BAD_RE = re.compile(
    r"check_burst_tracker_closes\.py[^\n#]*--audit\s+--summary"
)

# Both pending pins, anchored to the AUDIT_SUMMARY record this entry
# is about on both sides of the flip (the #892 lesson).
SLO_PENDING_RE = reflow_safe(
    "The flag is not yet passed by the workflow**:"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "The patrol's step does not yet pass the flag**"
)

# The pre-wiring grep diagnostics, whose truth the unwired branch
# holds and whose falsity the wired branch catches (a reader told to
# grep and find only the test suite, on a tree where the step passes
# the flag, is misled exactly as far as the pending wording misleads).
SLO_GREP_RE = reflow_safe(
    "grep a patrol run's log for `AUDIT_SUMMARY:` and you will find "
    "only the test suite"
)
RUNBOOK_GREP_RE = reflow_safe(
    "grep a patrol run's log for `AUDIT_SUMMARY:` today and you find "
    "only the test suite"
)


def _wired_lines(workflow_text: str) -> list[str]:
    """Non-comment workflow lines invoking the audit script with the flag."""
    return [
        line
        for line in workflow_text.splitlines()
        if _WIRING_ACT_RE.search(line) and not line.lstrip().startswith("#")
    ]


class AuditSummaryWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.patrol_text = PATROL_WORKFLOW.read_text(encoding="utf-8")
        cls.wired = bool(_wired_lines(cls.patrol_text))

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either an executed line of the patrol
        # workflow passes --summary to the audit script, or it does
        # not. This assertion exists so a rename of the script, the
        # step or the flag trips here rather than silently flipping
        # every other case to the "wired" branch through a failed
        # regex. A rename must update this file in the same PR.
        if not self.wired:
            self.assertIn(
                "check_burst_tracker_closes.py",
                self.patrol_text,
                "startup-failure-patrol.yml no longer invokes "
                "check_burst_tracker_closes.py - the wiring regex this "
                "suite branches on cannot anchor; update "
                "scripts/test_audit_summary_wiring_doc_drift.py in the "
                "same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "startup-failure-patrol.yml passes --summary to the "
                "close audit but docs/slo.md still says the flag is not "
                "yet passed by the workflow; update the AUDIT_SUMMARY "
                "entry to the live-record wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's AUDIT_SUMMARY entry does not state that "
                "the flag is not yet passed by the workflow, while "
                "startup-failure-patrol.yml passes no --summary flag; "
                "the script flag's contract is being documented as live "
                "coverage",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "startup-failure-patrol.yml passes --summary to the "
                "close audit but the runbook still says the patrol's "
                "step does not yet pass the flag; update the "
                "close-audit paragraph in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's close-audit paragraph does not "
                "state that the patrol's step does not yet pass the "
                "flag, while startup-failure-patrol.yml passes no "
                "--summary flag; the paragraph is teaching a live "
                "record that does not exist",
            )

    def test_slo_grep_diagnostic_matches_wiring_state(self):
        # The entry's own diagnostic for the unwired state ("grep for
        # AUDIT_SUMMARY: and you will find only the test suite") is a
        # factual claim about the repository. While the flag is
        # unwired it must hold; once the argv lands it is false as
        # written and must be rewritten in the same change (the same
        # guard test_canary_summary_wiring_doc_drift.py holds for the
        # CANARY_SUMMARY entry's diagnostic).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_GREP_RE,
                "startup-failure-patrol.yml passes --summary but "
                "docs/slo.md still tells the reader a grep for "
                "AUDIT_SUMMARY finds only the test suite; the "
                "diagnostic is false as written once the argv lands",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_GREP_RE,
                "docs/slo.md's AUDIT_SUMMARY entry no longer carries "
                "its grep-for-the-record diagnostic while the workflow "
                "passes no --summary flag; the entry's verification "
                "path for the unwired state was dropped",
            )

    def test_runbook_grep_diagnostic_matches_wiring_state(self):
        # The runbook's own grep diagnostic, the same guard for the
        # runbook's copy of the pending wording.
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_GREP_RE,
                "startup-failure-patrol.yml passes --summary but the "
                "runbook still tells the reader a grep for "
                "AUDIT_SUMMARY today finds only the test suite; the "
                "diagnostic is false as written once the argv lands",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_GREP_RE,
                "the runbook's close-audit paragraph no longer carries "
                "its grep-for-the-record diagnostic while the workflow "
                "passes no --summary flag; the paragraph's verification "
                "path for the unwired state was dropped",
            )

    def test_wiring_argv_is_valid_for_the_parser(self):
        # The argv-order act (kubestellar/homebrew-tap#985): a wiring
        # line whose argv argparse rejects satisfies the wiring-act
        # regex above while reddening the scheduled patrol run at its
        # first fire - the wiring PR's CI never executes the scheduled
        # path it lands. The parser takes ``--audit REPOSITORY`` (a
        # flag consuming a value), so ``--summary`` must not sit
        # between ``--audit`` and the repository. Red-first: the
        # pre-#985 workflow line (``--audit --summary "$REPOSITORY"``)
        # fails this assertion while passing every other case in this
        # suite.
        for line in _wired_lines(self.patrol_text):
            self.assertIsNone(
                _ARGV_ORDER_BAD_RE.search(line),
                "startup-failure-patrol.yml invokes "
                "check_burst_tracker_closes.py with `--audit --summary` "
                "- argparse reads --summary as --audit's value and "
                "rejects the trailing repository (exit 2, kubestellar/"
                "homebrew-tap#985). Put --summary before --audit or "
                "after the repository value: " + line.strip(),
            )

    def test_docs_name_the_regression_suite(self):
        # The SLO entry must keep pointing at the suite that pins the
        # flag's behavior, so an operator triaging an audit-step
        # failure can find the record's guarantees in one hop (the
        # same guard the weekly-stale entry's suite holds for the
        # runbook's copy; the runbook names the script and the record
        # in its close-audit paragraph, which its own grep diagnostic
        # already anchors, so the suite-name guard is the SLO entry's).
        self.assertIn(
            "test_check_burst_tracker_closes.py",
            self.slo_text,
            "docs/slo.md no longer names "
            "scripts/test_check_burst_tracker_closes.py; the "
            "AUDIT_SUMMARY record's contract must keep the suite "
            "reference",
        )


if __name__ == "__main__":
    unittest.main()
