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

The pinned docs are the runbook's triage step and the SLO document's
coverage-gap entry. The class's SLO entry was deliberately deferred
while the pre-split ``docs/slo.md`` sat at its 1550-line
file-size-ratchet ceiling with zero headroom (the coverage record
lived single-sourced in the runbook's numbered triage step), and the
#1256 split removed that ceiling: issue #1257 landed the entry on
the split pages and this suite carries the slo.md pin the
stuck-queued sibling always had (the wording anchored to this
entry's own subject, both directions).

Both directions are pinned, the family's standard shape:

- while no executed line of the workflow invokes
  ``stuck-inprogress-count``, both docs must carry the not-yet
  wording anchored to this entry's own subject (the finished-jobs
  residue class / the mode's count);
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

# The SLO entry's pending pin, anchored to this entry's own subject
# the same way (the #892 rule): the doc carries several near-identical
# "not yet invoked/wired" clauses whose own steps stay genuinely
# unwired - and the stranded-check sibling's pending phrase shares its
# opening words with this entry's - so an un-anchored wired-branch
# assertNotRegex scanning the whole document would fail on a sibling
# entry's correct pending clause the day this entry flips. Pairing the
# clause with this entry's own step name keeps the pin on this entry
# alone.
SLO_PENDING_RE = reflow_safe(
    "The workflow half is parked for a workflows-capable lane to"
    " land the Check for stuck in_progress runs step"
)

# The wired-branch host claim, the stranded sibling's two-sided
# shape: once the step lands, the entry must name the host step it
# runs in, so a wiring PR that drops the pending clause without
# stating where the check now runs still fails (a heading that
# claims coverage its own entry does not explain).
SLO_WIRED_RE = reflow_safe("Check for stuck in_progress runs")

# The entry's own subject, the slicer the host pin reads: the bold
# heading text that opens the finished-jobs residue gap entry (the
# LAST "Alert-canary health" heading in the concatenated view - the
# stranded-check entry shares the same bold prefix, so the slice
# starts at this entry's own heading and reads to the end of the
# document, which is this entry's end).
SLO_ENTRY_SUBJECT_RE = reflow_safe(
    "has the same gap shape for the state class neither a"
    " conclusion-based arm nor an age-based liveness read can see"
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

    def _slo_entry_text(self) -> str:
        """The finished-jobs residue entry's own slice of the SLO doc.

        The concatenated split-document view carries the step name in
        the record-enumeration page too, so the wired-branch host pin
        must read this entry's own text (its heading to the end of
        its top-level bullet), the same slicing discipline the
        heading suite applies: a whole-document assertRegex would
        pass on the enumeration's mention while this entry itself
        stopped naming the host.
        """
        subject = SLO_ENTRY_SUBJECT_RE.search(self.slo_text)
        if subject is None:
            return ""
        return self.slo_text[subject.start() :]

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

    def test_slo_doc_matches_wiring_state(self):
        # The SLO coverage-gap entry's pending wording, anchored to
        # this entry's own subject: while the workflow invokes no
        # stuck-inprogress-count mode the entry must say so, and once
        # the step lands the parked wording must go in the same PR
        # (the stuck-queued sibling's slo.md pin, carried here since
        # #1257 landed the entry the #1251 deferral held back).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes stuck-inprogress-count but "
                "the SLO document's finished-jobs residue entry still "
                "says the workflow half is parked for a "
                "workflows-capable lane; update the entry to the "
                "landed-coverage wording in the wiring PR",
            )
            self.assertRegex(
                self._slo_entry_text(),
                SLO_WIRED_RE,
                "alert-canary.yml invokes stuck-inprogress-count but "
                "the SLO document's finished-jobs residue entry does "
                "not name the wired host step; the entry must state "
                "where the check now runs (the stranded-check "
                "sibling's two-sided wired branch)",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the SLO document's finished-jobs residue entry does "
                "not state that the workflow half is parked while "
                "alert-canary.yml invokes no stuck-inprogress-count "
                "mode; the entry is describing live coverage that "
                "does not exist",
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
            ("docs/slo.md", self.slo_text),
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
