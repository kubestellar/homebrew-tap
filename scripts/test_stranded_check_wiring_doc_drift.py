#!/usr/bin/env python3
r"""Drift tests pinning the stranded-check coverage claim to
``alert-canary.yml``'s actual wiring state.

The stranded-check class (the detection half of #1158, folded into
tracker #1147): a cancelled ``pull_request_target`` run that is the
newest run of its (workflow, head-branch) pair on an open PR strands
the PR-gating check that run would have produced, and no conclusion-
or age-based detector can see it. The script half - the
``stranded-check-count`` mode of ``scripts/startup_failure_patrol.sh``
plus its nineteen-case suite section - landed while the workflow step
that would invoke it (a ``Check for stranded checks`` step of
``alert-canary.yml``) cannot be pushed by this repository's
non-workflows lanes, so it is parked for a workflows-capable lane or
a maintainer.

This is the #1136 shape's mirror: there the script half landed and
the wiring spec's issue was closed by a squash-carried keyword,
orphaning the pending wording; here the spec lives in the folded
tracker and this suite carries the invariant the tracker holds -
while the canary lacks a step invoking ``stranded-check-count``,
both docs must keep their accurate "parked / not yet wired" wording
and keep naming the by-hand backstop, so an operator can still run
the check the step would automate; once a step that invokes the mode
lands, the pending wording must be removed and both docs must state
the wired behavior, in the same PR as the step.

Both directions are pinned, the same shape every wiring-state suite
in this family takes. Detection is deliberately on the wiring act
the step must perform - invoking ``stranded-check-count`` on an
executed line of ``alert-canary.yml`` - not on step names or env-var
names, so a wiring PR that renames the step or binds
``STRANDED_CHECK_WINDOW_HOURS`` differently still flips the state as
long as it calls the tested mode. The non-comment line filter, the
whitespace-flexible wording pins and the wiring-state read live in
``scripts/lib_wiring_doc_drift.py``, shared with the patrol-liveness,
weekly-stale, PR-filter-parity, watch-list and canary-liveness
suites; this suite uses the canary-side ``read_wiring_state`` reader
(the wiring host is the alert canary, where the stuck-queued and
event-caller legs live).

Only the standard library is imported. Discovery is the shared one
the repo's daily job already performs (``scripts/unittest_summary.sh``
globs ``test_*.py`` for ``validate-formulae.yml``), so the scheduled
run executes this suite on doc-only PRs the dorny path filter skips.
"""

import re
import unittest

from lib_wiring_doc_drift import read_wiring_state, reflow_safe

# The wiring act: a non-comment line of alert-canary.yml invoking the
# tested count mode. Matching the mode name as a word inside the
# workflow text finds it wherever the step carries it (a run: block);
# a comment mention is NOT enough, per invocation_lines'
# comment-does-not-wire rule.
_STRANDED_MODE_RE = re.compile(r"stranded-check-count")

# Both pending pins are anchored to this entry's own subject on BOTH
# sides of the wiring flip (#892, the #884 class): docs/slo.md and
# the runbook carry several near-identical "not yet wired/parked"
# clauses whose own steps stay genuinely unwired, and an un-anchored
# wired-branch assertNotRegex scans the whole document, so the day
# this entry flips a sibling entry's correct pending clause fails the
# suite on a doc that is right. Each pin pairs the clause with this
# entry's own subject: the stranded-check mode the canary step must
# invoke.
SLO_PENDING_RE = reflow_safe(
    "The workflow half is parked for a workflows-capable lane or a"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "The workflow half is parked for a"
)

# The post-wiring claims, whose absence once the step lands is the
# exact drift the wired branch catches. The wiring PR must replace
# the pending clause with the wired statement naming the host step.
SLO_WIRED_RE = reflow_safe("Check for stranded checks")
RUNBOOK_WIRED_RE = reflow_safe("Check for stranded checks")

# The by-hand backstop both docs must keep naming while the step is
# unwired: it is the only runnable form of the check the step would
# automate, and the pending clause without it teaches a reader
# nothing actionable. The command is pinned on its mode invocation,
# not its full env prefix, so a re-flowed command block still passes.
BY_HAND_RE = reflow_safe("stranded-check-count")


class StrandedCheckWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_STRANDED_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either the canary invokes the mode on
        # an executed line, or it does not. This assertion exists so
        # a rename of the mode (renaming stranded-check-count) trips
        # here rather than silently flipping every other case to the
        # "wired" branch through a failed regex. A rename must update
        # this file in the same PR.
        if not self.wired:
            self.assertIn(
                "startup_failure_patrol.sh",
                self.canary_text,
                "alert-canary.yml appears to no longer invoke its"
                " own patrol script; if the mode was renamed,"
                " update the regex in"
                " scripts/test_stranded_check_wiring_doc_drift.py"
                " in the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes stranded-check-count but"
                " docs/slo.md still says the workflow half is"
                " parked; flip the stranded-check entry to the"
                " wired wording in the same PR as the step",
            )
            self.assertRegex(
                self.slo_text,
                SLO_WIRED_RE,
                "alert-canary.yml invokes stranded-check-count but"
                " docs/slo.md's stranded-check entry does not name"
                " the wired host step; the entry must state where"
                " the check now runs",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's stranded-check entry does not state"
                " that the workflow half is parked, while"
                " alert-canary.yml invokes no stranded-check mode;"
                " the mode's contract is being documented as live"
                " coverage while nothing runs it (the exact drift"
                " that orphaned the #1136 spec)",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes stranded-check-count but"
                " the runbook still says the workflow half is"
                " parked; flip the stranded-check section to the"
                " wired statement in the same PR as the step",
            )
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_WIRED_RE,
                "alert-canary.yml invokes stranded-check-count but"
                " the runbook's stranded-check section does not"
                " name the wired host step; the section must state"
                " where the check now runs",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's stranded-check section does"
                " not state that the workflow half is parked, while"
                " alert-canary.yml calls no stranded-check mode;"
                " the section is teaching coverage that does not"
                " run (the exact drift that orphaned the #1136"
                " spec)",
            )

    def test_by_hand_backstop_named_while_unwired(self):
        # The pending wording without the by-hand command teaches a
        # reader nothing actionable: the command is the only runnable
        # form of the check until the step lands.
        if not self.wired:
            self.assertRegex(
                self.slo_text,
                BY_HAND_RE,
                "docs/slo.md's stranded-check entry says the"
                " workflow half is parked but does not name the"
                " by-hand backstop command; an operator reading the"
                " entry between runs has nothing to run",
            )
            self.assertRegex(
                self.runbook_text,
                BY_HAND_RE,
                "the failure runbook's stranded-check section says"
                " the workflow half is parked but does not name the"
                " by-hand backstop command; an operator reading the"
                " section between runs has nothing to run",
            )


if __name__ == "__main__":
    unittest.main()
