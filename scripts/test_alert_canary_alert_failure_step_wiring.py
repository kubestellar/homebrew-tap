#!/usr/bin/env python3
r"""Drift tests pinning ``alert-canary.yml``'s alert-failure health
step to the write coverage issue #1082 specced (the status leg's
branch-coverage gap the step-output gate cannot see).

``scripts/workflow_failure_notify.sh``'s ``canary-summary`` mode reads
and guards the ``alert_failure_status`` leg with the vocabulary
``clean|failing|query_error|unknown`` and the status/count coherence
guards (a measured clean window has both counts zero, a measured
failing window at least one non-zero), and the summary step binds
``ALERT_FAILURE_STATUS`` from the health step's outputs (the #1067
wiring, pinned by
``scripts/test_canary_summary_alert_failure_wiring_doc_drift.py``).
But no guard, gate or suite pinned the WRITE side's branch coverage:
the step-output gate verifies a read's key resolves to SOME write, and
the step did write ``alert_failure_status`` - on exactly one of its
three exit paths (the dead-query arm's ``query_error``). The two
measured branches never wrote it, so the one leg that names the alert
layer's own health read ``unknown`` on every measured window, forever:
the vocabulary's ``clean`` and ``failing`` members were unreachable,
and a triager reading the record could not distinguish a working
detector from a dead one by the status leg alone (#1067's promised
verification read ``"alert_failure_status":"unknown"`` instead of
``"clean"``).

This suite pins the step's measured-branch writes, the
``#25697``-convention recorded-state shape the stuck-action suite
established, so the gap cannot re-arm silently: the recorded constant
flipped to True in the same change that landed the writes (issue
#1082), and a loss of either write - the clean branch's
``alert_failure_status=clean`` block write or the failing branch's
write-ahead ``alert_failure_status=failing`` - fails here naming the
branch, as does a constant flipped on a head that still lacks them.

The doc pin holds the runbook's alert-health paragraph to the same
state: the triage paragraph teaches ``clean``/``failing`` entries for
the leg, so the paragraph describing the step's writes must name the
measured states while they exist (anchored to the step's own subject,
the #892/#884 collision class - a sibling entry's near-identical
clause must neither satisfy nor trip this pin).

Standard-library ``unittest`` only, matching the wiring-state suites;
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob
from ``validate-formulae.yml``.
"""

import re
import unittest

from lib_alert_canary_step import step_body

from lib_runbook_pages import runbook_pages

RUNBOOK = runbook_pages()
REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"

# The recorded write state (#25697 convention): True since issue
# #1082's fix landed - the health step writes alert_failure_status on
# every exit path (query_error on the dead-query arm, clean on the
# measured-clean exit-0 arm, failing ahead of the measured-failing
# filings). If either measured write is lost or the leg renamed, this
# constant disagrees with the tree and the suite fails here in both
# directions, so the recorded state cannot silently rot.
ALERT_FAILURE_STATUS_WRITES_WIRED = True

_STEP_NAME = "- name: Check the alert workflow's runs are succeeding"

# The measured-clean write: the status leg inside the SC2129 block
# redirect (the cf04c69 shape the stuck step's clean branch carries).
_CLEAN_STATUS_WRITE_RE = re.compile(
    r'echo "alert_failure_status=clean"'
)

# The measured-failing write-ahead: the status leg written ahead of
# the filings it precedes (the same write-ahead rule every action leg
# carries).
_FAILING_STATUS_WRITE_RE = re.compile(
    r'echo "alert_failure_status=failing" >> "\$GITHUB_OUTPUT"'
)

# Issue #1084's workflow half: the alarm branch's filing invocation,
# delegated to the tested file-alarm mode on an executed line (a
# comment-only mention counts for nothing).
_FILE_ALARM_INVOCATION_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh file-alarm\b[^\n]*$",
    re.MULTILINE,
)

