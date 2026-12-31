#!/usr/bin/env python3
r"""Drift tests pinning the list-runs window's clock anchoring to its
actual wiring state, on all three responder surfaces.

The ``list-runs`` mode of ``scripts/startup_failure_patrol.sh`` (the
burst-class detector the patrol workflow runs daily) computes its
lookback window twice: once for the server-side Actions-API
``created=`` parameter and once for the client-side filter loop.
Before tracker #1232, both bounds were derived from the raw wall
clock (``date -u -d "<hours> hours ago"``), unlike every sibling
window mode (``event-caller-failure-count``,
``stranded-check-count``), which anchor on the shared ``now`` clock
(the documented ``NOW`` env override). That outlier shape forced the
regression suite to bound its fixtures' freshness by the wall clock:
the 500h lookback case's own comment pinned its fixtures as fresh
"for runs up to 2026-12-26", and the 2026-12-26 07:47 UTC scheduled
run of ``Validate Formulae`` reddened the battery on exactly that
case with zero patrol commits in the window (run 51917501465) - a
fixture time bomb, not a product regression.

These tests hold the three surfaces to the fixed state, in both
directions:

- the wiring act: the mode derives its window bound from the shared
  ``now`` clock (a non-comment ``date -u -d "$now"`` epoch read plus
  an arithmetic bound), and no wall-clock ``hours ago`` bound remains
  in the mode file;
- the suite: the family part pins ``NOW`` on the dated-fixture cases
  and carries the anchoring regression case (a pinned past clock
  with a narrow window), so a quiet revert to the wall clock fails
  on the first post-revert run instead of on the next fuse;
- the runbook: the triage ladder's fixture-time-bomb step (step 23)
  teaches the signature, the no-relevant-commit discriminator and
  the pin-the-clock remedy, and the Known Recurring Failure
  Signatures table records the 2026-12-26 instance;
- the SLO record: ``docs/slo.md``'s burst-patrol bullet names the
  anchoring contract and the live firing.

Detection is anchored to the mode's own tokens (the epoch read, the
arithmetic bound) and the doc pins use the whitespace-flexible
``reflow_safe`` helper shared by the doc-drift suites, so a cosmetic
re-wrap of any doc keeps the meaning and must not fail these tests,
while dropping or rewording the pinned phrase still does.

Standard library only; ``unittest_summary.sh`` picks the module up in
the daily ``validate-formulae`` discovery.
"""

import re
import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parent
MODE_FILE = _HERE / "patrol-modes" / "list-runs.sh"
MODE_LIB = _HERE / "patrol-modes" / "patrol_lib.sh"
SUITE_FILE = _HERE / "test_startup_failure_patrol.list-runs.sh"
TRIAGE_DOC = REPO_ROOT / "runbooks" / "scheduled-workflow-failure" / "immediate_triage.md"

# The wiring act: the mode reads the shared now clock into an epoch
# and derives the bound arithmetically. The pinned phrases are the
# exact executable lines, not comments (the same discriminator the
# wiring-state suites use: a comment-only mention must not read as
# wired).
NOW_EPOCH_RE = re.compile(r'^now_epoch="\$\(date -u -d "\$now" \+%s\)"')
SINCE_ARITH_RE = re.compile(
    r'^since_epoch="\$\(\( now_epoch - 10#\$lookback_hours \* 3600 \)\)"'
)
SINCE_ISO_RE = re.compile(
    r"^since_iso=\"\$\(date -u -d \"@\${since_epoch}\" "
    r"'\+%Y-%m-%dT%H:%M:%SZ'\)\""
)
# The pre-#1232 shape: any surviving wall-clock bound in the mode
# file (both the ISO and the epoch forms the mode used to carry).
WALL_CLOCK_BOUND_RE = re.compile(
    r'^[^#]*date -u -d "\$\{?lookback_hours\}? hours ago"'
)
# The client-side filter must reuse the same epoch (one window, two
# enforcers), never re-derive it.
FILTER_REUSE_RE = re.compile(
    r"\[ \"\$created_epoch\" -ge \"\$since_epoch\" \]"
)

