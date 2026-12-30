#!/usr/bin/env python3
r"""Drift tests pinning the weekly-liveness coverage claim to
``alert-canary.yml``'s actual wiring state.

Four workflows in this repository run on a weekly cron (``codeql.yml``,
``scorecard.yml``, ``fuzz.yml``, ``actionlint.yml``), and the
scheduled-workflow-failure alert fires only on ``workflow_run``
``completed`` events: a weekly workflow that stops triggering entirely
produces zero events, so the alert cannot see it, the canary's 24h
liveness check watches only the alert workflow itself, and the SLO
table's "fraction of scheduled runs that succeed" is vacuous with no
runs in the denominator. The tested script half landed with
``weekly-stale`` / ``weekly-stale-body`` modes in
``scripts/workflow_failure_notify.sh`` plus doc lines stating the
coverage as pending; the workflow step that would invoke them lives
under ``.github/workflows/alert-canary.yml`` and needs a
workflows-capable lane.

These tests hold both docs to the pending-wiring convention, in both
directions (the same shape
``scripts/test_patrol_canary_wiring_doc_drift.py`` established for the
patrol-liveness half):

- while the workflow lacks a weekly-liveness step, both docs must say
  the step is **not yet** invoked (present-tense coverage claims fail);
- once a step that invokes ``weekly-stale`` exists in
  ``alert-canary.yml``, the not-yet wording must be dropped in the same
  PR that lands it.

Detection is deliberately on the wiring act, invoking ``weekly-stale``
on a non-comment line of the workflow, not on step names or env-var
names, so any wiring shape that calls the tested mode flips the state.
The non-comment line filter, the whitespace-flexible wording pins and
the wiring-state read live in ``scripts/lib_wiring_doc_drift.py``,
shared with the patrol-liveness and PR-filter-parity suites: two of
those three grew byte-identical copies of the helpers, which the jscpd
ratchet (baseline 0) rejects.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks the
file up through ``scripts/unittest_summary.sh``'s ``test_*.py`` glob,
and the daily scheduled run exercises it even on doc-only PRs the
paths filter skips.
"""

import re
import unittest

from lib_wiring_doc_drift import invocation_lines, read_wiring_state, reflow_safe

# The wiring act: the step in alert-canary.yml must invoke the tested
# mode. The non-comment filter, the doc-wording pins and the
# wiring-state read come from lib_wiring_doc_drift, shared with the
# patrol-liveness and PR-filter-parity suites (the byte-identical
# copies the jscpd ratchet, baseline 0, rejects).
_WEEKLY_STALE_MODE_RE = re.compile(r"weekly-stale\b")

# Both pending pins are anchored to the weekly-liveness entry's own
# subject on BOTH sides of the wiring flip (#892, the #884 class):
# docs/slo.md and the runbook carry several near-identical "not yet
# invoked/wired" clauses whose own steps stay genuinely unwired
# (CANARY_SUMMARY, patrol-canary #837), and an un-anchored
# wired-branch assertNotRegex scans the whole document, so the day
# this entry flips a sibling entry's correct pending clause fails the
# suite on a doc that is right. The parity suite false-positived on
# exactly that shape the day its wiring landed (#884, fixed by #891).
# Each pin must pair the clause with this entry's own subject: the
# SLO pin with the weekly-liveness step this entry is about, the
# runbook pin with the sentence's own parenthetical context, so a
# sibling entry's clause cannot satisfy or trip either branch.
SLO_PENDING_RE = reflow_safe(
    "The modes are not yet invoked by any workflow**: the weekly-liveness step"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "the canary step that invokes them is pending): this runbook's"
)

# The four weekly workflow files the docs and any future wiring step
# must agree on, so the coverage claim cannot silently shrink to the
# workflows an operator happens to remember.
WEEKLY_FILES = ("codeql.yml", "scorecard.yml", "fuzz.yml", "actionlint.yml")

# The three daily-cron workflow files the same step watches since
# #1273 at a 24h period + 36h grace: brew-ci.yml and validate-formulae.yml
# carry the tap's artifact-drift detection, and stale.yml is the same
# blind class (a stopped daily cron produces zero workflow_run events).
DAILY_FILES = ("brew-ci.yml", "validate-formulae.yml", "stale.yml")

# The loop-entry shape the wiring step's run block must carry for every
# watched file once #1273's widening is in: one '<file> <period>
# <grace>' triple per line, quoted, so the per-file cadence table cannot
# silently lose a row or fall back to a period-less loop.
_LOOP_ENTRY_RE = re.compile(r"^\s*'([a-z0-9-]+\.yml) (\d+) (\d+)'", re.M)


class WeeklyStaleWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_WEEKLY_STALE_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the mode
        # on an executed line, or it does not. A rename of the mode
        # (weekly-stale) must trip here rather than silently flipping
        # every other case to the "wired" branch through a failed
        # regex. A rename must update this file in the same PR.
        if not self.wired:
            self.assertEqual(
                invocation_lines(self.canary_text, _WEEKLY_STALE_MODE_RE),
                [],
                "alert-canary.yml appears to reference weekly-stale "
                "only in comments; if the mode was renamed, update the "
                "regex in scripts/test_weekly_stale_wiring_doc_drift.py "
                "in the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes weekly-stale but docs/slo.md "
                "still says the modes are not yet invoked by any "
                "workflow; update the weekly-liveness entry to the "
                "live-coverage wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's weekly-liveness entry does not state that "
                "the modes are not yet invoked by any workflow, while "
                "alert-canary.yml calls no weekly-stale mode; the "
                "script modes' contract is being documented as live "
                "coverage",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes weekly-stale but the runbook "
                "still says the canary step that invokes them is "
                "pending; update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's canary section does not state "
                "that the canary step invoking the weekly modes is "
                "pending, while the workflow calls no weekly-stale "
                "mode; the section is teaching live coverage that does "
                "not exist",
            )

    def test_docs_name_all_four_weekly_files(self):
        # The coverage claim must keep naming every weekly workflow: a
        # doc edit that drops one file narrows the claimed coverage
        # without any decision, and a future wiring step that checks
        # fewer files than the docs teach is the same drift from the
        # other side. The runbook's canary section carries the full
        # list; the SLO entry names them with their cron slots.
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                for wf in WEEKLY_FILES:
                    self.assertIn(
                        wf,
                        text,
                        f"{name} no longer names {wf}; the "
                        "weekly-liveness coverage claim must keep the "
                        "full four-workflow list (or record a decision "
                        "narrowing it)",
                    )

    def test_runbook_names_the_regression_suite(self):
        # The runbook must keep pointing at the suite that pins the
        # modes' contract, so an operator triaging a weekly-staleness
        # alarm can find the tested half's guarantees in one hop.
        self.assertIn(
            "test_workflow_failure_notify_weekly_stale.sh",
            self.runbook_text,
            "the runbook no longer names "
            "scripts/test_workflow_failure_notify_weekly_stale.sh; the "
            "weekly-liveness paragraph must keep the suite reference",
        )

    def test_wiring_step_watches_the_daily_three(self):
        # #1273's widening: the loop must carry a '<file> <period>
        # <grace>' entry for every daily-cron workflow too, so a
        # stopped daily cron (brew-ci.yml's artifact-drift catch-all
        # above all) cannot go dark with every alert green. The
        # coverage claim in both docs names the daily three, and the
        # wiring must not shrink below what the docs teach.
        if not self.wired:
            self.skipTest("weekly-stale not wired; the daily widening rides the wiring")
        entries = {
            m.group(1): (m.group(2), m.group(3))
            for m in _LOOP_ENTRY_RE.finditer(self.canary_text)
        }
        for wf in DAILY_FILES:
            self.assertIn(
                wf,
                entries,
                f"alert-canary.yml's weekly-stale loop carries no '{wf}' "
                "entry: the daily-cron workflows are part of the "
                "liveness coverage #1273 widened the step to (24h period "
                "+ 36h grace)",
            )
        for wf in DAILY_FILES:
            self.assertEqual(
                entries.get(wf),
                ("24", "36"),
                f"alert-canary.yml's '{wf}' loop entry carries period/grace "
                f"{entries.get(wf)!r} instead of ('24', '36'): the daily "
                "cadence's two-periods-at-most rule (one missed or "
                "jitter-delayed slot quiet, two pages) is what the docs "
                "teach for the daily three",
            )
        for wf in WEEKLY_FILES:
            self.assertEqual(
                entries.get(wf),
                ("168", "60"),
                f"alert-canary.yml's '{wf}' loop entry carries period/grace "
                f"{entries.get(wf)!r} instead of ('168', '60'): the weekly "
                "four keep the landed cadence (168h period + 60h grace) "
                "#877 wired",
            )

    def test_docs_name_the_daily_three(self):
        # The other direction of the #1273 widening: both docs must
        # keep naming the daily three beside the weekly four, so the
        # coverage claim cannot silently shrink back to the weekly set.
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                for wf in DAILY_FILES:
                    self.assertIn(
                        wf,
                        text,
                        f"{name} no longer names {wf}; the daily-cron "
                        "liveness coverage (#1273) must keep the "
                        "three-workflow list in both documents",
                    )


if __name__ == "__main__":
    unittest.main()
