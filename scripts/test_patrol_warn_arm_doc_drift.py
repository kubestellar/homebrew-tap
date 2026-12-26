#!/usr/bin/env python3
r"""Drift tests pinning the patrol modes' warn-passthrough arms to
their tested state, on all three responder surfaces.

Issue #1162 measured six genuinely-unexecuted guard lines in the
patrol modes from the merged kcov report of validate-formulae run
50879443604 (main ``b1408ea``): the stranded mode's two
cat-stderr-to-stderr warn-passthrough arms (the walk query and the
open-PR resolution query), its unparsable-open-PR-answer fatal guard,
and the event-caller walk's warn-passthrough arm. The fourth gap (the
unparsable open-PR answer) was closed by sc22 (issue #1226, PR
#1227). The remaining three lines stayed at zero executions: the
newest merged kcov report on main ``e016b0c`` (run 51931225842,
artifact 17904564723, 2026-12-26) still records
``stranded-check-count.sh``'s two ``cat "$..." >&2`` passthrough
lines and ``event-caller-failure-count.sh``'s one as ``lineNoCov``,
hits 0 - the exact never-verified-arm state the per-file floor gate
(issue #1162, PR #1163) exists to expose, with the floors themselves
baked at the unexecuted values (90 and 95).

The stuck-queued mode's twin arm has carried test s10 since the
#1538 review shape landed; these two modes had nothing. A stub or API
variant that succeeds while writing to stderr (a rate-limit notice, a
deprecation warning) must not read as an unparsable page and red a
healthy window, and the warning must reach the operator - the
passthrough is the contract, and zero executions means the contract
is unverifiable.

The ready branch ``quality/stranded-event-caller-untested-arms-1162``
(``7b1da36``) carried exactly these three cases as e10a/sc10a/sc10b
against the pre-split monolith ``test_startup_failure_patrol.sh``,
which main deleted in the #1213 split; the modify/delete conflict is
unresolvable and the branch can never merge. This delivery re-authors
the two surviving cases (e10a and sc10a) against the split family
parts - sc10b's target was the unparsable-answer guard sc22 already
pinned, so it is superseded by the landed case.

These tests hold the three surfaces to the tested state, in both
directions:

- the cases: each family part carries its warn-passthrough case
  (e10a in the event-caller part, sc10a in the stranded part), each
  pinning the warning passthrough, the single-line stdout contract
  and the absence of the unparsable diagnostic;
- the mode files: each mode still carries its stderr-scratch-file
  shape (the scratch file, the non-empty passthrough arm), so the
  cases' subject cannot be silently deleted;
- the responder surfaces: the runbook's two triage steps and
  ``docs/slo.md``'s two mode records name the warn-arm cases
  alongside the suite citation, so a reader of the record learns the
  arms are verified, not only measured.

Detection is anchored to the cases' own tokens (the case ordinal
comments, the assertion names, the stub's warning line) and the doc
pins use the whitespace-flexible ``reflow_safe`` helper shared by the
doc-drift suites, so a cosmetic re-wrap of any doc keeps the meaning
and must not fail these tests, while dropping or rewording the
pinned phrase still does.

Only the standard library and the sibling doc-drift helper are
imported; the daily ``validate-formulae`` discovery through
``unittest_summary.sh``'s glob runs these assertions with no wiring
edit.
"""

import re
import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parent
EC_MODE = _HERE / "patrol-modes" / "event-caller-failure-count.sh"
SC_MODE = _HERE / "patrol-modes" / "stranded-check-count.sh"
EC_SUITE = _HERE / "test_startup_failure_patrol.event-caller.sh"
SC_SUITE = _HERE / "test_startup_failure_patrol.stranded.sh"
TRIAGE_DOC = REPO_ROOT / "runbooks" / "scheduled-workflow-failure" / "immediate_triage.md"

# The stub's warning line is the case's driving token: any warn-arm
# case must feed a gh that succeeds while writing it to stderr.
WARN_STUB_LINE = "gh: warning: rate limit approaching"

# The cases' structural pins: the ordinal comment (the case exists),
# the passthrough assertion (the warning must reach the operator),
# the stdout-only assertion (the count line stands alone on stdout),
# and the no-unparsable assertion (a warning is not a parse failure).
EC_CASE_RE = re.compile(r"^# --- e10a:", re.MULTILINE)
EC_WARN_ASSERT_RE = re.compile(
    r'assert_contains "event-caller warn-on-stderr warning passes through"'
)
EC_STDOUT_ASSERT_RE = re.compile(
    r"event-caller warn-on-stderr stdout is exactly the count line"
)
EC_NOT_UNPARSABLE_RE = re.compile(
    r'assert_not_contains "event-caller warn-on-stderr no unparsable diagnostic"'
)

