#!/usr/bin/env python3
r"""Drift tests pinning the stuck alarm's landing page to a resolved
pointer (the #1055 re-file's runbook half).

The stuck-queued alarm body ends with "See
runbooks/scheduled-workflow-failure.md, the run-that-never-starts
paragraph." That file is the split runbook's redirect stub (the
#1047 split kept it so the alarm body's file reference stays valid),
and the paragraph it names lives in
``runbooks/scheduled-workflow-failure/immediate_triage.md`` step 17
(the #1055 runbook half). Until this suite's subject landed, the stub
mapped only the two historical anchors the pre-split file carried
(the correlated-burst class and the recurring-signatures table); a
responder following the alarm's pointer landed on a page that named
neither the paragraph nor its section, so the one hop the alarm body
promises cost a search through the index's four links (and a reader
who did not know the split would have no sign the target page was
``immediate_triage.md``). The #1055 delivery comment called the
pointer resolved "through the stub's index link" - the index links
the triage page, but nothing on the landing page itself carried the
alarm's subject, so the resolution held only for a reader who already
knew which of the four pages to open.

This suite pins the landing page to the pointer's resolution, in both
directions:

- While ``alert-canary.yml``'s stuck step carries the
  "the run-that-never-starts paragraph" pointer (the state
  ``test_stuck_alarm_runbook_target_doc_drift.py`` keys on), the stub
  must carry a resolution line that names the paragraph AND its page:
  a reader landing there must reach the response in one hop without
  guessing which page holds it.
- The named page must actually hold the paragraph: the stub's
  resolution line must not point at a page the
  ``lib_runbook_pages`` view cannot find the paragraph's load-bearing
  class sentence on (the same class phrase the target suite pins).
- A reworded or dropped pointer trips the state-decided test (the
  same rename-trip every wiring-state suite carries), so this suite
  cannot silently go stale behind a workflow edit; a future
  workflows-capable change that repoints the alarm body directly at
  ``immediate_triage.md``'s anchor must update
  ``ALARM_POINTER_RE`` here and in
  ``test_stuck_alarm_runbook_target_doc_drift.py`` in the same PR.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks
the file up through ``scripts/unittest_summary.sh``'s ``test_*.py``
glob, so no wiring edit is needed for these assertions to run in CI.
Multi-line phrases are pinned as whitespace-flexible regexes (the
``\s+``-joined reflow style of
``scripts/test_patrol_first_run_recurrence_doc_drift.py``) so a
cosmetic re-wrap of the stub cannot fail a test while dropping or
rewording the pinned phrase still trips it.
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STUB = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"
ALERT_CANARY = (
    REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
)

import re


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Compile a phrase into a whitespace-flexible regex pin (the
    ``\s+``-joined style of the recurrence drift suites)."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The alarm body's pointer, exactly as the stuck step's BODY= line
# carries it: the phrase whose resolution this suite guarantees.
ALARM_POINTER_RE = _reflow_safe(
    "See runbooks/scheduled-workflow-failure.md, the "
    "run-that-never-starts paragraph."
)

# The stub's resolution line, phrase by phrase. The paragraph is named
# (so a responder scanning the landing page sees their subject) and
# its page is named (so the hop is one link, not a search).
RESOLUTION_NAMES_PARAGRAPH_RE = _reflow_safe(
    "the run-that-never-starts paragraph"
)
RESOLUTION_NAMES_PAGE_RE = _reflow_safe(
    "immediate_triage.md"
)
RESOLUTION_SENTENCE_RE = _reflow_safe(
    "lives in the split runbook's Immediate Triage page"
)

# The paragraph's class sentence on the target page (the same phrase
# test_stuck_alarm_runbook_target_doc_drift.py pins): the stub's
# resolution line is only honest while the page it names carries the
# paragraph the pointer promises.
CLASS_SENTENCE_RE = _reflow_safe(
    "a workflow run entered `queued` and never started — zero jobs, "
    "no conclusion, no events"
)

TARGET_PAGE = "immediate_triage.md"


class StuckAlarmStubResolutionDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub_text = STUB.read_text(encoding="utf-8")
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        target = (
            REPO_ROOT
            / "runbooks"
            / "scheduled-workflow-failure"
            / TARGET_PAGE
        )
        cls.target_text = target.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # The state the suite branches on: the alarm body's pointer.
    # ------------------------------------------------------------------
    def test_pointer_state_is_decided_not_assumed(self):
        # While the alarm body carries the pointer phrase this suite
        # keys on, the stub must resolve it. A rewording of the alarm
        # body (the workflow half of #1055 repointing it at the split
        # page's exact anchor, or any future edit) trips here rather
        # than silently disarming every resolution pin: the phrase is
        # the pointer whose landing page the rest of this suite
        # guarantees, and a renamed pointer must update
        # ALARM_POINTER_RE in this file (and in
        # test_stuck_alarm_runbook_target_doc_drift.py) in the same
        # PR - the same rename-trip contract the wiring-state suites
        # carry.
        self.assertRegex(
            self.canary_text,
            ALARM_POINTER_RE,
            "alert-canary.yml's stuck alarm body no longer carries "
            "the 'See runbooks/scheduled-workflow-failure.md, the "
            "run-that-never-starts paragraph.' pointer; if the body "
            "was reworded (for example repointed at the split "
            "runbook's exact page), update ALARM_POINTER_RE here and "
            "in scripts/test_stuck_alarm_runbook_target_doc_drift.py "
            "in the same PR",
        )

    # ------------------------------------------------------------------
    # The pin: while the pointer exists, its landing page resolves it.
    # ------------------------------------------------------------------
    def test_landing_page_names_the_paragraph(self):
        # The stub is the alarm body's landing page; a responder
        # scanning it must see the subject the alarm sent them for.
        # Before this suite's subject landed the stub named neither
        # the paragraph nor its page - the pointer resolved only for
        # a reader who already knew the split's shape.
        self.assertRegex(
            self.stub_text,
            RESOLUTION_SENTENCE_RE,
            "the stuck-queued alarm body's pointer lands on the "
            "split runbook's redirect stub, but the stub carries no "
            "line resolving the run-that-never-starts paragraph to "
            "the page that holds it; a responder following the alarm "
            "body must guess which of the four split pages to open",
        )
        self.assertRegex(
            self.stub_text,
            RESOLUTION_NAMES_PAGE_RE,
            "the stub's run-that-never-starts resolution does not "
            "name immediate_triage.md; the resolution must carry the "
            "page, not just the paragraph",
        )

    def test_resolved_page_holds_the_paragraph(self):
        # The resolution line is only honest while the page it names
        # carries the paragraph the pointer promises: the class
        # sentence the target suite pins must be findable on
        # immediate_triage.md. If the paragraph moves (a future
        # re-split), this trips in the same run as the stub edit that
        # should have updated the resolution line.
        self.assertRegex(
            self.target_text,
            CLASS_SENTENCE_RE,
            "the stub resolves the run-that-never-starts paragraph "
            "to immediate_triage.md, but that page does not carry "
            "the paragraph's class sentence; if the paragraph moved, "
            "update the stub's resolution line in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