# The alarm branch's derivation of its action leg from the file-alarm
# mode's output: the step strips the mode's action= line into
# ALARM_ACTION before writing the alert_failure_action leg.
_ALARM_ACTION_DERIVATION_RE = re.compile(
    r"s/\^action=//p"
)

# The runbook's measured-states sentence, anchored to the step's own
# subject (the leg name and the measured states it names), so a
# sibling entry's pending clause cannot satisfy this pin. The phrase
# is a whitespace-flexible join (the #892 reflow-safe style).
_RUNBOOK_MEASURED_STATES_RE = re.compile(
    r"\s+".join(
        re.escape(word)
        for word in (
            "A measured clean window writes `alert_failure_status=clean` "
            "on its exit-0 path and a failing window "
            "`alert_failure_status=failing` ahead of its filings"
        ).split()
    ),
    re.IGNORECASE,
)


class AlertCanaryAlertFailureStepWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.step_text = step_body(cls.canary_text, _STEP_NAME)

    def _step(self) -> str:
        # The slicer's target: a rename of the health step must trip
        # the existence assertion with rename guidance, not silently
        # empty every other case's subject.
        self.assertNotEqual(
            self.step_text,
            "",
            "alert-canary.yml no longer carries the 'Check the alert "
            "workflow's runs are succeeding' step; if the step was "
            "renamed, update _STEP_NAME in "
            "scripts/test_alert_canary_alert_failure_step_wiring.py "
            "in the same PR",
        )
        return self.step_text

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: the health step writes the status leg
        # on both measured branches, or neither. A rename of the leg
        # or a lost write must trip here rather than silently
        # flipping every other case to the "wired" branch.
        clean = _CLEAN_STATUS_WRITE_RE.search(self._step())
        failing = _FAILING_STATUS_WRITE_RE.search(self._step())
        wired = bool(clean) and bool(failing)
        if ALERT_FAILURE_STATUS_WRITES_WIRED:
            self.assertTrue(
                wired,
                "ALERT_FAILURE_STATUS_WRITES_WIRED is True but the "
                "health step writes alert_failure_status on "
                f"{'the clean branch' if not clean else 'neither'}"
                f"{' and ' if not clean and not failing else ''}"
                f"{'the failing branch' if not failing else ''} "
                "of its measured paths only; either the writes were "
                "lost (restore them, issue #1082) or the constant was "
                "flipped on a head that still lacks them (restore the "
                "constant)",
            )
        else:
            self.assertFalse(
                wired,
                "the health step writes alert_failure_status on its "
                "measured branches but "
                "ALERT_FAILURE_STATUS_WRITES_WIRED is still False; "
                "flip the constant in the same change that landed the "
                "writes",
            )

    def test_unwired_step_has_no_partial_write(self):
        # The inverse honesty arm: while the writes are unwired, the
        # step must write the status on NONE of its measured branches
        # - a partial write (clean without failing, or the reverse)
        # is the exact half-wired record shape the #1019 family
        # refuses: one measured window would classify itself while
        # its sibling reads unknown. Both land together or neither.
        if ALERT_FAILURE_STATUS_WRITES_WIRED:
            self.skipTest("the writes are wired; both are required")
        clean = _CLEAN_STATUS_WRITE_RE.findall(self._step())
        failing = _FAILING_STATUS_WRITE_RE.findall(self._step())
        self.assertEqual(
            (clean, failing),
            ([], []),
            "the health step writes alert_failure_status on only one "
            f"measured branch (clean: {clean!r}, failing: {failing!r}): "
            "a partial write classifies one measured window while its "
            "sibling reads unknown; land both writes together or "
            "neither",
        )

    def test_clean_write_precedes_its_exit(self):
        # The clean branch's status write must precede the exit-0 it
        # must survive (the write-ahead rule the step's own comment
        # block promises): a write after the exit never executes.
        if not ALERT_FAILURE_STATUS_WRITES_WIRED:
            self.skipTest("the writes are unwired; ordering is vacuous")
        text = self._step()
        write = _CLEAN_STATUS_WRITE_RE.search(text)
        self.assertIsNotNone(write, "the clean status write is absent")
        exit_after = text.find("exit 0", write.end())
        self.assertNotEqual(
            exit_after,
            -1,
            "the clean branch's alert_failure_status=clean write has "
            "no exit 0 after it; the write-ahead rule requires the "
            "write to precede the exit it must survive",
        )

    def test_failing_write_precedes_the_filings(self):
        # The failing branch's status write must land ahead of the
        # filing it precedes (the same write-ahead rule every action
        # leg carries): the record's failing branch requires a filing
        # action, and the status is what pairs with it, so a write
        # placed after the filing can be lost to a filing failure that
        # reds the step before it runs. Since issue #1084's workflow
        # half re-pointed the filing at the tested file-alarm mode,
        # the filing this write must precede is the mode's invocation
        # (the mode's own write-ahead contract for the gh calls it
        # makes is pinned by
        # scripts/test_workflow_failure_notify_file_alarm.sh case 5).
        if not ALERT_FAILURE_STATUS_WRITES_WIRED:
            self.skipTest("the writes are unwired; ordering is vacuous")
        text = self._step()
        write = _FAILING_STATUS_WRITE_RE.search(text)
        self.assertIsNotNone(write, "the failing status write is absent")
        filing = text.find("file-alarm", write.end())
        self.assertNotEqual(
            filing,
            -1,
            "the failing branch's alert_failure_status=failing write "
            "is not followed by its file-alarm filing invocation; the "
            "write-ahead rule requires the status to precede it",
        )

    def test_filing_is_delegated_to_the_file_alarm_mode(self):
        # Issue #1084's workflow half, the health step's site: the
        # alarm branch's filing decision is delegated to the tested
        # file-alarm mode rather than a hand-copied
        # comment-or-create block - the #1082 class fired exactly in
        # this step's inline block (its alert_failure_action write
        # covered one branch only). The mode owns the dedup
        # (failed-query-is-fatal), the label ensure, the frozen label
        # set and the comment/create polarity; this step keeps its
        # own alert_failure_action key, derived from the mode's
        # action= output line.
        text = self._step()
        self.assertRegex(
            text,
            _FILE_ALARM_INVOCATION_RE,
            "the health step no longer invokes "
            "'scripts/workflow_failure_notify.sh file-alarm' for its "
            "alarm branch; an inline comment-or-create block re-opens "
            "the #1082 write-coverage class the mode exists to close",
        )
        self.assertRegex(
            text,
            _ALARM_ACTION_DERIVATION_RE,
            "the health step's alarm branch no longer derives its "
            "alert_failure_action leg from the file-alarm mode's "
            "action= output line; a hand-copied per-branch literal "
            "re-opens the #1082 write-coverage class",
        )

    def test_runbook_names_the_measured_states(self):
        # The doc pin, anchored to this entry's own subject on both
        # sides (#892): while the step writes the measured states,
        # the runbook's alert-health paragraph must say so - the
        # triage paragraph teaches clean/failing entries for the leg,
        # so a paragraph describing only the query_error write reads
        # as if the measured states never reach the record (the
        # doc-drift class this repository's wiring suites exist to
        # reject). While the writes are absent, the sentence must
        # not appear (no present-tense claim the tree does not
        # carry).
        if ALERT_FAILURE_STATUS_WRITES_WIRED:
            self.assertRegex(
                self.runbook_text,
                _RUNBOOK_MEASURED_STATES_RE,
                "the health step writes alert_failure_status=clean/"
                "failing on its measured paths but the runbook's "
                "alert-health paragraph does not name the measured "
                "states; update the paragraph in the same PR (issue "
                "#1082's doc half)",
            )
        else:
            self.assertNotRegex(
                self.runbook_text,
                _RUNBOOK_MEASURED_STATES_RE,
                "the health step writes alert_failure_status on no "
                "measured path but the runbook's alert-health "
                "paragraph names the measured states; the paragraph "
                "teaches coverage the step does not provide",
            )


if __name__ == "__main__":
    unittest.main()
