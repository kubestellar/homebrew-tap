#!/usr/bin/env python3
r"""Drift tests pinning the stuck-queued-count coverage claim to
``alert-canary.yml``'s actual wiring state (issue #971's folded
run-that-never-starts finding).

``scripts/startup_failure_patrol.sh`` gained the tested
``stuck-queued-count`` mode (the port of kubestellar-mcp #1552 and
docs #7905): it counts this repository's workflow runs still
``queued`` older than ``STUCK_THRESHOLD_HOURS`` (default 6h), reading
the Actions API's server-computed ``total_count`` over a server-side
``created=*..<before>`` window, printing one ``run_count=<N>`` line,
and keeping the dead-query-reds-the-detector polarity every patrol
mode carries. No other detector in this tap can see the class: a run
that never starts has no conclusion, no jobs and no events, so the
alert workflow's ``workflow_run`` arm, the canary's patrol-liveness
step, ``list-runs``' concluded-``startup_failure`` query and the
weekly-stale modes are all blind to it. The mode's behavior is
regression-tested in
``scripts/test_startup_failure_patrol.stuck.sh`` (ten
red-first cases); the workflow step that would alarm on a non-zero
count (a ``Check for stuck queued runs`` step in
``.github/workflows/alert-canary.yml``, deduping onto a stable
``Workflow failure: run stuck in queued and never started`` title and
exiting 1 so a detected zombie reds the canary job) needs
workflows-write access this mode's landing author did not have, so
the mode landed script-first (the same two-half shape the
patrol-liveness (#837/#872), weekly-liveness (#877), canary-summary
(#865) and audit-summary (#957) entries took) and the docs describe
it as pending.

This suite is the wiring-doc drift family's sixth member. It keys on
the same wiring act the weekly-stable sibling does: a non-comment
executed line of ``alert-canary.yml`` invoking the mode. A comment
mentioning the mode does not wire it, and any wiring shape that calls
the tested mode flips the state.

Both directions are pinned, the family's standard shape:

- while no executed line of the workflow invokes
  ``stuck-queued-count``, both docs must carry the not-yet wording
  anchored to this entry's own subject (the run-that-never-starts
  class / the mode's count);
- once a step that invokes the mode exists in ``alert-canary.yml``,
  the not-yet wording must be dropped in the same PR that lands it.

The pending pins are anchored to this entry's own subject on BOTH
sides of the flip (#892, the #884 class): ``docs/slo.md`` and the
runbook carry several near-identical "not yet invoked/wired" clauses
whose own steps stay genuinely unwired (CANARY_SUMMARY, weekly-stale,
patrol-liveness, AUDIT_SUMMARY), and an un-anchored wired-branch
assertNotRegex scans the whole document, so the day this entry flips
a sibling entry's correct pending clause fails the suite on a doc
that is right. Each pin pairs the clause with the stuck-queued mode
this entry is about.

Only the standard library is imported (``unittest`` plus the shared
``lib_wiring_doc_drift`` helpers); discovery comes from the
``test_*.py`` glob in ``scripts/unittest_summary.sh`` under
``validate-formulae.yml``, so the daily scheduled run exercises this
suite even on doc-only PRs the dorny paths filter skips.
"""

import re
import unittest

from lib_wiring_doc_drift import invocation_lines, read_wiring_state, reflow_safe

# The wiring act: a step in alert-canary.yml must invoke the tested
# mode. The non-comment filter, the doc-wording pins and the
# wiring-state read come from lib_wiring_doc_drift, shared with the
# patrol-liveness, weekly-stale, PR-filter-parity and canary-watch
# suites (the byte-identical copies the jscpd ratchet, baseline 0,
# rejects).
_STUCK_MODE_RE = re.compile(r"stuck-queued-count\b")

# Both pending pins, anchored to the stuck-queued mode's own subject
# on both sides of the wiring flip (#892, the #884 class).
SLO_PENDING_RE = reflow_safe(
    "The mode is not yet invoked by any workflow**: the canary step"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "The mode is not yet invoked by any workflow**: the canary step"
)

# The pre-wiring grep diagnostic in the SLO entry, whose truth the
# unwired branch holds and whose falsity the wired branch catches (a
# reader told to grep and find only the test suite, on a tree where
# the step invokes the mode, is misled exactly as far as the pending
# wording misleads).
SLO_GREP_RE = reflow_safe(
    "grep a canary run's log for `stuck-queued-count` and you will "
    "find only the test suite"
)

