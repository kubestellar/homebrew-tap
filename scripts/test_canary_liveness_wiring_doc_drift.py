#!/usr/bin/env python3
r"""Drift tests pinning the canary-liveness coverage claim to
``startup-failure-patrol.yml``'s actual wiring state.

PR #1137 (merged as ``d103e10``, 2026-12-19 13:28Z) landed the tested
script half of #1136 - the ``canary-liveness-count`` /
``canary-liveness-body`` modes of ``scripts/workflow_failure_notify.sh``
plus their 36-case suite - while the workflow step that would invoke
them (``Check alert canary ran in last 24h`` in
``startup-failure-patrol.yml``) landed nowhere: not on main, not on
any remote branch. The repository's squash setting
(``squash_merge_commit_message=COMMIT_MESSAGES``) concatenated commit
``f6b7835``'s ``Closes #1136`` footer into the merge commit, so GitHub
closed the issue that carried the step's exact-replacement spec at
13:30:46Z, one minute after the merge. The modes are now invoked by
nothing: the gap they were built to close (a canary that stops
triggering entirely takes all nine of its detector windows quiet at
once - alert-liveness, alert-failure, patrol-liveness, weekly-stale,
stuck-queued, event-caller, stranded-check, stuck-inprogress and
cancelled-failure, the same enumeration the canary-liveness-body alarm
carries) is detectable only by the by-hand form both docs document.

This is the same reading that costs the most during a recurrence:
``docs/slo.md`` says the wiring host is "a ``Check alert canary ran in
last 24h`` step in ``startup-failure-patrol.yml``", the runbook
teaches the same host, and both honestly carry the pending wording -
but nothing holds that wording to the workflow's actual state, and the
spec no longer lives on any open tracker. The #872/#837 precedent
this repository's own dedupe checklist cites (script-half PR says
``Refs``, the wiring half lands later under its own PR) had the issue
open the whole time; #1136's close broke that pattern, so these tests
carry the invariant the open issue used to carry.

Both directions are pinned, the same shape every wiring-state suite
in this family takes:

- while the patrol lacks a step invoking ``canary-liveness-count``,
  both docs must keep their accurate "not yet wired / unwired"
  wording anchored to this entry's own subject (the
  ``canary-liveness`` modes), and must keep naming the by-hand
  backstop so an operator can still run the check the step would run;
- once a step that invokes ``canary-liveness-count`` exists in
  ``startup-failure-patrol.yml``, the not-yet wording must be removed
  and both docs must state the wired behavior, in the same PR as the
  step.

Detection is deliberately on the wiring act the step must perform,
invoking ``canary-liveness-count``, not on step names or env-var
names, so a wiring PR that renames the step or binds ``CANARY_FILE``
differently still flips the state as long as it calls the tested mode.
The non-comment line filter, the whitespace-flexible wording pins and
the wiring-state read live in ``scripts/lib_wiring_doc_drift.py``,
shared with the patrol-liveness, weekly-stale, PR-filter-parity and
watch-list suites; this suite uses its ``read_patrol_wiring_state``
reader (the fifth family member, whose wiring host is the patrol
rather than the canary) rather than the canary-side
``read_wiring_state`` the three older siblings key on.

Standard-library ``unittest`` only, no third-party imports;
``validate-formulae.yml`` discovers the file through
``scripts/unittest_summary.sh``'s ``test_*.py`` glob, and the daily
scheduled run exercises it even on doc-only PRs the paths filter
skips.
"""

import re
import unittest

from lib_wiring_doc_drift import read_patrol_wiring_state, reflow_safe

# The wiring act: a non-comment line of startup-failure-patrol.yml
# invoking the tested count mode. Matching the mode name as a word
# inside the workflow text finds it wherever the step carries it (a
# run: block); a comment mention is NOT enough, per
# invocation_lines' comment-does-not-wire rule.
_CANARY_LIVENESS_MODE_RE = re.compile(r"canary-liveness-count")

# Both pending pins are anchored to this entry's own subject on BOTH
# sides of the wiring flip (#892, the #884 class): docs/slo.md and the
# runbook carry several near-identical "not yet invoked/wired"
# clauses whose own steps stay genuinely unwired (CANARY_SUMMARY,
# weekly-stale, the #1128 item-2 entry), and an un-anchored
# wired-branch assertNotRegex scans the whole document, so the day
# this entry flips a sibling entry's correct pending clause fails the
# suite on a doc that is right. Each pin pairs the clause with this
# entry's own subject: the canary-liveness modes the patrol step must
# invoke.
SLO_PENDING_RE = reflow_safe(
    "The workflow half is unwired (this repository's lanes cannot push"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "The workflow half is not yet wired** (this repository's lanes cannot push"
)

