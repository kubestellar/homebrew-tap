#!/usr/bin/env python3
r"""Drift tests pinning the stuck-queued alarm's runbook pointer to
its target (issue #1055).

The canary's ``Check for stuck queued runs`` step files
``Workflow failure: run stuck in queued and never started`` trackers
whose body ends with "See runbooks/scheduled-workflow-failure.md,
the run-that-never-starts paragraph." That pointer was born dangling:
``git log --all -S "the run-that-never-starts paragraph"`` touches
only ``alert-canary.yml`` itself (the #978 wiring, Dec 11-12) - the
paragraph it names was never written, in the 1515-line pre-split
runbook or anywhere else, and the folded #971 finding's runbook spec
item ("a record in the runbook's detection section naming the class,
the by-hand count, and the pending wiring state") was never delivered.
The pointer then survived three further landings (#1020's guards,
#1019's wiring, #1050's runbook split) because every gate that reads
the alarm body reads only its mode invocations, not its prose
targets, and the existing stuck wiring suite's wired branch asserts
only the *absence* of the pending wording - never the presence of any
live paragraph (its ``RUNBOOK_BACKSTOP_RE`` matches nothing on main
and nothing in history).

This suite is the pointer-target pin that closes the class: the
alarm body's pointer and the runbook paragraph it names are held
together, in both directions.

- While the alarm body in ``alert-canary.yml`` carries the
  "the run-that-never-starts paragraph" pointer, the runbook (read
  as one document through ``lib_runbook_pages``, wherever the split
  put the section) must carry the paragraph it names: the class, the
  only-detector fact, the threshold, the two response commands, the
  maintainer-only cancel, and the record legs a triager reads.
- If the pointer phrase is reworded or dropped from the workflow,
  the state-decided test trips (the same rename-trip every
  wiring-state suite carries), so this suite cannot silently go
  stale behind a workflow edit; a future wiring-capable change that
  repoints the body at the split page's exact anchor must update
  this suite's pointer pin in the same PR.
- The runbook's paragraph must name the mode's regression suite
  (``test_startup_failure_patrol.sh``), the same one-hop rule
  ``test_stuck_queued_wiring_doc_drift.py`` enforces for the SLO
  doc.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks
the file up through ``scripts/unittest_summary.sh``'s ``test_*.py``
glob, so no wiring edit is needed for these assertions to run in CI.
Multi-line phrases are pinned as whitespace-flexible regexes (the
``\\s+``-joined reflow style of
``scripts/test_patrol_first_run_recurrence_doc_drift.py``) so a
cosmetic re-wrap of the runbook or the workflow cannot fail a test
while dropping or rewording the pinned phrase still trips it.
"""

import re
import unittest
from pathlib import Path

from lib_runbook_pages import runbook_pages

REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = (
    REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
)
RUNBOOK = runbook_pages()


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Compile a phrase into a whitespace-flexible regex pin (the
    ``\\s+``-joined style of the recurrence drift suites): whitespace
    runs become ``\\s+``, so a cosmetic re-wrap of the doc still
    matches while dropping or rewording the phrase still trips the
    assertion."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The alarm body's pointer, exactly as the stuck step's BODY= line
# carries it. This is the phrase a responder is told to follow; the
# suite's whole subject is that following it must lead somewhere.
ALARM_POINTER_RE = _reflow_safe(
    "See runbooks/scheduled-workflow-failure.md, the "
    "run-that-never-starts paragraph."
)

# The tracker title the alarm files (deduplicated on it): the phrase
# a responder sees in the issue list before opening the body.
ALARM_TITLE = "run stuck in queued and never started"

# The paragraph's load-bearing facts, each pinned so the paragraph
# cannot degrade into a name-only stub that still satisfies a weaker
# phrase pin:
CLASS_RE = _reflow_safe(
    "a workflow run entered `queued` and never started — zero jobs, "
    "no conclusion, no events"
)
ONLY_DETECTOR_RE = _reflow_safe(
    "The canary's stuck step is the class's only detector"
)
THRESHOLD_RE = _reflow_safe("STUCK_THRESHOLD_HOURS` (default 6)")
FIND_COMMAND_RE = _reflow_safe("status=queued&per_page=100")
CANCEL_COMMAND_RE = _reflow_safe("runs/RUN-ID/cancel")
MAINTAINER_STEP_RE = _reflow_safe(
    "The cancel is a maintainer step (agent tokens are denied the "
    "Actions write endpoints)"
)
RECORD_LEGS_RE = _reflow_safe(
    "stuck_status`/`stuck_run_count` carry the measurement"
)
ACTION_LEG_RE = _reflow_safe(
    "`stuck_action` carries what the arm did"
)
REGRESSION_SUITE = "test_startup_failure_patrol.sh"


class StuckAlarmRunbookTargetDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # The state the suite branches on: the alarm body's pointer.
    # ------------------------------------------------------------------
    def test_pointer_state_is_decided_not_assumed(self):
        # The alarm body must still carry the pointer phrase this
        # suite keys on. A rewording of the alarm body (the workflow
        # half of #1055 repointing it at the split page's anchor, or
        # any future edit) trips here rather than silently disarming
        # every target pin: the phrase is the pointer whose target
        # the rest of this suite guarantees, and a renamed pointer
        # must update ALARM_POINTER_RE in this file in the same PR -
        # the same rename-trip contract the wiring-state suites
        # carry.
        self.assertRegex(
            self.canary_text,
            ALARM_POINTER_RE,
            "alert-canary.yml's stuck alarm body no longer carries "
            "the 'See runbooks/scheduled-workflow-failure.md, the "
            "run-that-never-starts paragraph.' pointer; if the body "
            "was reworded (for example repointed at the split "
            "runbook's exact page), update ALARM_POINTER_RE and the "
            "target pins in "
            "scripts/test_stuck_alarm_runbook_target_doc_drift.py in "
            "the same PR",
        )
        # The stuck step and its alarm title must exist regardless:
        # they are the machinery this suite is about. If either is
        # renamed, this trips instead of the suite silently passing
        # on a tree where its subject moved.
        self.assertIn(
            "stuck-queued-count",
            self.canary_text,
            "alert-canary.yml no longer references stuck-queued-count; "
            "if the stuck step or mode was renamed, update "
            "scripts/test_stuck_alarm_runbook_target_doc_drift.py in "
            "the same PR",
        )
        self.assertIn(
            ALARM_TITLE,
            self.canary_text,
            "alert-canary.yml no longer carries the stuck alarm's "
            "deduplication title; if the title was reworded, update "
            "scripts/test_stuck_alarm_runbook_target_doc_drift.py in "
            "the same PR",
        )

    # ------------------------------------------------------------------
    # The pin: while the pointer exists, its target must too.
    # ------------------------------------------------------------------
    def test_pointer_target_paragraph_exists(self):
        # The core of issue #1055: the alarm body tells a responder
        # "See ... the run-that-never-starts paragraph", so the
        # runbook (read as one document wherever the split put the
        # section) must carry that paragraph. Before #1055's fix this
        # failed on a tree where the pointer dangled - the phrase
        # matched nothing in the runbook, at any point in its history.
        self.assertRegex(
            self.runbook_text,
            CLASS_RE,
            "the stuck-queued alarm body in alert-canary.yml points "
            "readers at 'the run-that-never-starts paragraph' but the "
            "runbook carries no paragraph naming the class (a run "
            "queued with zero jobs, no conclusion, no events); the "
            "pointer dangles exactly as issue #1055 records",
        )

    def test_pointer_target_names_the_alarm(self):
        # The paragraph must name the alarm a responder actually
        # received (the tracker title and the canary step), so a
        # responder landing on the runbook from the issue list can
        # connect the two.
        self.assertIn(
            ALARM_TITLE,
            self.runbook_text,
            "the runbook's run-that-never-starts paragraph does not "
            "name the tracker title the stuck alarm files "
            f"({ALARM_TITLE!r}); a responder following the alarm "
            "body's pointer cannot connect the paragraph to the "
            "tracker it is triaging",
        )
        self.assertRegex(
            self.runbook_text,
            ONLY_DETECTOR_RE,
            "the runbook's run-that-never-starts paragraph no longer "
            "states the canary's stuck step is the class's only "
            "detector; without that, a responder cannot tell why no "
            "other alert fired for the same stuck run",
        )

    def test_pointer_target_carries_the_response(self):
        # The pointer's promise is the response: the two commands the
        # alarm body inlines must also live in the runbook paragraph
        # (the find query and the cancel), together with why the
        # cancel is a maintainer step.
        for label, pin in (
            ("the find-the-stuck-runs command", FIND_COMMAND_RE),
            ("the cancel command", CANCEL_COMMAND_RE),
            ("the maintainer-step note", MAINTAINER_STEP_RE),
        ):
            with self.subTest(pin=label):
                self.assertRegex(
                    self.runbook_text,
                    pin,
                    f"the runbook's run-that-never-starts paragraph "
                    f"no longer carries {label}; the alarm body's "
                    "pointer promises a response the paragraph must "
                    "actually contain",
                )

    def test_pointer_target_names_the_threshold(self):
        # STUCK_THRESHOLD_HOURS (default 6) is the mode's own bound;
        # the paragraph must state it so a responder can tell a
        # legitimately-queued young run from the zombie the alarm
        # fired on.
        self.assertRegex(
            self.runbook_text,
            THRESHOLD_RE,
            "the runbook's run-that-never-starts paragraph no longer "
            "states the stuck threshold (STUCK_THRESHOLD_HOURS, "
            "default 6); a responder cannot tell a young legitimately-"
            "queued run from the zombie the alarm fired on",
        )

    def test_pointer_target_names_the_record_legs(self):
        # The alarm fires from a canary run whose CANARY_SUMMARY
        # carries the stuck legs; the paragraph must teach reading
        # them, including the query_error polarity (never a fake
        # zero) and the action leg's unknown-means-dead-step reading
        # (the #1019 record contract).
        self.assertRegex(
            self.runbook_text,
            RECORD_LEGS_RE,
            "the runbook's run-that-never-starts paragraph no longer "
            "teaches reading the stuck_status/stuck_run_count record "
            "legs; a responder triaging the alarm has no way to "
            "distinguish a measured stuck window from a dead query",
        )
        self.assertRegex(
            self.runbook_text,
            ACTION_LEG_RE,
            "the runbook's run-that-never-starts paragraph no longer "
            "teaches reading the stuck_action leg; the #1019 record "
            "contract (what the arm DID, unknown only when the step "
            "died before any branch ran) is part of the response",
        )

    def test_pointer_target_names_the_regression_suite(self):
        # The one-hop rule every stuck-queued doc pin carries: the
        # paragraph must name the mode's regression suite so an
        # operator can find the mode's guarantees in one hop.
        self.assertIn(
            REGRESSION_SUITE,
            self.runbook_text,
            f"the runbook's run-that-never-starts paragraph no longer "
            f"names the mode's regression suite "
            f"({REGRESSION_SUITE}); the one-hop rule "
            "test_stuck_queued_wiring_doc_drift.py enforces for the "
            "SLO doc applies to the paragraph the alarm body points "
            "at",
        )


if __name__ == "__main__":
    unittest.main()
