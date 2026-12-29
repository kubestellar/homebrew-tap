#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's stuck-action claim
to ``alert-canary.yml``'s actual binding state (the console #25766
record-contract class, this repository's 6th sibling instance; the
siblings: console #25766, docs #7932, console-kb #4197,
kubestellar-mcp #1595, console-marketplace #1335).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the ``stuck_action`` leg - what the stuck arm DID about its window
(``none`` for a measured clean window, ``comment``/``issue`` when it
commented on or filed the stuck tracker), defaulting to the literal
``unknown``, never ``none``. The run-wide ``CANARY_ACTION`` cannot
carry this: no workflow expression derives it from the stuck step's
filing branches, so a stuck run that comments on its tracker records
``action:"unknown"`` today, one second after doing it.

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh`` (case 16).
This suite holds the WORKFLOW half to its recorded state, the #25697
recorded-broken-state convention ``test_canary_summary_legs_wiring_doc_drift``
established: the stuck step must write ``stuck_action=`` to
``$GITHUB_OUTPUT`` on every non-error exit path (ahead of the exit it
precedes), and the summary step's ``env:`` map must bind
``STUCK_ACTION`` from that output. While that wiring is absent, the
constant below records the absent state and the docs must describe the
leg as record-side only; the lane that lands the workflow half MUST
flip the constant in the same change. A constant that disagrees with
the tree fails here in both directions, so the recorded state cannot
silently rot.

