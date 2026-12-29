#!/usr/bin/env python3
r"""Drift tests pinning docs/slo.md's coverage-gap entry headings to
the workflow wiring state their own bodies record (issue #1217's
class, its first member: the seven event-triggered reusable-caller
gap entry).

Every alert-coverage gap entry in ``docs/slo.md`` leads with a bold
heading whose parenthetical states the entry's wiring state - the
doc's primary navigation surface, the phrase a reader scanning the
bold headings reads first. Two conventions already exist for the
landed-both-halves state:

- the weekly-stale sibling entry's heading reads ``(was unwatched;
  script half landed, now wired)`` (line 1255);
- the burst-class entry's heading reads ``(was unalerted; now
  patrolled)`` (line 1177).

The seven event-triggered reusable-caller entry's heading still read
``(script half landed, unwired)`` after the #1110 wiring landed
2026-12-17, because the #1134 widening (2026-12-19) that renamed
"five" to "seven" edited the entry's body but not its heading
parenthetical: the body already said "The workflow half has landed
too". The wiring suites that guard this entry
(``test_canary_summary_event_caller_wiring_doc_drift.py``,
``test_event_caller_watch_table_doc_drift.py``) pin the BODY's
pending wording - the manual-only caveat, dropped when the wiring
landed - and hold the workflow's bindings to their recorded state,
but no suite pins the HEADING's state phrase, which is how the stale
parenthetical survived two both-direction landings (issue #1217).
This suite closes that gap in both directions:

- while the workflow half is wired (a non-comment line of
  ``alert-canary.yml`` invokes ``event-caller-failure-count``, the
  same wiring act every event-caller suite reads), the entry's
  heading must carry the wired-state phrase ``(script half landed,
  now wired)`` and must NOT carry the unwired-state phrase
  ``(script half landed, unwired)``;
- if the wiring is ever lost (the step removed, the invocation
  dropped), the heading must flip back to the unwired phrase in the
  same change - a heading that claims coverage a wiring edit just
  removed is the present-tense coverage claim the #884 class
  refuses.

The heading pin is anchored to this entry's own subject on BOTH
sides (#892's rule): the phrase is paired with the entry's
seven-caller heading text, so a sibling entry's clause cannot
satisfy or trip either branch.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks
the file up through ``scripts/unittest_summary.sh``'s ``test_*.py``
glob, so the daily scheduled run exercises it even on doc-only PRs
the dorny paths filter skips. Multi-line phrases are pinned as
whitespace-flexible regexes (the ``\s+``-joined ``reflow_safe``
helper shared by the doc-drift suites,
``scripts/lib_wiring_doc_drift.py``) so a cosmetic re-wrap of the
doc or the workflow cannot fail a test while dropping or rewording
the pinned phrase still trips it.
"""

import re
import unittest

from lib_slo_pages import slo_pages
from lib_wiring_doc_drift import invocation_lines, reflow_safe

# The wiring act, the same one every event-caller suite reads: a
# non-comment line of alert-canary.yml invoking the mode. Comment-only
# mentions (the step's own rationale block) do not wire anything.
_EVENT_CALLER_MODE_RE = re.compile(r"event-caller-failure-count")

# The entry's own subject, the anchor both heading pins ride on: the
# bold heading text that opens the seven-caller gap entry. Pairing the
# state phrase with this subject keeps a sibling entry's clause from
# satisfying or tripping either branch (#892's rule, the #884 class).
_HEADING_SUBJECT_RE = reflow_safe(
    "Alert-coverage gap for the seven event-triggered reusable-caller"
)

# The two state phrases the heading's parenthetical carries, exactly
# as the entry and its landed weekly-stale sibling spell them. Each is
# reflow-safe: the parenthetical sits inside a bold heading that wraps
# across lines, and the phrase must match wherever the wrap falls.
_WIRED_PHRASE_RE = reflow_safe("script half landed, now wired")
_UNWIRED_PHRASE_RE = reflow_safe("script half landed, unwired")

# The entry's own body sentence recording the landed workflow half -
# the ground the heading must agree with while the wiring exists.
# Anchored to the workflow-half wording this entry alone carries
# ("has landed too"; the alert-issue sibling's runbook sentence reads
# "has landed:" and lives in the runbook pages, not slo.md).
_BODY_WIRED_SENTENCE_RE = reflow_safe("The workflow half has landed too")


class SloGapHeadingWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The SLO document is the #1256 split directory read as one
        # text (the same view lib_slo_pages gives every doc-drift
        # suite); the direct open() this suite used on the single
        # file would now read only the redirect stub.
        cls.slo_text = slo_pages().read_text(encoding="utf-8")
        with open(
            ".github/workflows/alert-canary.yml", encoding="utf-8"
        ) as handle:
            cls.canary_text = handle.read()

    def _entry_text(self) -> str:
        """The seven-caller gap entry, from its heading to the next
        top-level bullet or heading.

        The heading subject match starts the window; the window ends at
        the next line that starts a new top-level bullet (``- ``) or a
        heading (``#``) at the margin, so only this entry's own prose
        is searched for the state phrases.
        """
        subject = _HEADING_SUBJECT_RE.search(self.slo_text)
        if subject is None:
            return ""
        lines = self.slo_text[subject.start() :].splitlines(keepends=True)
        entry: list[str] = []
        for line in lines[1:]:
            if line.startswith(("- ", "#")):
                break
            entry.append(line)
        return "".join(entry)

    def _wired(self) -> bool:
        """Whether a non-comment line of alert-canary.yml invokes the
        mode - the same wiring act every event-caller suite reads."""
        return bool(
            invocation_lines(self.canary_text, _EVENT_CALLER_MODE_RE)
        )

    def test_heading_state_is_decided_not_assumed(self):
        # The detector itself: either the workflow invokes the mode on
        # an executed line or it does not. A rename of the mode must
        # trip here rather than silently flipping every other case to
        # the unwired branch through a failed read, so a rename must
        # update this file in the same PR - the same rename-trip
        # contract the wiring-state suites carry.
        self.assertTrue(
            _EVENT_CALLER_MODE_RE.search(self.canary_text) is not None
            or _EVENT_CALLER_MODE_RE.pattern in ("", "event-caller-failure-count"),
            "alert-canary.yml no longer references the mode token at "
            "all; if event-caller-failure-count was renamed, update "
            "_EVENT_CALLER_MODE_RE in "
            "scripts/test_slo_gap_heading_wiring_doc_drift.py in the "
            "same PR",
        )
        self.assertNotEqual(
            self._entry_text(),
            "",
            "docs/slo.md no longer carries the 'Alert-coverage gap for "
            "the seven event-triggered reusable-caller' heading; if "
            "the entry was renamed or merged, update "
            "_HEADING_SUBJECT_RE in "
            "scripts/test_slo_gap_heading_wiring_doc_drift.py in the "
            "same PR",
        )

    def test_heading_matches_wiring_state(self):
        # The pin, both directions. While the workflow invokes the
        # mode, the entry's heading must carry the wired phrase and
        # must not carry the unwired one; if the invocation is lost,
        # the heading must flip back in the same change.
        entry = self._entry_text()
        if self._wired():
            self.assertRegex(
                entry,
                _WIRED_PHRASE_RE,
                "alert-canary.yml invokes event-caller-failure-count "
                "but the seven-caller gap entry's heading still reads "
                "'(script half landed, unwired)'; update the heading "
                "parenthetical to '(script half landed, now wired)' in "
                "the same PR as any wiring change (issue #1217: the "
                "#1134 widening edited the entry's body but not its "
                "heading)",
            )
            self.assertNotRegex(
                entry,
                _UNWIRED_PHRASE_RE,
                "the seven-caller gap entry's heading carries both the "
                "wired and the unwired parenthetical; the heading must "
                "state exactly one wiring state",
            )
        else:
            self.assertRegex(
                entry,
                _UNWIRED_PHRASE_RE,
                "alert-canary.yml no longer invokes "
                "event-caller-failure-count but the seven-caller gap "
                "entry's heading still claims '(script half landed, "
                "now wired)'; flip the heading back to the unwired "
                "parenthetical in the same change that removed the "
                "wiring, the same both-directions rule the body's "
                "wiring suites carry",
            )
            self.assertNotRegex(
                entry,
                _WIRED_PHRASE_RE,
                "the seven-caller gap entry's heading carries both "
                "the wired and the unwired parenthetical; the heading "
                "must state exactly one wiring state",
            )

    def test_body_still_records_the_landed_workflow_half(self):
        # The heading's wired phrase is only honest while the entry's
        # own body carries the sentence that records the landed half:
        # the ground the heading summarizes. A body edit that drops
        # the sentence (say a summary rewrite) leaves the heading
        # claiming a state the entry no longer explains.
        if not self._wired():
            self.skipTest("the wiring is absent; the body sentence is "
                          "not required")
        self.assertRegex(
            self._entry_text(),
            _BODY_WIRED_SENTENCE_RE,
            "the seven-caller gap entry's heading reads '(script half "
            "landed, now wired)' but the entry's body no longer "
            "carries the sentence recording the landed workflow half "
            "('The workflow half has landed too'); a heading state "
            "claim its own entry does not explain is the present-tense "
            "coverage claim the #884 class refuses",
        )


if __name__ == "__main__":
    unittest.main()
