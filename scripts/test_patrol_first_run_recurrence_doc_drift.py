#!/usr/bin/env python3
r"""Drift tests for the 2026-12-06 patrol first-run recurrence record.

The startup-failure patrol - the only detector for the
``pull_request_target`` ``startup_failure`` burst class - completed its
first successful run ever on 2026-12-06 08:19:11 UTC (run 47627256495,
``schedule`` event), 23 hours 59 minutes after its only prior run
(2026-12-05 08:19:02Z, run 47498459354) failed at ``Set up job`` on the
mistyped ``actions/checkout`` pin that #843 fixed at 12:48:51Z on
2026-12-05.

That first completed run is load-bearing for three facts the runbook and
``docs/slo.md`` now record, and these tests fail if any of them is
dropped or weakened:

1. **The run happened and was a schedule run.** The patrol's
   verification story ("passes on ``main`` means a completed patrol run")
   had zero completed runs to point at until 2026-12-06; the fix's own
   Closing-the-Loop verification rule (landed in #854, *after* the #843
   fix it retrofits) was satisfied by the cron, not by the dispatch the
   rule prescribes. The runbook and SLO doc both cite the run id and its
   outcome, so an operator reading either learns the patrol has actually
   detected a burst at least once, not only in its test suite.
2. **The burst it detected was real, current and external.** The run
   filed issue #867 listing exactly 112 in-class runs across 17 branches
   in its 26-hour window (cross-validated against the Actions API on
   2026-12-06: 96 + 16 runs between 2026-12-05T06:19:11Z and
   2026-12-06T08:19:11Z), the same zero-jobs / 404-logs signature as the
   2026-12-04 event, still correlated across all five sibling
   ``kubestellar/*`` repositories into the morning of 2026-12-06, with
   the four workflow files unchanged since ``bf2132a`` (2026-11-10) -
   the external classification, not a repo-local regression.
3. **The dispatch rule was violated a second time, and the cost is
   measured.** #843's fix landed 2026-12-05 12:48:51Z; no
   ``workflow_dispatch`` run followed; the next patrol execution was the
   2026-12-06 08:13 UTC cron. Every in-class run between the fix and
   that cron (65 in this repository between 2026-12-05T13:18:58Z and
   2026-12-06T06:34:42Z, verified 2026-12-06) stayed invisible to the
   only detector for those ~19.5 hours - the exact cost the Closing the
   Loop dispatch rule exists to prevent, incurred again one day after
   the rule landed. The record keeps the rule honest: it states the
   rule's first live test was failed by the process that landed it.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks the
file up through ``scripts/unittest_summary.sh``'s ``test_*.py`` glob, so
no wiring edit is needed for these assertions to run in CI.
"""

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"
SLO_DOC = REPO_ROOT / "docs" / "slo.md"

# The recurrence record subsection the 2026-12-06 event extends. The
# 2026-12-04 record it names stays intact (its own drift suite pins it);
# the new paragraph is the same record shape applied to the detected
# recurrence.
RECURRENCE_2026_12_06_HEADING = (
    "#### The burst recurred, and the patrol caught it (2026-12-06"
    " recurrence record)"
)
FIRST_RUN_ID = "47627256495"
FIRST_RUN_TIME = "2026-12-06 at 08:19:11 UTC"
BURST_ISSUE = "#867"
BURST_COUNT = "112 in-class runs"
BURST_BRANCHES = "17 branches"
SECOND_DISPATCH_GAP = "65 in-class runs"
SIBLING_STILL_FAILING = "console-marketplace` at 06:53:08Z"
WORKFLOW_FILES_UNCHANGED_SINCE = "bf2132a` (2026-11-10"


class PatrolFirstRunRecurrenceDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The first-run record exists and cites the run.
    # ------------------------------------------------------------------
    def test_recurrence_record_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_06_HEADING,
            self.runbook_text,
            "the 2026-12-06 recurrence record subsection was renamed or "
            "removed; without it the patrol's first completed run and "
            "the live burst it detected have no record in the runbook "
            "the burst issue's body points readers at",
        )

    def test_record_cites_the_run_id_and_time(self):
        for fact in (FIRST_RUN_ID, FIRST_RUN_TIME):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-06 recurrence record no longer cites "
                    f"{fact!r}; the run id and its completion time are "
                    "what make the 'first completed run' claim "
                    "checkable from the Actions API",
                )

    def test_record_says_it_was_a_schedule_run(self):
        # The dispatch rule's first live test was failed by process, not
        # by the workflow: the cron verified the fix, not a dispatch.
        # The record must say which, or the rule reads as followed.
        self.assertIn(
            "following day's cron, not a `workflow_dispatch`",
            self.runbook_text,
            "the 2026-12-06 record no longer states the patrol's first "
            "completed run was the next day's cron rather than a "
            "workflow_dispatch; without that, the Closing the Loop "
            "dispatch rule reads as having been followed",
        )

    # ------------------------------------------------------------------
    # 2. The detected burst's shape is pinned.
    # ------------------------------------------------------------------
    def test_record_cites_the_filed_issue(self):
        self.assertIn(
            BURST_ISSUE,
            self.runbook_text,
            "the recurrence record no longer cites the burst issue the "
            "patrol filed; the issue is the patrol's only user-visible "
            "output and the record's evidence",
        )

    def test_record_pins_the_window_count(self):
        self.assertIn(
            BURST_COUNT,
            self.runbook_text,
            "the 2026-12-06 record no longer pins the 112 in-class run "
            "count; if the count changed (new runs verified on a later "
            "audit), update the record and this constant together "
            "rather than dropping the count",
        )

    def test_record_pins_the_branch_count(self):
        self.assertIn(
            BURST_BRANCHES,
            self.runbook_text,
            "the 2026-12-06 record no longer pins the 17-branch spread; "
            "the branch count is what shows the burst was org-activity "
            "wide, not confined to the branch that landed the fix",
        )

    def test_record_pins_the_external_classification(self):
        # The 2026-12-04 record's classification ladder (signature +
        # sibling correlation + unchanged files) is the part an operator
        # re-runs on a recurrence; the record must show it was applied,
        # not inherited.
        for fact in (SIBLING_STILL_FAILING, WORKFLOW_FILES_UNCHANGED_SINCE):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-06 record no longer cites {fact!r}; "
                    "the external classification must be re-derived per "
                    "recurrence (sibling correlation, unchanged "
                    "workflow files), not carried over from the "
                    "2026-12-04 record",
                )

    # ------------------------------------------------------------------
    # 3. The second dispatch-rule violation is recorded with its cost.
    # ------------------------------------------------------------------
    def test_record_cites_the_second_dispatch_gap(self):
        self.assertIn(
            SECOND_DISPATCH_GAP,
            self.runbook_text,
            "the 2026-12-06 record no longer cites the 65 in-class runs "
            "that stayed invisible between the #843 fix and the next "
            "cron; that figure is the measured cost of the second "
            "dispatch-rule violation and the reason the rule stays in "
            "the Closing the Loop section",
        )

    # ------------------------------------------------------------------
    # docs/slo.md agreement.
    # ------------------------------------------------------------------
    def test_slo_doc_no_longer_claims_only_one_scheduled_run(self):
        # docs/slo.md's patrol-coverage caveat said "the patrol's only
        # scheduled run to date" as of 2026-12-05; the 2026-12-06 run
        # made that stale. The SLO doc must carry the current state:
        # the patrol has completed runs, and its record of a burst is
        # only as complete as its cadence - the property stands.
        self.assertNotIn(
            "the patrol's only scheduled run to date",
            self.slo_text,
            "docs/slo.md still claims the patrol's only scheduled run "
            "is the 2026-12-05 failure; the 2026-12-06 08:19:11Z run "
            "completed successfully and filed #867, so the claim is "
            "stale - update the coverage caveat to the current run "
            "history in the same PR as this test",
        )

    def test_slo_doc_records_the_first_completed_run(self):
        self.assertIn(
            "first completed run (2026-12-06\n  08:19 UTC, filing #867)",
            self.slo_text,
            "docs/slo.md's patrol coverage paragraph no longer records "
            "the patrol's first completed run and the burst issue it "
            "filed; an operator reading only the SLO doc should learn "
            "the patrol has detected a real burst, not only that it "
            "exists",
        )


if __name__ == "__main__":
    unittest.main()