# The by-hand backstop command the runbook teaches for the unwired
# state; once the canary step lands, the runbook's paragraph must be
# rewritten in the same PR (the command stays a valid manual check,
# but the paragraph's framing as the only coverage goes).
RUNBOOK_BACKSTOP_RE = reflow_safe(
    "until then this paragraph and the by-hand count are the coverage"
)

# The regression suite both docs must keep naming, so an operator
# triaging a stuck-queued alarm (or reading the pending entry) can
# find the mode's guarantees in one hop.
REGRESSION_SUITE = "test_startup_failure_patrol.stuck.sh"


class StuckQueuedWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_STUCK_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the
        # mode on an executed line, or it does not. A rename of the
        # mode (stuck-queued-count) must trip here rather than
        # silently flipping every other case to the "wired" branch
        # through a failed regex. A rename must update this file in
        # the same PR.
        if not self.wired:
            self.assertEqual(
                invocation_lines(self.canary_text, _STUCK_MODE_RE),
                [],
                "alert-canary.yml appears to reference stuck-queued-count "
                "only in comments; if the mode was renamed, update the "
                "regex in scripts/test_stuck_queued_wiring_doc_drift.py "
                "in the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes stuck-queued-count but "
                "docs/slo.md still says the mode is not yet invoked "
                "by any workflow; update the run-that-never-starts "
                "entry to the live-coverage wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's run-that-never-starts entry does not "
                "state that the mode is not yet invoked by any "
                "workflow, while alert-canary.yml invokes no "
                "stuck-queued-count mode; the script mode's contract "
                "is being documented as live coverage",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes stuck-queued-count but the "
                "runbook still says the mode is not yet invoked by "
                "any workflow; update the run-that-never-starts "
                "paragraph in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's run-that-never-starts paragraph "
                "does not state that the mode is not yet invoked by "
                "any workflow, while alert-canary.yml invokes no "
                "stuck-queued-count mode; the paragraph is teaching "
                "live coverage that does not exist",
            )

    def test_slo_grep_diagnostic_matches_wiring_state(self):
        # The entry's own diagnostic for the unwired state ("grep for
        # stuck-queued-count and you will find only the test suite")
        # is a factual claim about the repository. While the mode is
        # unwired it must hold; once the step lands it is false as
        # written and must be rewritten in the same change (the same
        # guard the audit-summary and canary-summary entries hold for
        # their grep diagnostics).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_GREP_RE,
                "alert-canary.yml invokes stuck-queued-count but "
                "docs/slo.md still tells the reader a grep for "
                "stuck-queued-count finds only the test suite; the "
                "diagnostic is false as written once the step lands",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_GREP_RE,
                "docs/slo.md's run-that-never-starts entry no longer "
                "carries its grep-for-the-mode diagnostic while the "
                "workflow invokes no stuck-queued-count mode; the "
                "entry's verification path for the unwired state was "
                "dropped",
            )

    def test_runbook_backstop_framing_matches_wiring_state(self):
        # The runbook's by-hand backstop ("until then this paragraph
        # and the by-hand count are the coverage") is the unwired
        # state's framing. Once the canary step lands it is stale as
        # written and must be rewritten in the same change.
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_BACKSTOP_RE,
                "alert-canary.yml invokes stuck-queued-count but the "
                "runbook still frames the by-hand count as the only "
                "coverage; update the paragraph's framing in the "
                "wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_BACKSTOP_RE,
                "the runbook's run-that-never-starts paragraph no "
                "longer frames the by-hand count as the coverage "
                "while alert-canary.yml invokes no stuck-queued-count "
                "mode; the paragraph lost its unwired-state framing",
            )

    def test_docs_name_the_regression_suite(self):
        # Both docs must keep pointing at the suite that pins the
        # mode's behavior, so an operator triaging a stuck-queued
        # alarm can find the tested half's guarantees in one hop.
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    REGRESSION_SUITE,
                    text,
                    f"{name} no longer names "
                    f"scripts/{REGRESSION_SUITE}; the "
                    "run-that-never-starts coverage claim must keep "
                    "the suite reference",
                )


if __name__ == "__main__":
    unittest.main()
