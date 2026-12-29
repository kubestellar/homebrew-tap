#!/usr/bin/env python3
r"""Drift tests pinning the CANARY_SUMMARY record's four-window claim
to ``alert-canary.yml``'s actual binding state (issue #978, the console
25736 record-contract class).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode gained
the legs for the canary's three other detector windows - ``patrol_liveness``
(the env the workflow's summary step has bound since #972; before #978
the mode never read it, a dead hand-off), the weekly tallies
(``weekly_fresh``/``weekly_stale``/``weekly_error``) and the stuck legs
(``stuck_status``/``stuck_run_count``, the console #25737 shape) - each
defaulting to the literal ``unknown``, never a clean-looking value, so
an absent measurement cannot read as a measured clean window.

The script half is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh``. This suite
holds the WORKFLOW half to its recorded state, the #25697
recorded-broken-state convention the console sibling's
``SUMMARY_STEP_BINDS_STUCK_LEGS`` pin established: the summary step's
``env:`` map must bind the new legs (``WEEKLY_*`` from a ``weekly`` step
id, ``STUCK_*`` from a ``stuck`` step id, ``PATROL_LIVENESS`` already
bound), and the weekly and stuck steps must write the outputs the
bindings read. While that wiring is absent, the constant below records
the absent state and the docs must describe the legs as record-side
only; the lane that lands the workflow half MUST flip the constant in
the same change. A constant that disagrees with the tree fails here in
both directions, so the recorded state cannot silently rot.

One wiring fact this family also holds (the reviewer's finding on
PR #979): the stuck step's dead-query arm must write the
``query_error`` legs to ``$GITHUB_OUTPUT`` **before** its exit 1.
Under the step's default ``bash -e`` a plain ``COUNT=$(mode)``
capture propagates the mode's fatal exit and kills the step before any
output write, so the record reads ``stuck_status: unknown`` for the
dead-query state ``docs/slo.md``'s Alert-canary entry and the failure
runbook's canary section both teach triagers to read as
``query_error`` - a documented value the wiring could never produce.
The docs' claim and the workflow's behavior are pinned to agree.

The doc pins hold the two docs (``docs/slo.md``'s Alert-canary health
entry and the failure runbook's canary section) to the same state: the
record carries the legs the moment the script half lands, so the docs'
how-to-read paragraphs (which the wired state will describe per-window)
must not claim the workflow binds them before it does - and must not
keep the pending wording after it does. Both pins are anchored to this
entry's own subject (the four-window record) on both sides of the flip
(#892, the #884 class: an un-anchored assertNotRegex over the whole
document would trip a sibling entry's correct pending clause).
"""

import re
import unittest
from pathlib import Path

from lib_alert_canary_step import step_body

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = slo_pages()

# The recorded wiring state (#25697 convention): True since the
# workflow half landed - the summary step's env binds all six legs
# (WEEKLY_* from the weekly step's $GITHUB_OUTPUT tally, STUCK_* from
# the stuck step's outputs capture, PATROL_LIVENESS from the
# patrol-liveness step's outcome). If the bindings are ever lost or a
# leg renamed, this constant disagrees with the tree and the suite
# fails here in both directions.
SUMMARY_STEP_BINDS_ALL_LEGS = True

# The env legs the summary step must bind once the workflow half lands.
_LEG_BIND_RES = [
    re.compile(r"^ {10}WEEKLY_(FRESH|STALE|ERROR):\s*\$\{\{"),
    re.compile(r"^ {10}STUCK_(STATUS|RUN_COUNT):\s*\$\{\{"),
    re.compile(r"^ {10}PATROL_LIVENESS:\s*\$\{\{"),
]
_LEG_BIND_COUNT = 6  # 3 weekly + 2 stuck + 1 patrol

# The stuck step's name for the step slicer (lib_alert_canary_step,
# the convention the patrol-step and weekly-step wiring suites
# established).
_STUCK_STEP_NAME = "- name: Check for stuck queued runs"

# The dead-query arm the stuck step must carry (PR #979's reviewer
# finding): the mode's fatal exit must be caught so the query_error
# legs reach $GITHUB_OUTPUT before the step's exit 1, not killed by
# bash -e before any write.
_STUCK_DEAD_QUERY_ARM_RE = re.compile(
    r"if ! COUNT=\$\(scripts/startup_failure_patrol\.sh "
    r"stuck-queued-count\); then"
)
_STUCK_QUERY_ERROR_WRITE_RE = re.compile(
    r'echo "status=query_error" >> "\$GITHUB_OUTPUT"'
)
_STUCK_EXIT_RE = re.compile(r"^\s*exit 1\s*$", re.M)


def _summary_step_env_binds(canary_text: str) -> list[str]:
    """The summary step's env lines that bind the new legs.

    Walks the workflow the way a YAML reader would: find the
    ``Emit canary CI-observability summary`` step, then its ``env:``
    block, then the indented binding lines under it. Only binding
    lines count; comments do not (the comment-does-not-wire rule
    ``lib_wiring_doc_drift.invocation_lines`` applies to modes).
    """
    steps = re.split(r"^ {6}- ", canary_text, flags=re.M)[1:]
    for step in steps:
        if not step.splitlines()[0].startswith("name: Emit canary"):
            continue
        lines = step.splitlines()
        binds: list[str] = []
        in_env = False
        for line in lines[1:]:
            if re.match(r"^ {8}env:\s*$", line):
                in_env = True
                continue
            if in_env:
                if not line.strip() or line.strip().startswith("#"):
                    if line.strip() and not line.startswith(" " * 10):
                        break
                    continue
                if not line.startswith(" " * 10):
                    break
                binds.append(line)
        return binds
    return []


class CanarySummaryLegsWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        env_binds = _summary_step_env_binds(cls.canary_text)
        cls.leg_binds = [
            line for line in env_binds if any(r.match(line) for r in _LEG_BIND_RES)
        ]
        cls.wired = len(cls.leg_binds) == _LEG_BIND_COUNT
        cls.stuck_step = step_body(cls.canary_text, _STUCK_STEP_NAME)

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the summary step either binds all six
        # legs or it does not. A rename of a leg (WEEKLY_FRESH etc.)
        # must trip here rather than silently flipping every other
        # case to the "wired" branch through a failed regex.
        if SUMMARY_STEP_BINDS_ALL_LEGS:
            self.assertTrue(
                self.wired,
                "SUMMARY_STEP_BINDS_ALL_LEGS is True but the summary "
                "step binds only these legs: "
                f"{self.leg_binds!r}; either the env lines were lost "
                "(restore them) or the constant was flipped on a head "
                "that still lacks them (restore the constant)",
            )
        else:
            self.assertFalse(
                self.wired,
                "the summary step binds all six legs "
                f"({self.leg_binds!r}) but SUMMARY_STEP_BINDS_ALL_LEGS "
                "is still False; flip the constant in the same change "
                "that landed the bindings",
            )

    def test_slo_doc_matches_wiring_state(self):
        # Anchored to this entry's own subject on both sides (#892).
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                re.compile(
                    r"the\s+summary\s+step\s+does\s+not\s+yet\s+bind\s+"
                    r"the\s+new\s+legs",
                    re.IGNORECASE,
                ),
                "the summary step binds the record's new legs but "
                "docs/slo.md still describes them as unbound; update "
                "the Alert-canary health entry in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                re.compile(
                    r"the\s+summary\s+step\s+does\s+not\s+yet\s+bind\s+"
                    r"the\s+new\s+legs",
                    re.IGNORECASE,
                ),
                "the summary step binds none of the record's new legs "
                "but docs/slo.md's Alert-canary health entry does not "
                "state that; the four-window record is being documented "
                "as workflow-bound while only the script half is landed",
            )

    def test_stuck_step_writes_query_error_legs_before_its_exit(self):
        # The dead-query arm the reviewer's finding on PR #979 asked
        # for: the stuck step must catch the mode's fatal exit and
        # write status=query_error/count=unknown to $GITHUB_OUTPUT
        # BEFORE its own exit 1, so the record shows the dead-query
        # state the docs teach. The ordering is the load-bearing half:
        # a write placed after the exit (or a plain capture whose
        # propagated exit kills the step first) leaves both legs at
        # their 'unknown' defaults, exactly the gap this pin closes.
        if not self.wired:
            self.skipTest("the stuck legs are not wired; the arm is pinned once they are")
        self.assertNotEqual(
            self.stuck_step,
            "",
            "alert-canary.yml no longer carries the 'Check for stuck "
            "queued runs' step; if the step was renamed, update "
            "_STUCK_STEP_NAME in "
            "scripts/test_canary_summary_legs_wiring_doc_drift.py in "
            "the same PR",
        )
        arm = _STUCK_DEAD_QUERY_ARM_RE.search(self.stuck_step)
        self.assertIsNotNone(
            arm,
            "the 'Check for stuck queued runs' step captures "
            "stuck-queued-count in a plain `COUNT=$(...)` whose "
            "propagated exit 1 kills the step under its default "
            "bash -e before any $GITHUB_OUTPUT write: a dead query "
            "then reads stuck_status=unknown in the record, while "
            "docs/slo.md and the failure runbook teach "
            "stuck_status=query_error as the dead-query signal "
            "(PR #979's reviewer finding)",
        )
        write = _STUCK_QUERY_ERROR_WRITE_RE.search(self.stuck_step, arm.end())
        self.assertIsNotNone(
            write,
            "the stuck step's dead-query arm catches the mode's exit "
            "but never writes status=query_error to $GITHUB_OUTPUT: "
            "the record's dead-query state stays unreachable from "
            "the workflow (PR #979's reviewer finding)",
        )
        arm_exit = _STUCK_EXIT_RE.search(self.stuck_step, write.end())
        self.assertIsNotNone(
            arm_exit,
            "the stuck step's dead-query arm writes the query_error "
            "legs but never exits 1 after them: a dead query must "
            "still red the step (the failed-query-is-fatal contract "
            "every mode here carries)",
        )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                re.compile(
                    r"the\s+summary\s+step\s+does\s+not\s+yet\s+bind\s+"
                    r"the\s+new\s+legs",
                    re.IGNORECASE,
                ),
                "the summary step binds the record's new legs but the "
                "runbook still describes them as unbound; update the "
                "canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                re.compile(
                    r"the\s+summary\s+step\s+does\s+not\s+yet\s+bind\s+"
                    r"the\s+new\s+legs",
                    re.IGNORECASE,
                ),
                "the summary step binds none of the record's new legs "
                "but the runbook's canary section does not state that; "
                "the record's legs are being taught as workflow-bound "
                "while only the script half is landed",
            )


if __name__ == "__main__":
    unittest.main()
