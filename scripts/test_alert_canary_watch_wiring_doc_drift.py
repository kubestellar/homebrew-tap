#!/usr/bin/env python3
r"""Drift tests pinning the canary-watch coverage claim to
``scheduled-workflow-failure-issue.yml``'s actual watch list.

The alert canary (``alert-canary.yml``, daily) is the watchdog of the
whole alerting layer, but its own **red runs** had no observer: the
canary cannot watch itself (self-listing in ``workflow_run.workflows``
re-triggers on every completion of the watching workflow, the loop
#708/#709 ruled out), and the alert workflow's watch list did not name
it either - the reverse direction was simply never wired (#926). The
canary's dead-query mode (``canary-run-count`` exit 1 on a failed
``gh api`` call, before any issue is considered) is a red run with no
issue filed anywhere, so nothing anywhere records it.

The fix #926 specs is one list entry: ``Alert Workflow Canary`` joins
``scheduled-workflow-failure-issue.yml``'s
``on.workflow_run.workflows:`` list. That edit lives under
``.github/workflows/``, so it needs a workflows-capable lane; this
suite is the record half that lane's PR must satisfy, the same
two-half shape the patrol-liveness (#837/#872), weekly-liveness
(#877) and PR-filter-parity (#866) entries took.

Both directions are pinned:

- while the watch list lacks the canary, the runbook's dead-query
  paragraph must keep its accurate ``no workflow-failure issue``
  wording anchored to the red canary run it describes, and the SLO
  doc's alert-watch paragraph must state the gap rather than claim
  coverage (a present-tense coverage claim with no list entry is the
  exact drift this family catches);
- once the list entry lands, the runbook's pending wording must flip
  to the wired statement (a red canary run files
  ``Workflow failure: Alert Workflow Canary`` through the same
  pipeline) and the SLO doc's gap clause must be replaced by the
  watched name, in the same PR as the list entry.

Detection is deliberately on the wiring act - a non-comment line of
the alert-issue workflow naming the canary - not on step names or
prose mentions, so any future wiring shape that lists the canary
flips the state. The non-comment filter, the whitespace-flexible
wording pins and this family's shared state read live in
``scripts/lib_wiring_doc_drift.py``; this suite uses its
``read_watch_list_state`` reader (the fourth family member's
watch-list variant, which reads the alert-issue workflow instead of
the canary) rather than the mode-invocation ``read_wiring_state``
the three older siblings key on.

Discovery is the family's standard shape: ``unittest``-only, no
third-party imports, found by ``unittest_summary.sh``'s ``test_*.py``
glob from ``validate-formulae.yml``'s daily scheduled run - which is
what keeps a doc-only PR that skips the paths filter honest.
"""

import re
import unittest

from lib_wiring_doc_drift import read_watch_list_state, reflow_safe

# The wiring act: the alert-issue workflow's workflow_run list naming
# the canary. Matching the workflow's ``name:`` value on a non-comment
# line finds the ``- "Alert Workflow Canary"`` list entry (and would
# find any equivalent executed mention); the header comment's prose
# about the canary does not count, the same rule the mode-invocation
# suites apply.
_ALERT_CANARY_WATCH_RE = re.compile(r"Alert Workflow Canary")

# Both pending pins are anchored to this entry's own subject on BOTH
# sides of the wiring flip (#892, the #884 class): docs/slo.md and the
# runbook carry several near-identical "not yet invoked/wired" clauses
# whose own steps stay genuinely unwired (CANARY_SUMMARY,
# weekly-stale, patrol-liveness), and an un-anchored wired-branch
# assertNotRegex scans the whole document, so the day this entry
# flips a sibling entry's correct pending clause fails the suite on a
# doc that is right. Each pin pairs the clause with the canary's red
# run, the subject this entry is about.
RUNBOOK_PENDING_RE = reflow_safe(
    "A **red `Alert Workflow Canary` run** (no workflow-failure issue)"
)
SLO_PENDING_RE = reflow_safe(
    "the canary's own red runs are watched by nothing"
)

# The post-wiring claims, whose absence once the list entry lands is
# the exact drift the wired branch catches.
RUNBOOK_WIRED_RE = reflow_safe(
    "a red `Alert Workflow Canary` run now files"
)
SLO_WIRED_RE = reflow_safe(
    "`Alert Workflow Canary`'s red runs are watched by the same"
)


class AlertCanaryWatchWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_watch_list_state(_ALERT_CANARY_WATCH_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.alert_issue_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either the alert-issue workflow lists
        # the canary on a non-comment line, or it does not. This
        # assertion exists so a rename of the canary workflow (its
        # ``name:`` value) trips here rather than silently flipping
        # every other case to the "unwired" branch through a failed
        # regex. A rename must update this file in the same PR.
        if not self.wired:
            # While unwired, the canary's name may still appear in the
            # alert-issue workflow's comments (citing #926's spec) -
            # that is not the wiring act. Only an executed/list line
            # counts, which is what read_watch_list_state keyed on.
            self.assertIn(
                "workflow_run",
                self.alert_issue_text,
                "scheduled-workflow-failure-issue.yml no longer carries a"
                " workflow_run trigger - the watch-list regex this suite"
                " branches on cannot anchor; update"
                " scripts/test_alert_canary_watch_wiring_doc_drift.py in"
                " the same PR",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the watch list names Alert Workflow Canary but the"
                " runbook still says a red canary run files"
                " no workflow-failure issue - flip the dead-query"
                " paragraph to the wired statement in the same PR as"
                " the list entry (#926)",
            )
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_WIRED_RE,
                "the watch list names Alert Workflow Canary but the"
                " runbook's dead-query paragraph does not state the"
                " wired behavior - a red canary run now files"
                " Workflow failure: Alert Workflow Canary (#926)",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the watch list does not name Alert Workflow Canary and"
                " the runbook's dead-query paragraph no longer carries"
                " its accurate no-issue wording for a red canary run -"
                " either the wording drifted (restore it) or the list"
                " entry landed without its doc flip (#926)",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the watch list names Alert Workflow Canary but the"
                " SLO doc still states the canary's red runs are"
                " watched by nothing - replace the gap clause with the"
                " watched name in the same PR as the list entry (#926)",
            )
            self.assertRegex(
                self.slo_text,
                SLO_WIRED_RE,
                "the watch list names Alert Workflow Canary but the"
                " SLO doc's alert-watch paragraph does not say so -"
                " invariant 3 of the invariants suite also fails until"
                " the name appears in docs/slo.md (#926)",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "the watch list does not name Alert Workflow Canary and"
                " the SLO doc no longer states that gap - either the"
                " clause drifted (restore it) or the list entry landed"
                " without its doc flip (#926)",
            )

    def test_slo_pending_clause_names_the_reason(self):
        # The pending clause must carry the why (the #708 self-watch
        # loop), not just the gap: a reader meeting the clause in a
        # year needs to know the omission is structural, not an
        # oversight, and that the reverse direction (the alert
        # workflow watching the canary) is the loop-free fix.
        self.assertRegex(
            self.slo_text,
            reflow_safe("cannot safely watch itself"),
            "the SLO doc's canary gap clause should keep the #708"
            " self-watch-loop reason next to the gap statement so the"
            " omission reads as structural (#926)",
        )


if __name__ == "__main__":
    unittest.main()