# The post-wiring claims, whose absence once the step lands is the
# exact drift the wired branch catches. The wiring PR must replace the
# pending clause with the wired statement naming the host step.
SLO_WIRED_RE = reflow_safe(
    "step in `startup-failure-patrol.yml`"
)
RUNBOOK_WIRED_RE = reflow_safe(
    "Check alert canary ran in last 24h"
)

# The by-hand backstop both docs must keep naming while the step is
# unwired: it is the only runnable form of the check the step would
# automate, and the pending clause without it teaches a reader
# nothing actionable. The command is pinned on its mode invocation,
# not its full env prefix, so a re-flowed command block still passes.
BY_HAND_RE = reflow_safe("canary-liveness-count`")


class CanaryLivenessWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_patrol_wiring_state(_CANARY_LIVENESS_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.patrol_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either the patrol invokes the mode on
        # an executed line, or it does not. This assertion exists so
        # a rename of the mode (renaming canary-liveness-count)
        # trips here rather than silently flipping every other case
        # to the "wired" branch through a failed regex. A rename must
        # update this file in the same PR.
        if not self.wired:
            self.assertIn(
                "startup_failure_patrol.sh",
                self.patrol_text,
                "startup-failure-patrol.yml appears to no longer invoke"
                " its own patrol script; if the mode was renamed,"
                " update the regex in"
                " scripts/test_canary_liveness_wiring_doc_drift.py in"
                " the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "startup-failure-patrol.yml invokes"
                " canary-liveness-count but docs/slo.md still says"
                " the workflow half is unwired; flip the"
                " canary-liveness entry to the live-coverage wording"
                " in the same PR as the step",
            )
            self.assertRegex(
                self.slo_text,
                SLO_WIRED_RE,
                "startup-failure-patrol.yml invokes"
                " canary-liveness-count but docs/slo.md's"
                " canary-liveness entry does not name the wired host"
                " step; the entry must state where the check now"
                " runs",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's canary-liveness entry does not state"
                " that the workflow half is unwired, while"
                " startup-failure-patrol.yml invokes no"
                " canary-liveness mode; the modes' contract is being"
                " documented as live coverage (the exact drift that"
                " orphaned the #1136 spec)",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "startup-failure-patrol.yml invokes"
                " canary-liveness-count but the runbook still says"
                " the workflow half is not yet wired; flip the"
                " canary section to the wired statement in the same"
                " PR as the step",
            )
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_WIRED_RE,
                "startup-failure-patrol.yml invokes"
                " canary-liveness-count but the runbook's canary"
                " section does not name the wired host step; the"
                " section must state where the check now runs",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's canary section does not state"
                " that the workflow half is not yet wired, while"
                " startup-failure-patrol.yml calls no"
                " canary-liveness mode; the section is teaching"
                " coverage that does not run (the exact drift that"
                " orphaned the #1136 spec)",
            )

    def test_by_hand_backstop_named_while_unwired(self):
        # While the step is unwired, both docs must keep the by-hand
        # command the #1136 record named as the between-schedules
        # backstop: it is the only runnable form of the check, and a
        # pending clause without it leaves an on-call reader with a
        # gap statement and no action. Once wired, this test holds no
        # opinion (the by-hand form may stay or go).
        if self.wired:
            self.skipTest("canary-liveness step is wired; backstop wording free")
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertRegex(
                    text,
                    BY_HAND_RE,
                    f"{name} states the canary-liveness workflow half"
                    " is unwired but no longer names the by-hand"
                    " canary-liveness-count command; an on-call reader"
                    " is left with no runnable form of the check",
                )

    def test_docs_name_the_tracker(self):
        # Both docs must keep pointing at #1136 while the step is
        # unwired, in either state, so a reader who needs the step's
        # spec has the tracker. #1136 is closed (the squash-carried
        # keyword closed it one minute after the script-half merge),
        # but its body remains the only home of the exact step
        # replacement text; the wiring PR must flip this pin to the
        # new tracker if one is filed for it.
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    "issues/1136",
                    text,
                    f"{name} no longer links #1136; the closed issue's"
                    " body carries the canary-liveness step's exact"
                    " replacement text while no open tracker does",
                )


if __name__ == "__main__":
    unittest.main()