SC_CASE_RE = re.compile(r"^# --- sc10a:", re.MULTILINE)
SC_WARN_TOKEN_RE = re.compile(r"rate limit approaching")
SC_WARN_COUNT_RE = re.compile(
    r"stranded-check warn-on-stderr warns once per query kind"
)
SC_STDOUT_ASSERT_RE = re.compile(
    r"stranded-check warn-on-stderr stdout is exactly the count line"
)
SC_NOT_UNPARSABLE_RE = re.compile(
    r'assert_not_contains "stranded-check warn-on-stderr no unparsable diagnostic"'
)

# The mode files' subject lines: each mode must keep its
# stderr-scratch-file capture and its non-empty passthrough arm (the
# executable lines the cases drive). The scratch-file shape is the
# #1538 contract: gh's stderr goes to a scratch file, NOT into the
# captured page, so a warning cannot read as an unparsable page.
EC_SCRATCH_RE = re.compile(r'^\s+event_gh_stderr="\$\(mktemp\)"')
EC_PASSTHROUGH_RE = re.compile(r'^ +cat "\$event_gh_stderr" >&2$')
SC_WALK_SCRATCH_RE = re.compile(r'^\s+stranded_gh_stderr="\$\(mktemp\)"')
SC_WALK_PASSTHROUGH_RE = re.compile(r'^ +cat "\$stranded_gh_stderr" >&2$')
SC_PR_SCRATCH_RE = re.compile(r'^\s+stranded_pr_stderr="\$\(mktemp\)"')
SC_PR_PASSTHROUGH_RE = re.compile(r'^ +cat "\$stranded_pr_stderr" >&2$')

# The responder surfaces: the runbook's two triage steps name the
# warn-arm cases beside the suite citation, and the SLO doc's two
# mode records do the same.
TRIAGE_EC_RE = lib.reflow_safe(
    "including the e10a warn-passthrough case for the walk's gh query"
)
TRIAGE_SC_RE = lib.reflow_safe(
    "including the sc10a warn-passthrough case for both of the mode's gh queries"
)
SLO_EC_RE = lib.reflow_safe("eleven red-first cases plus the e10a warn-arm case")
SLO_SC_RE = lib.reflow_safe(
    "twenty-two red-first cases plus the sc10a warn-arm case"
)


class PatrolWarnArmDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ec_mode_text = EC_MODE.read_text(encoding="utf-8")
        cls.sc_mode_text = SC_MODE.read_text(encoding="utf-8")
        cls.ec_suite_text = EC_SUITE.read_text(encoding="utf-8")
        cls.sc_suite_text = SC_SUITE.read_text(encoding="utf-8")
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.triage_text = TRIAGE_DOC.read_text(encoding="utf-8")

    def _exec_lines(self, text: str, pattern: re.Pattern[str]) -> list[str]:
        return [
            line
            for line in text.splitlines()
            if pattern.search(line) and not line.lstrip().startswith("#")
        ]

    # --- the event-caller case ---

    def test_ec_suite_carries_the_warn_arm_case(self):
        self.assertRegex(
            self.ec_suite_text,
            EC_CASE_RE,
            "the event-caller family part no longer carries the e10a "
            "warn-passthrough case: the mode's stderr passthrough "
            "(the #1538 shape the stuck mode's s10 twin pins) has no "
            "execution again (issue #1162 measured it unexecuted)",
        )

    def test_ec_case_drives_a_warning_stub(self):
        # The case's engine: a stub gh that exits 0 while writing the
        # warning to stderr. Without this token the case name can
        # survive while the case stopped driving the arm.
        self.assertIn(
            WARN_STUB_LINE,
            self.ec_suite_text,
            "the event-caller warn-arm case no longer writes the "
            "stub's warning line to stderr: the case must drive a gh "
            "that succeeds while warning (a warning that never "
            "reaches the passthrough arm exercises nothing)",
        )

    def test_ec_case_pins_the_contract(self):
        for pattern, why in (
            (EC_WARN_ASSERT_RE, "the passthrough assertion"),
            (EC_STDOUT_ASSERT_RE, "the stdout-only assertion"),
            (EC_NOT_UNPARSABLE_RE, "the no-unparsable assertion"),
        ):
            self.assertTrue(
                pattern.search(self.ec_suite_text),
                f"the e10a case no longer carries {why}: the "
                "warn-passthrough contract is pinned by all three "
                "(the warning reaches the operator, stdout stays the "
                "count line alone, and a warning is not a parse "
                "failure)",
            )

    def test_ec_mode_keeps_the_scratch_file_shape(self):
        self.assertTrue(
            self._exec_lines(self.ec_mode_text, EC_SCRATCH_RE),
            "event-caller-failure-count.sh no longer captures gh's "
            "stderr into a scratch file: without it a warning lands "
            "in the captured page and reads as an unparsable page "
            "(the pre-#1538 shape)",
        )

    def test_ec_mode_keeps_the_passthrough_arm(self):
        self.assertTrue(
            self._exec_lines(self.ec_mode_text, EC_PASSTHROUGH_RE),
            "event-caller-failure-count.sh no longer passes a "
            "non-empty gh stderr through to the operator: the "
            "warn-passthrough arm is the contract e10a pins (a "
            "rate-limit notice must be visible, not swallowed)",
        )

    # --- the stranded case ---

    def test_sc_suite_carries_the_warn_arm_case(self):
        self.assertRegex(
            self.sc_suite_text,
            SC_CASE_RE,
            "the stranded family part no longer carries the sc10a "
            "warn-passthrough case: both of the mode's stderr "
            "passthrough arms (the walk query and the open-PR "
            "resolution query) have no execution again (issue #1162 "
            "measured them unexecuted)",
        )

    def test_sc_case_pins_the_warning_count_per_query_kind(self):
        # The two-sided discriminator: the stub warns on every call,
        # and the case pins the count at exactly two (one per query
        # kind). This is what makes the case see each arm
        # separately: deleting either passthrough arm fails it.
        for pattern, why in (
            (SC_WARN_COUNT_RE, "the once-per-query-kind count"),
            (SC_STDOUT_ASSERT_RE, "the stdout-only assertion"),
            (SC_NOT_UNPARSABLE_RE, "the no-unparsable assertion"),
        ):
            self.assertTrue(
                pattern.search(self.sc_suite_text),
                f"the sc10a case no longer carries {why}: the "
                "warn-passthrough contract is pinned by all four "
                "(the warning reaches the operator once per query "
                "kind, stdout stays the count line alone, and a "
                "warning is not a parse failure)",
            )

    def test_sc_mode_keeps_both_scratch_files(self):
        for pattern, why in (
            (SC_WALK_SCRATCH_RE, "the walk query's"),
            (SC_PR_SCRATCH_RE, "the open-PR resolution query's"),
        ):
            self.assertTrue(
                self._exec_lines(self.sc_mode_text, pattern),
                f"stranded-check-count.sh no longer captures gh's "
                f"stderr into a scratch file for {why} query: "
                "without it a warning lands in the captured page or "
                "answer and reads as unparsable (the pre-#1538 "
                "shape)",
            )

    def test_sc_mode_keeps_both_passthrough_arms(self):
        for pattern, why in (
            (SC_WALK_PASSTHROUGH_RE, "the walk query's"),
            (SC_PR_PASSTHROUGH_RE, "the open-PR resolution query's"),
        ):
            self.assertTrue(
                self._exec_lines(self.sc_mode_text, pattern),
                f"stranded-check-count.sh no longer passes a "
                f"non-empty gh stderr through to the operator for "
                f"{why} query: the arm is half of what sc10a pins "
                "(the warning-count assertion fails on either "
                "arm's deletion)",
            )

    # --- the responder surfaces ---

    def test_runbook_names_both_cases(self):
        for pattern, why in (
            (TRIAGE_EC_RE, "the event-caller triage step"),
            (TRIAGE_SC_RE, "the stranded triage step"),
        ):
            self.assertRegex(
                self.triage_text,
                pattern,
                f"{why} no longer names the warn-passthrough case "
                "beside the suite citation: the record must teach "
                "that the arms are verified, not only measured "
                "(issue #1162's deferred half)",
            )

    def test_slo_doc_names_both_cases(self):
        for pattern, why in (
            (SLO_EC_RE, "the event-caller record"),
            (SLO_SC_RE, "the stranded record"),
        ):
            self.assertRegex(
                self.slo_text,
                pattern,
                f"docs/slo.md's {why} no longer counts the "
                "warn-arm case beside the red-first cases: the SLO "
                "record is the responder's index into what the "
                "modes' suites verify",
            )


if __name__ == "__main__":
    unittest.main()
