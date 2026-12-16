#!/usr/bin/env python3
r"""Drift tests pinning the alert-health coverage claim to
``alert-canary.yml``'s actual wiring state.

The ``alert-failure-count`` / ``alert-failure-body`` modes of
``scripts/workflow_failure_notify.sh`` (the health half of the canary's
watch on the alert workflow itself) close the blind spot the liveness
count cannot: ``canary-run-count`` is conclusions-free by design (the
alert's runs are overwhelmingly ``skipped``, so a conclusion filter
cannot answer "did it run"), which makes it blind to health - an alert
workflow stuck failing reads ``run_count=100`` and the canary's record
prints ``status:"pass"`` while every protection it owes the nine
watched workflows is offline. This repository lived exactly that shape
on 2026-09-15/16: a 12-run failure burst (all dying at the ``Open new
issue`` step, #447's missing-checkout defect) left zero trackers,
because the alert's own filing step is the failure path.

The modes' contract is regression-tested in
``scripts/test_workflow_failure_notify_alert_failure.sh``; the workflow
step that would invoke them lives under ``.github/workflows/
alert-canary.yml`` (a ``Check the alert workflow's runs are succeeding``
step beside the liveness step) and needs a workflows-capable lane or a
maintainer, so the step is pending and this suite holds the docs to
that state. This is the tap instance of the wiring-state family
(``scripts/test_patrol_canary_wiring_doc_drift.py`` and its three
siblings, sharing ``scripts/lib_wiring_doc_drift.py``): a doc that
states coverage in the present tense while no workflow invokes the
mode reads as live coverage during exactly the recurrence it was
written for, and the pending wording can rot in either direction (a
landed step still described as unwired, or present-tense coverage
while no step exists) with no failing test.

Both directions are pinned, the same shape:

- while no executed line of ``alert-canary.yml`` invokes the mode, the
  docs/slo.md entry and the runbook section must carry the not-yet
  wording anchored to their own subject;
- once a step invokes ``alert-failure-count``, the not-yet wording
  must be dropped in the same PR that lands it.

The pending pins are anchored to the entry's own subject on BOTH sides
of the flip (the #892 / #884 collision class): docs/slo.md and the
runbook carry several near-identical "not yet invoked/wired" clauses
whose own steps stay genuinely unwired, and an un-anchored
wired-branch assertNotRegex scanning the whole document fails the
suite on a doc that is right the day a sibling entry's clause trips
it.

Standard-library ``unittest`` only, matching the wiring-state suites;
``validate-formulae.yml`` picks the file up through
``scripts/unittest_summary.sh``'s ``test_*.py`` glob, and the daily
scheduled run exercises it even on doc-only PRs the paths filter
skips.
"""

import re
import unittest

from lib_wiring_doc_drift import read_wiring_state, reflow_safe

# The wiring act: the step in alert-canary.yml must invoke the tested
# mode on an executed (non-comment) line.
_ALERT_FAILURE_MODE_RE = re.compile(r"alert-failure-count")

# Both pending pins are anchored to the alert-health entry's own
# subject on BOTH sides of the wiring flip.
SLO_PENDING_RE = reflow_safe(
    "No workflow step invokes `alert-failure-count` yet**: `alert-canary.yml`"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "no workflow line invokes `alert-failure-count` yet**: `alert-canary.yml`"
)

# The present-tense claims whose reappearance while the step is
# unwired is the exact drift these tests exist to catch.
SLO_LIVE_CLAIM_RE = reflow_safe(
    "the canary's health step counts the alert workflow's own failing runs"
)
RUNBOOK_LIVE_CLAIM_RE = reflow_safe(
    "The canary also checks the alert workflow's own runs are succeeding"
)


class AlertFailureWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_ALERT_FAILURE_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the mode
        # on an executed line, or it does not. A rename of the mode
        # trips here rather than silently flipping every other case to
        # the "wired" branch through a failed regex; a rename must
        # update this file in the same PR.
        if not self.wired:
            self.assertEqual(
                [
                    line
                    for line in self.canary_text.splitlines()
                    if _ALERT_FAILURE_MODE_RE.search(line)
                    and not line.lstrip().startswith("#")
                ],
                [],
                "alert-canary.yml appears to reference "
                "alert-failure-count only in comments; if the mode was "
                "renamed, update the regex in "
                "scripts/test_alert_failure_wiring_doc_drift.py in the "
                "same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes alert-failure-count but "
                "docs/slo.md still says the step is not yet invoked by "
                "any workflow; update the alert-health entry to the "
                "live-coverage wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's alert-health entry does not state that "
                "the step is not yet invoked by any workflow, while "
                "alert-canary.yml calls no alert-failure mode; the "
                "modes' contract is being documented as live coverage",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes alert-failure-count but the "
                "runbook still says the health step is not yet wired; "
                "update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's canary section does not state "
                "that the health step is not yet wired into "
                "alert-canary.yml, while the workflow calls no "
                "alert-failure mode; the section is teaching live "
                "coverage that does not exist",
            )

    def test_slo_doc_present_tense_claim_absent_while_unwired(self):
        # The strongest form of the drift: a present-tense sentence
        # that reads as live coverage. While the step is unwired it
        # must not appear; once wired, this test holds no opinion.
        if self.wired:
            self.skipTest("alert-health step is wired; live wording allowed")
        self.assertNotRegex(
            self.slo_text,
            SLO_LIVE_CLAIM_RE,
            "docs/slo.md states the canary's health step counts the "
            "alert workflow's own failing runs while alert-canary.yml "
            "invokes no alert-failure mode; the coverage claim is "
            "false as written",
        )

    def test_runbook_present_tense_claim_absent_while_unwired(self):
        if self.wired:
            self.skipTest("alert-health step is wired; live wording allowed")
        self.assertNotRegex(
            self.runbook_text,
            RUNBOOK_LIVE_CLAIM_RE,
            "the failure runbook states the canary also checks the "
            "alert workflow's own runs are succeeding while "
            "alert-canary.yml invokes no alert-failure mode; the "
            "section teaches coverage that does not exist",
        )


if __name__ == "__main__":
    unittest.main()
