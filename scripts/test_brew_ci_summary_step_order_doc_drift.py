#!/usr/bin/env python3
r"""Drift test pinning ``brew-ci.yml``'s summary/untap step order (issue #1263).

``scripts/brew_ci_summary.sh`` counts the formulae the job's install
leg actually installed via ``brew list --formula`` (its
``installed_count`` leg), so the record is only meaningful while those
formulae are still tapped. The ubuntu leg's "Untap self before
post-cleanup" step (``scripts/brew_untap_self.sh``, ``if: always() &&
matrix.os == 'ubuntu-latest'``) uninstalls all of them, and for 102
days it sat *above* the "Emit CI-observability summary" step, so every
ubuntu run recorded ``installed_count:0`` regardless of what the
install leg did - the macOS leg, which has no untap step, recorded 3
every time. Issue #1263 filed the inversion; the fix is the one-line
reorder that puts the summary step back above the untap step.

This suite pins the order both ways, the wiring-state family's
standard shape (``lib_wiring_doc_drift``'s comment-does-not-wire
reader is not needed here - both steps are already wired; what this
entry pins is their sequence):

- the "Emit CI-observability summary" step must appear before the
  "Untap self before post-cleanup" step in the ``brew-audit-and-install``
  job's step list, so the summary counts a live Cellar;
- the docs must describe the summary as emitted *before* the untap
  teardown, so a doc that re-introduces the "runs even when an earlier
  step failed ... after the untap" ordering claim, or a future reorder
  that re-inverts the two steps, fails this suite.

Stdlib ``unittest`` only (no third-party imports). The suite is
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob,
which ``validate-formulae.yml`` runs on every PR and daily.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BREW_CI = REPO_ROOT / ".github" / "workflows" / "brew-ci.yml"
SLO_RECORDS = REPO_ROOT / "docs" / "slo" / "slo-structured-records.md"

SUMMARY_STEP = "- name: Emit CI-observability summary"
UNTAP_STEP = "- name: Untap self before post-cleanup"


def _step_positions(workflow_text: str) -> tuple[int, int]:
    """Line indexes (0-based) of the summary and untap step headers."""
    summary_at = workflow_text.index(SUMMARY_STEP)
    untap_at = workflow_text.index(UNTAP_STEP)
    return summary_at, untap_at


class BrewCiStepOrder(unittest.TestCase):
    def test_summary_step_runs_before_untap_step(self):
        """The summary must count a live Cellar: untap uninstalls it."""
        workflow_text = BREW_CI.read_text(encoding="utf-8")
        summary_at, untap_at = _step_positions(workflow_text)
        self.assertLess(
            summary_at,
            untap_at,
            "brew-ci.yml runs the untap teardown before the CI-observability "
            "summary, so BREW_CI_SUMMARY reads installed_count:0 on ubuntu "
            "again (issue #1263's inversion): move the summary step back "
            "above the untap step.",
        )

    def test_both_steps_still_wired_in_brew_ci(self):
        """The reorder must not drop either step from the job."""
        workflow_text = BREW_CI.read_text(encoding="utf-8")
        self.assertIn(SUMMARY_STEP, workflow_text)
        self.assertIn(UNTAP_STEP, workflow_text)

    def test_slo_records_describe_summary_before_untap(self):
        """The SLO records page must keep the post-fix ordering claim.

        The page's Formula CI health entry documents the
        ``BREW_CI_SUMMARY`` record; after #1263's fix it states the
        step runs before the ubuntu untap teardown (so
        ``installed_count`` reflects what the install leg installed).
        A doc rewrite that drops the ordering claim fails here, the
        same way a workflow reorder fails the first test.
        """
        records_text = SLO_RECORDS.read_text(encoding="utf-8")
        # whitespace-flexible join, the family's reflow_safe shape
        pattern = re.compile(
            r"\s+".join(
                re.escape(word)
                for word in (
                    "before the ubuntu-only untap teardown empties the "
                    "Cellar (issue [#1263]"
                ).split()
            )
        )
        self.assertRegex(
            records_text,
            pattern,
            "docs/slo/slo-structured-records.md must state that the "
            "BREW_CI_SUMMARY record is emitted before the ubuntu untap "
            "teardown (issue #1263): the ordering is what makes "
            "installed_count meaningful on the ubuntu leg.",
        )


if __name__ == "__main__":
    unittest.main()