# The suite's anchoring pins: the clock is pinned on the fixture
# cases and the anchoring regression case exists with its two-sided
# assertions.
# The leading (?:^|[^A-Za-z0-9_]) guard keeps a rename (NOT_NOW=,
# PINNED_NOW=) from satisfying the pin by substring: the env
# assignment must stand on its own as the NOW binding.
SUITE_NOW_PIN_RE = re.compile(r'(?:^|[^A-Za-z0-9_])NOW="2026-12-05 04:00 UTC"')
SUITE_ANCHOR_CASE_RE = re.compile(r"now-anchored-window")
SUITE_ANCHOR_KEEPS_RE = re.compile(
    r"assert_contains \"list-runs now-anchored-window keeps"
)
SUITE_ANCHOR_DROPS_RE = re.compile(
    r"assert_not_contains \"list-runs now-anchored-window drops"
)
# No unpinned dated-fixture walk remains: every LOOKBACK_HOURS=NNN
# invocation line in the suite must share its command block with a
# NOW pin (checked structurally in the test body, not by regex).

# The runbook triage step: the fixture-time-bomb signature, its
# discriminator and its remedy.
TRIAGE_SIG_RE = lib.reflow_safe("a wall-clock-dependent test fixture aged out")
TRIAGE_DISCRIMINATOR_RE = lib.reflow_safe(
    "a time bomb reds on a scheduled run with no relevant commit in"
    " the window"
)
TRIAGE_REMEDY_RE = lib.reflow_safe("The remedy is to pin the clock, never to bump the fudge factor")
TRIAGE_FUSE_RE = lib.reflow_safe("sit within 500h for runs up to 2026-12-26")
TRIAGE_ORDINAL_RE = re.compile(r"^23\. ", re.MULTILINE)
TRIAGE_TRACKER_RE = re.compile(r"issues/1232")

# The signatures table row: the live instance and its boundary run.
# Read from the index page specifically (the table lives there), so
# the pin is about the row, not about the id appearing anywhere in
# the runbook (the triage step cites the run too, and a pin on the
# whole concatenated runbook would keep passing when the table's row
# is what drifted).
SIGNATURE_ROW_RUN = "51917501465"
SIGNATURE_ROW_TRACKER = "issues/1232"
README_PAGE = (
    _HERE.parent / "runbooks" / "scheduled-workflow-failure" / "README.md"
)
SIGNATURE_TABLE_HEADER = "| Signature | Root cause | Expected outcome |"

# The SLO record: the anchoring contract and the live firing.
SLO_ANCHOR_RE = lib.reflow_safe("The list walk's window is anchored on the shared `now` clock")
SLO_FIRING_RE = lib.reflow_safe(
    "reddened the battery on a window the commit history never touched"
)


class ListRunsWindowClockDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mode_text = MODE_FILE.read_text(encoding="utf-8")
        cls.lib_text = MODE_LIB.read_text(encoding="utf-8")
        cls.suite_text = SUITE_FILE.read_text(encoding="utf-8")
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = lib.RUNBOOK.read_text(encoding="utf-8")
        cls.triage_text = TRIAGE_DOC.read_text(encoding="utf-8")

    def _mode_lines(self, pattern: re.Pattern[str]) -> list[str]:
        return [
            line
            for line in self.mode_text.splitlines()
            if pattern.search(line) and not line.lstrip().startswith("#")
        ]

    def test_mode_anchors_the_window_on_the_now_clock(self):
        # The wiring act: the epoch read from the shared now clock.
        self.assertTrue(
            self._mode_lines(NOW_EPOCH_RE),
            "list-runs.sh does not read the shared `now` clock into an "
            "epoch (the pre-#1232 shape computed the window bound from "
            "the raw wall clock - tracker #1232)",
        )

    def test_mode_derives_the_bound_arithmetically(self):
        self.assertTrue(
            self._mode_lines(SINCE_ARITH_RE),
            "list-runs.sh does not derive since_epoch arithmetically "
            "from now_epoch (a bound that is not `now` minus "
            "LOOKBACK_HOURS is not the anchored shape)",
        )

    def test_mode_server_window_uses_the_same_epoch(self):
        self.assertTrue(
            self._mode_lines(SINCE_ISO_RE),
            "list-runs.sh does not derive since_iso from since_epoch "
            "(the server-side created= window and the client-side "
            "filter must share one bound)",
        )

    def test_mode_carries_no_wall_clock_bound(self):
        # The reverse direction: the pre-#1232 executable shape must
        # be gone. A comment mentioning the old shape is fine (the
        # why-comments carry it); an executable bound is the bug.
        self.assertFalse(
            self._mode_lines(WALL_CLOCK_BOUND_RE),
            "list-runs.sh still computes a wall-clock bound "
            "(date -u -d \"<hours> hours ago\"): the window must "
            "anchor on the shared `now` clock so a pinned NOW keeps "
            "fixture arithmetic exact (tracker #1232)",
        )

    def test_mode_client_filter_reuses_the_epoch(self):
        self.assertTrue(
            self._mode_lines(FILTER_REUSE_RE),
            "list-runs.sh's client-side filter no longer compares "
            "against since_epoch: the second pass must reuse the "
            "same bound the server window derived, not re-derive it",
        )

    def test_mode_contract_documents_the_now_anchor(self):
        # The mode's contract docs (the header block) must teach the
        # anchoring, so an operator reading the mode knows NOW pins
        # the window.
        self.assertRegex(
            self.mode_text,
            lib.reflow_safe("anchored on the shared `now` clock"),
            "the mode's contract docs no longer state the window's "
            "now-clock anchoring",
        )

    def test_env_contract_documents_the_anchor(self):
        self.assertRegex(
            self.lib_text,
            lib.reflow_safe("NOW minus LOOKBACK_HOURS"),
            "patrol_lib.sh's LOOKBACK_HOURS env contract no longer "
            "states that list-runs's lower bound is NOW minus "
            "LOOKBACK_HOURS",
        )

    def test_suite_pins_the_clock_on_fixture_cases(self):
        self.assertTrue(
            SUITE_NOW_PIN_RE.search(self.suite_text),
            "the list-runs suite no longer pins NOW on its "
            "2026-12-05 dated-fixture cases: without the pin the "
            "fixtures' freshness is bounded by the wall clock at "
            "run time (the #1232 fuse class)",
        )

    def test_suite_carries_the_anchoring_regression_case(self):
        # The anchoring case is what makes a quiet revert to the
        # wall clock fail on the first post-revert run: without it
        # the suite only reds when the next fuse expires.
        for pattern, why in (
            (SUITE_ANCHOR_CASE_RE, "the case itself"),
            (SUITE_ANCHOR_KEEPS_RE, "its kept assertion"),
            (SUITE_ANCHOR_DROPS_RE, "its dropped assertion"),
        ):
            self.assertTrue(
                pattern.search(self.suite_text),
                f"the list-runs suite's now-anchored-window regression "
                f"case is missing {why}: a revert to the wall-clock "
                "bound must fail on the first post-revert run, not on "
                "the next fuse (tracker #1232)",
            )

    def test_suite_every_dated_walk_pins_the_clock(self):
        # Structural: every invocation that overrides LOOKBACK_HOURS
        # with a positive integer (a dated-fixture walk) must share
        # its command block with a NOW pin. The refusal cases
        # (non-numeric values) exit before the window math and are
        # exempt.
        lines = self.suite_text.splitlines()
        offenders: list[int] = []
        for i, line in enumerate(lines):
            m = re.search(r"LOOKBACK_HOURS=(\d+)", line)
            if not m:
                continue
            # A comment line (prose describing a case, like the
            # refusal contract's "LOOKBACK_HOURS=0") is not a walk.
            if line.lstrip().startswith("#"):
                continue
            # The block: this line and up to three above (the
            # continuation shape is `output=$(ENV... \ / ENV... \ /
            # LOOKBACK_HOURS=... "$SCRIPT" ...)`).
            block = lines[max(0, i - 4) : i + 1]
            if not any(
                re.search(r"(?:^|[^A-Za-z0-9_])NOW=", b) for b in block
            ):
                offenders.append(i + 1)
        self.assertEqual(
            offenders,
            [],
            "the list-runs suite has dated-fixture LOOKBACK_HOURS "
            "walks without a NOW pin on lines "
            f"{offenders}: every dated walk must pin the clock so its "
            "fixture arithmetic cannot be bounded by the wall clock "
            "(the #1232 fuse class)",
        )

    def test_runbook_triage_step_teaches_the_class(self):
        for pattern, why in (
            (TRIAGE_SIG_RE, "the signature"),
            (TRIAGE_DISCRIMINATOR_RE, "the no-relevant-commit discriminator"),
            (TRIAGE_REMEDY_RE, "the pin-the-clock remedy"),
        ):
            self.assertRegex(
                self.triage_text,
                pattern,
                f"the runbook's fixture-time-bomb triage step no longer "
                f"carries {why}",
            )

    def test_runbook_triage_step_records_the_fuse_wording(self):
        # The fuse's own wording is the receipt: the pre-#1232
        # comment that bounded freshness "for runs up to 2026-12-26"
        # is what a responder greps for when classifying the shape.
        self.assertRegex(
            self.triage_text,
            TRIAGE_FUSE_RE,
            "the triage step no longer quotes the fuse's own "
            "freshness-bound wording (the class signature a "
            "responder greps a suspicious test comment for)",
        )

    def test_runbook_triage_step_is_twenty_three(self):
        self.assertRegex(
            self.triage_text,
            TRIAGE_ORDINAL_RE,
            "the fixture-time-bomb triage step is no longer step 23 "
            "(renumbering without updating the cross-references "
            "breaks the signatures table's and the SLO record's "
            "pointers)",
        )

    def test_signatures_table_records_the_live_instance(self):
        readme_text = README_PAGE.read_text(encoding="utf-8")
        for needle, why in (
            (SIGNATURE_ROW_RUN, "the boundary run id"),
            (SIGNATURE_ROW_TRACKER, "the tracker"),
        ):
            self.assertIn(
                needle,
                readme_text,
                f"the Known Recurring Failure Signatures table no "
                f"longer records the 2026-12-26 instance's {why}",
            )

    def test_signatures_table_rows_are_contiguous(self):
        # The table's body is the run of ``|``-prefixed lines that
        # starts at the header row and ends at the first non-table
        # line (GFM terminates a table body at a blank line). A row
        # separated from the body by a blank line renders as a raw
        # paragraph of pipe-delimited text instead of a table row,
        # which is exactly the shape the #1236 row landing shipped:
        # the row was appended after a blank line, so the
        # discriminator, root cause and remedy a responder is sent to
        # read rendered as prose. The needle pins the row's presence
        # inside the contiguous body, not just anywhere on the page
        # (the assertIn pins above would keep passing on an orphaned
        # row, which is why they did not catch this).
        lines = (
            README_PAGE.read_text(encoding="utf-8").splitlines()
        )
        header_index = next(
            (
                i
                for i, line in enumerate(lines)
                if line.startswith(SIGNATURE_TABLE_HEADER)
            ),
            None,
        )
        self.assertIsNotNone(
            header_index,
            "the Known Recurring Failure Signatures table's header "
            "row is gone from the index page; a renamed or reformat "
            "of the table must update this suite in the same change",
        )
        body_end = header_index
        while (
            body_end + 1 < len(lines)
            and lines[body_end + 1].startswith("|")
        ):
            body_end += 1
        row_index = next(
            (
                i
                for i, line in enumerate(lines)
                if SIGNATURE_ROW_RUN in line
            ),
            None,
        )
        self.assertIsNotNone(
            row_index,
            f"the boundary run id {SIGNATURE_ROW_RUN} no longer "
            "appears on the index page",
        )
        self.assertTrue(
            header_index < row_index <= body_end,
            "the 2026-12-26 instance's table row is separated from "
            "the Known Recurring Failure Signatures table body by a "
            "blank line, so it renders as a raw paragraph instead of "
            "a table row (join the row to the table body, or the "
            "header must move with it)",
        )

    def test_slo_doc_records_the_anchor_and_the_firing(self):
        for pattern, why in (
            (SLO_ANCHOR_RE, "the anchoring contract"),
            (SLO_FIRING_RE, "the live firing"),
        ):
            self.assertRegex(
                self.slo_text,
                pattern,
                f"docs/slo.md's burst-patrol record no longer carries "
                f"{why} for the window clock anchoring (tracker #1232)",
            )


if __name__ == "__main__":
    unittest.main()
