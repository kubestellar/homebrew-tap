#!/usr/bin/env python3
r"""Drift tests pinning the stuck-inprogress-count coverage claim to
``alert-canary.yml``'s actual wiring state (the finished-jobs residue
class, the stuck-run family's second member).

``scripts/startup_failure_patrol.sh`` gained the tested
``stuck-inprogress-count`` mode: it counts this repository's workflow
runs still ``in_progress`` older than
``STUCK_INPROGRESS_THRESHOLD_HOURS`` (default 6h), reading the Actions
API's server-computed ``total_count`` over a server-side
``created=*..<before>`` window, printing one ``run_count=<N>`` line,
and keeping the dead-query-reds-the-detector polarity every patrol
mode carries. No other detector in this tap can see the class: a run
whose jobs ran and completed while the run-level record never closed
has no completed event and no conclusion, and it UPDATES the
timestamps the weekly-stale liveness read treats as freshness, while
``stuck-queued-count`` scopes to ``status=queued``. The class is
proven live in the org (console's Label Helper run 30165202220, stuck
``in_progress`` since 2026-07-25 with its one job green seven seconds
in, invisible to console's status-filter-less patrol for five months
- console #26612; the console-marketplace sibling landed the same
mode first, its #1544). This repository held zero in_progress zombies
at the mode's landing, so the coverage is preventive. The mode's
behavior is regression-tested in the si1-si10 section of
``scripts/test_startup_failure_patrol.stuck.sh``; the workflow step
that alarms on a non-zero count (the ``Check for stuck in_progress
runs`` step in ``.github/workflows/alert-canary.yml``, deduping onto
the stable ``Workflow failure: run stuck in_progress after its jobs
completed`` title, publishing
``stuck_inprogress_status``/``stuck_inprogress_run_count``/
``stuck_inprogress_action`` record legs and exiting 1 on a detected
window) landed with a workflows-capable lane, closing the two-half
shape the stuck-queued (#971), stranded-check (#1147) and
canary-liveness (#1136) entries took.

This suite is the wiring-doc drift family's seventh member. It keys
on the same wiring act the stuck-queued sibling does: a non-comment
executed line of ``alert-canary.yml`` invoking the mode. A comment
mentioning the mode does not wire it, and any wiring shape that calls
the tested mode flips the state. The workflow half landed with the
``Check for stuck in_progress runs`` step, so the wired branch is the
live branch: the runbook's pending wording is gone and this suite
holds it gone.

The pinned doc is the runbook's triage step alone, not
``docs/slo.md``: that file sits at its file-size-ratchet ceiling
(1550 lines, seeded at the landed main size by the row that watches
it), so the class's coverage record lives single-sourced in the
runbook's numbered triage step until the doc's split lands - adding
an SLO entry today would redden the size ratchet on a file with zero
headroom. When the split lands and the entry gains room, extend this
suite with the slo.md pin the stuck-queued sibling carries (the
pending wording anchored to this entry's own subject, both
directions).

Both directions are pinned, the family's standard shape:

- while no executed line of the workflow invokes
  ``stuck-inprogress-count``, the runbook paragraph must carry the
  not-yet wording anchored to this entry's own subject (the
  finished-jobs residue class / the mode's count);
- once a step that invokes the mode exists in ``alert-canary.yml``,
  the not-yet wording must be dropped in the same PR that lands it.

The pin is anchored to this entry's own subject on both sides of
the flip (#892's rule): the runbook carries several "not yet
invoked/wired" clauses whose own steps stay genuinely unwired, and an
un-anchored wired-branch assertNotRegex scans the whole document, so
the day this entry flips a sibling entry's correct pending clause
fails the suite on a doc that is right. The pin pairs the clause with
the stuck-inprogress mode this entry is about.

Standard-library ``unittest`` only, importing the shared
``lib_wiring_doc_drift`` helpers; the daily ``validate-formulae``
discovery runs it even on doc-only PRs the path filter skips.
"""

import re
import unittest

from lib_wiring_doc_drift import invocation_lines, read_wiring_state, reflow_safe

# The mode-name regex: alert-canary.yml wiring this suite detects.
_STUCK_INPROGRESS_MODE_RE = re.compile(r"stuck-inprogress-count\b")

# The pending pin, anchored to the stuck-inprogress mode's own
# subject on both sides of the wiring flip (#892, the #884 class).
RUNBOOK_PENDING_RE = reflow_safe(
    "The mode is not yet invoked by any workflow: the alarm step"
)

# The by-hand backstop command the runbook teaches for the unwired
# state; once the canary step lands, the runbook's paragraph must be
# rewritten in the same PR (the command stays a valid manual check,
# but the paragraph's framing as the coverage goes).
RUNBOOK_BACKSTOP_RE = reflow_safe(
    "this paragraph and the by-hand count are the coverage"
)

# The regression suite both docs must keep naming, so an operator
# triaging a stuck-inprogress alarm (or reading the pending entry) can
# find the mode's guarantees in one hop.
REGRESSION_SUITE = "test_startup_failure_patrol.stuck.sh"


class StuckInprogressWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_STUCK_INPROGRESS_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the
        # mode on an executed line, or it does not. A rename of the
        # mode (stuck-inprogress-count) must trip here rather than
        # silently flipping every other case to the "wired" branch
        # through a failed regex. A rename must update this file in
        # the same PR.
        if not self.wired:
            self.assertEqual(
                invocation_lines(self.canary_text, _STUCK_INPROGRESS_MODE_RE),
                [],
                "alert-canary.yml appears to reference "
                "stuck-inprogress-count only in comments; if the mode "
                "was renamed, update the regex in "
                "scripts/test_stuck_inprogress_wiring_doc_drift.py "
                "in the same PR",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes stuck-inprogress-count but "
                "the runbook still says the mode is not yet invoked "
                "by any workflow; update the finished-jobs residue "
                "paragraph in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's finished-jobs residue paragraph "
                "does not state that the mode is not yet invoked by "
                "any workflow, while alert-canary.yml invokes no "
                "stuck-inprogress-count mode; the paragraph is "
                "teaching live coverage that does not exist",
            )

    def test_runbook_backstop_framing_matches_wiring_state(self):
        # The runbook's by-hand backstop ("this paragraph and the
        # by-hand count are the coverage") is the unwired state's
        # framing. Once the canary step lands it is stale as written
        # and must be rewritten in the same change.
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_BACKSTOP_RE,
                "alert-canary.yml invokes stuck-inprogress-count but "
                "the runbook still frames the by-hand count as the "
                "coverage; update the paragraph's framing in the "
                "wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_BACKSTOP_RE,
                "the runbook's finished-jobs residue paragraph no "
                "longer frames the by-hand count as the coverage "
                "while alert-canary.yml invokes no "
                "stuck-inprogress-count mode; the paragraph lost its "
                "unwired-state framing",
            )

    def test_docs_name_the_regression_suite(self):
        # Both docs must keep pointing at the suite that pins the
        # mode's behavior, so an operator triaging a
        # stuck-inprogress alarm can find the tested half's
        # guarantees in one hop.
        for name, text in (
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    REGRESSION_SUITE,
                    text,
                    f"{name} no longer names "
                    f"scripts/{REGRESSION_SUITE}; the finished-jobs "
                    "residue coverage claim must keep the suite "
                    "reference",
                )


if __name__ == "__main__":
    unittest.main()