The doc pins hold the two docs (``docs/slo.md``'s Alert-canary health
entry and the failure runbook's canary section) to the same state:
the record carries the leg the moment the script half lands, so the
docs' how-to-read paragraphs must not claim the workflow binds it
before it does - and must not keep the pending wording after it does.
Both pins are anchored to this entry's own subject on both sides of
the flip (#892, the #884 class: an un-anchored assertNotRegex over the
whole document would trip a sibling entry's correct pending clause).
"""

import re
import unittest

from lib_alert_canary_step import step_body

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path = __import__("pathlib").Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = slo_pages()

# The recorded wiring state (#25697 convention): True since the
# workflow half landed (the #1019 remainder, issue #1038) - the stuck step
# writes stuck_action= to $GITHUB_OUTPUT on every non-error exit
# path and the summary step's env binds STUCK_ACTION from it. If
# the writes or the binding are ever lost or a vocabulary member
# renamed, this constant disagrees with the tree and fails here in
# both directions.
STUCK_ACTION_WIRED = True

_STUCK_STEP_NAME = "- name: Check for stuck queued runs"

# The stuck step's action write: the write-ahead shape has two
# landed forms. Before issue #1084's workflow half, the step wrote
# the literal per-branch values inline (echo "stuck_action=comment"
# / =issue before each gh filing call); since the re-point onto the
# tested file-alarm mode, the step derives the leg from the mode's
# own action= output line and writes it after the filing (the
# write-ahead rule for the filing itself is now the mode's internal,
# tested contract, pinned by
# scripts/test_workflow_failure_notify_file_alarm.sh case 5). Both
# the measured-clean literal (stuck_action=none before exit 0) and
# the alarm-branch derived write count as the leg's write. While
# unwired, no such line may exist in the step (a write the summary
# step does not bind would be a dead hand-off in the other
# direction).
_STUCK_ACTION_WRITE_RE = re.compile(
    r'echo "stuck_action=(none|issue|comment|\$ALARM_ACTION)"'
    r' >> "\$GITHUB_OUTPUT"'
)

# The alarm branch's derivation of the leg from the file-alarm mode's
# output: the step strips the mode's action= line into ALARM_ACTION
# before writing it, so a mode that stopped emitting the line writes
# an empty leg (caught by the summary step's fail-fast vocabulary
# guard) rather than a silently stale one.
_STUCK_ACTION_DERIVATION_RE = re.compile(
    r"s/\^action=//p"
)

# The summary step's env binding for the leg.
_SUMMARY_STUCK_ACTION_BIND_RE = re.compile(
    r"^ {10}STUCK_ACTION:\s*\$\{\{", re.M
)

# The docs' pending wording, anchored to this entry's own subject:
# the leg name itself, so a sibling entry's pending clause cannot
# satisfy this pin.
_SLO_PENDING_RE = re.compile(
    r"The `stuck_action` leg is record-side only: the summary step does\s+not yet bind it",
    re.IGNORECASE,
)
_RUNBOOK_PENDING_RE = re.compile(
    r"The `stuck_action` leg is\s+record-side only for now: the summary step does not yet bind it",
    re.IGNORECASE,
)


class CanarySummaryStuckActionWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.stuck_step = step_body(cls.canary_text, _STUCK_STEP_NAME)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the stuck step writes the action leg
        # and the summary step binds it, or neither does. A rename of
        # the step or the leg must trip here rather than silently
        # flipping every other case to the "wired" branch.
        writes = _STUCK_ACTION_WRITE_RE.findall(self.stuck_step)
        binds = _SUMMARY_STUCK_ACTION_BIND_RE.findall(self.canary_text)
        wired = bool(writes) and bool(binds)
        if STUCK_ACTION_WIRED:
            self.assertTrue(
                wired,
                "STUCK_ACTION_WIRED is True but the stuck step writes "
                f"{writes!r} action lines and the summary step binds "
                f"{binds!r}; either the writes/binding were lost "
                "(restore them) or the constant was flipped on a head "
                "that still lacks them (restore the constant)",
            )
        else:
            self.assertFalse(
                wired,
                "the stuck step and/or the summary step carry the "
                f"STUCK_ACTION wiring (writes {writes!r}, binds "
                f"{binds!r}) but STUCK_ACTION_WIRED is still False; "
                "flip the constant in the same change that landed the "
                "wiring",
            )

    def test_unwired_step_has_no_dead_action_write(self):
        # The inverse honesty arm: while the summary step does not
        # bind STUCK_ACTION, the stuck step must not write it either -
        # a write nothing reads is a dead hand-off in the other
        # direction (the #972 PATROL_LIVENESS shape before #978 read
        # it). Both must land together or neither.
        if STUCK_ACTION_WIRED:
            self.skipTest("the leg is wired; the write is required")
        writes = _STUCK_ACTION_WRITE_RE.findall(self.stuck_step)
        self.assertEqual(
            writes,
            [],
            "the stuck step writes stuck_action to $GITHUB_OUTPUT but "
            "the summary step does not bind STUCK_ACTION: a write "
            "nothing reads is a dead hand-off (land the binding in the "
            "same change, or drop the write)",
        )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if STUCK_ACTION_WIRED:
            self.assertNotRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds STUCK_ACTION but docs/slo.md "
                "still describes the stuck_action leg as unbound; "
                "update the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _SLO_PENDING_RE,
                "the summary step binds none of the stuck_action leg "
                "but docs/slo.md's Alert-canary health entry does not "
                "state that; the leg is being documented as "
                "workflow-bound while only the script half is landed",
            )

    def test_runbook_matches_wiring_state(self):
        if STUCK_ACTION_WIRED:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds STUCK_ACTION but the runbook "
                "still describes the stuck_action leg as unbound; "
                "update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_PENDING_RE,
                "the summary step binds none of the stuck_action leg "
                "but the runbook's canary section does not state that; "
                "the leg is being taught as workflow-bound while only "
                "the script half is landed",
            )

    def test_stuck_step_exists(self):
        # The slicer's target: a rename of the stuck step must trip
        # here with rename guidance, not silently empty every other
        # case's subject.
        self.assertNotEqual(
            self.stuck_step,
            "",
            "alert-canary.yml no longer carries the 'Check for stuck "
            "queued runs' step; if the step was renamed, update "
            "_STUCK_STEP_NAME in "
            "scripts/test_canary_summary_stuck_action_wiring_doc_drift.py "
            "in the same PR",
        )

    def test_alarm_action_comes_from_the_file_alarm_mode(self):
        # Issue #1084's workflow half: the alarm branch's filing
        # decision is delegated to the tested file-alarm mode, and the
        # leg the record carries must be derived from the mode's own
        # action= output line rather than a hand-copied per-branch
        # literal - the #1082 class fired exactly there (a branch the
        # hand-copy forgot to write read unknown forever). The
        # derivation is pinned in the same direction: the strip of the
        # mode's action= line must sit between the mode invocation and
        # the stuck_action write.
        if not STUCK_ACTION_WIRED:
            self.skipTest("the leg is unwired; the derivation is vacuous")
        text = self.stuck_step
        self.assertRegex(
            text,
            _STUCK_ACTION_DERIVATION_RE,
            "the stuck step's alarm branch no longer derives its "
            "action leg from the file-alarm mode's action= output "
            "line; a hand-copied per-branch literal re-opens the "
            "#1082 write-coverage class the mode exists to close",
        )


if __name__ == "__main__":
    unittest.main()
