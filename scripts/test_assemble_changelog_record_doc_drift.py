#!/usr/bin/env python3
r"""Drift tests holding the changelog-fold record's doc surfaces to
the gate's actual emission state (issue #1277, the #828/#1230 class
one gate later).

``scripts/assemble_changelog.py`` (the #1003 fold consumer, wired as
the ``Check changelog fragments are folded`` step of
``validate-formulae.yml``) emits one bounded ``CHANGELOG_FOLD_SUMMARY:``
record line through ``scripts/lib_emit_summary.py`` (the Python owner
of the shared ``'<PREFIX>: {json}'`` wire contract, #581) on every
post-argument exit path of ``main()``. Before that emission landed,
the gate was the one gate in the ``unit tests + drift check`` job with
no structured record: a drift red (a PR landing fragments without
folding them) read in the job log as ten green sibling records and
one free-text ``changelog drift: N unconsumed fragment(s)`` stderr
line, so a responder opening the auto-filed ``Workflow failure:
Validate Formulae`` tracker had to download the raw log to learn even
how many fragments sat unconsumed - the same gap #828 filed for the
jscpd ratchet and #1230 closed for the file-size ratchet, reopened one
gate later.

This suite is the record's index pin (the family shape
``test_check_file_size_ratchet_doc_drift.py`` established for its
record, and ``test_summary_record_doc_index_drift.py`` for the
PR-title and brew-audit records): while the gate emits the record,
both responder surfaces must keep teaching it - the SLO page's
Formula-drift-health bullet names the record, its fields and the
emission, and the failure runbook's "Immediate Triage" step 26 names
the grep a responder follows when the tracker fires. In both
directions: dropping the teaching fails, and so does teaching a
record the gate no longer emits (the emission arm below), because a
described record that no longer prints is the same drift mirrored.

The wiring act is the family's: a non-comment ``run:`` line of
``validate-formulae.yml`` invoking the script (a comment mentioning
it does not wire it, and a rename of either half trips the
existence-checking arm rather than silently flipping the state).

The doc pins are anchored to the record's own name on both sides
(the #892 lesson: several near-identical "structured-summary record"
clauses live in the SLO pages, so an unanchored regex would let a
sibling entry satisfy this pin), and use the whitespace-flexible
``reflow_safe`` helper so a cosmetic re-wrap of either doc keeps the
meaning and must not fail these tests, while dropping or rewording
the pinned phrase still does.

Standard-library ``unittest`` only, no network and no repository
file written. Discovered by the same ``test_*.py`` glob every sibling
suite rides (``scripts/unittest_summary.sh``, from
``validate-formulae.yml``), so the daily scheduled run exercises this
pin even on doc-only PRs the dorny paths filter skips.
"""

import re
import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "validate-formulae.yml"
GATE_SCRIPT = REPO_ROOT / "scripts" / "assemble_changelog.py"
GATE_SUITE = REPO_ROOT / "scripts" / "test_assemble_changelog.py"

# The wiring act: a non-comment line of the workflow invoking the
# gate script (the family's comment-does-not-wire rule).
_WIRING_ACT_RE = re.compile(r"assemble_changelog\.py")

# The record's marker and its shared emitter, pinned on the script
# side so a hand-rolled printf re-opens the #577/#581 drift class the
# shared owners closed.
RECORD_MARKER = "CHANGELOG_FOLD_SUMMARY"
RECORD_EMITTER = "from lib_emit_summary import emit_ci_summary"

# The SLO bullet's record pins: the name with its field list (a field
# added to or removed from the record must update the bullet in the
# same PR), the six-member status vocabulary, and the misfiling shape
# the record closes.
SLO_RECORD_RE = lib.reflow_safe(
    "`CHANGELOG_FOLD_SUMMARY:` line (status/fragments/folded/check"
)
SLO_VOCAB_RE = lib.reflow_safe(
    "`status` vocabulary is six members"
)
SLO_MISFILING_RE = lib.reflow_safe(
    "ten green sibling records and one free-text"
)

# The runbook triage entry's record pins: the grep step a responder
# follows (read the verdict and the count before the raw stderr), the
# drift discriminator, and the mechanical remedy the free-text
# message itself states.
TRIAGE_RECORD_RE = lib.reflow_safe(
    "grep it in the job log to read the verdict and the "
    "unconsumed-fragment count"
)
TRIAGE_DISCRIMINATOR_RE = lib.reflow_safe(
    '`status:"drift"` with `fragments:N` is this gate'
)
TRIAGE_REMEDY_RE = lib.reflow_safe(
    "The remedy is the mechanical fold the drift message itself states"
)

# The triage entry is the ladder's step 26 (after the twin-push step
# 25). A renumbering that moves the entry must update this pin in the
# same PR.
TRIAGE_STEP_NUMBER = "26."


def _wired() -> bool:
    """True when the workflow invokes the script on an executed line."""
    if not WORKFLOW.is_file():
        return False
    return bool(lib.invocation_lines(WORKFLOW.read_text(encoding="utf-8"), _WIRING_ACT_RE))


class ChangelogFoldRecordDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = lib.RUNBOOK.read_text(encoding="utf-8")
        cls.gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        cls.wired = _wired()

    # ------------------------------------------------------------------
    # 1. The gate, its suite and its wiring exist.
    # ------------------------------------------------------------------
    def test_gate_script_exists(self):
        self.assertTrue(
            GATE_SCRIPT.is_file(),
            "the SLO bullet and the runbook triage step name "
            "scripts/assemble_changelog.py as the record's emitter; the "
            "script must exist in the same tree as the docs that cite it",
        )

    def test_gate_suite_exists(self):
        self.assertTrue(
            GATE_SUITE.is_file(),
            "the SLO bullet names scripts/test_assemble_changelog.py as "
            "the record's regression coverage; a suite deleted must take "
            "its doc entry with it",
        )

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector's self-check (the family's shape): the wired
        # boolean must agree with the raw invocation-line list, so a
        # regex that stopped matching the workflow's wiring shape
        # trips here instead of silently flipping every other case to
        # the "unwired" branch.
        lines = lib.invocation_lines(
            WORKFLOW.read_text(encoding="utf-8"), _WIRING_ACT_RE
        )
        self.assertEqual(
            self.wired,
            bool(lines),
            "the wiring state and the invocation-line list disagree; "
            "update the regex in this module in the same PR that "
            "reshapes the workflow step",
        )

    def test_gate_is_wired_into_the_drift_job(self):
        self.assertTrue(
            self.wired,
            "validate-formulae.yml no longer invokes "
            "scripts/assemble_changelog.py on an executed line; the SLO "
            "bullet and the runbook triage step describe a gate that no "
            "longer runs, so flip both doc surfaces and this suite in "
            "the same PR",
        )

    # ------------------------------------------------------------------
    # 2. The gate emits the record through the shared owner.
    # ------------------------------------------------------------------
    def test_gate_emits_the_structured_record(self):
        # The record is the reason this suite exists: a gate edit that
        # drops the emission leaves both doc surfaces misstating the
        # log, so the marker must stay in the script.
        self.assertIn(
            RECORD_MARKER,
            self.gate_text,
            "assemble_changelog.py no longer emits the "
            "CHANGELOG_FOLD_SUMMARY: record the SLO bullet and the "
            "runbook triage step teach as the gate's grep-able verdict; "
            "restore the emission or update both doc surfaces and this "
            "suite in the same PR",
        )

    def test_gate_sources_the_shared_emitter(self):
        # A hand-rolled printf would re-open the #577/#581 drift class
        # the shared owners closed (the Python owner exists precisely
        # so the wire format lives in one place).
        self.assertIn(
            RECORD_EMITTER,
            self.gate_text,
            "assemble_changelog.py emits its record without importing "
            "lib_emit_summary's emit_ci_summary, the shared Python "
            "owner of the '<PREFIX>: {json}' contract; a hand-rolled "
            "emission re-opens the drift class #581 closed",
        )

    def test_every_post_argument_exit_path_emits(self):
        # The doc claim is "every post-argument exit path": main()
        # carries seven emission sites (clean, fragment_error,
        # no_changelog, drift, check-pass, dry-run, fold-ok), while
        # the usage-error arm - argparse's own exit-2 refusal -
        # deliberately carries none (it names no directory walked).
        # Pin the count so a new exit path that forgets its emission
        # fails here rather than shipping a silent gap, and a removed
        # arm takes its pin with it.
        self.assertEqual(
            self.gate_text.count("SUMMARY_MARKER,\n"),
            7,
            "main() carries 7 emit sites (clean, fragment_error, "
            "no_changelog, drift, check-pass, dry-run, fold-ok); a "
            "count change means an exit path was added or removed - "
            "update the emission, the doc surfaces and this pin in the "
            "same PR",
        )

    # ------------------------------------------------------------------
    # 3. The responder surfaces keep teaching the record.
    # ------------------------------------------------------------------
    def test_slo_bullet_names_the_record_fields(self):
        self.assertRegex(
            self.slo_text,
            SLO_RECORD_RE,
            "the SLO page's changelog-fold bullet no longer names the "
            "CHANGELOG_FOLD_SUMMARY record with its field list; a field "
            "added to or removed from the record must update the bullet "
            "in the same PR",
        )

    def test_slo_bullet_names_the_status_vocabulary(self):
        self.assertRegex(
            self.slo_text,
            SLO_VOCAB_RE,
            "the SLO page's changelog-fold bullet no longer states the "
            "record's six-member status vocabulary; a verdict added to "
            "or removed from main() must update the bullet in the same "
            "PR",
        )

    def test_slo_bullet_names_the_misfiling_it_closes(self):
        self.assertRegex(
            self.slo_text,
            SLO_MISFILING_RE,
            "the SLO page's changelog-fold bullet no longer records the "
            "misfiling shape the record closes (ten green sibling "
            "records and one free-text line); the bullet is the class's "
            "history, and dropping the wording loses the reason the "
            "record exists",
        )

    def test_runbook_teaches_the_record_grep(self):
        self.assertRegex(
            self.runbook_text,
            TRIAGE_RECORD_RE,
            "the failure runbook's changelog-drift triage entry no "
            "longer teaches grepping the CHANGELOG_FOLD_SUMMARY record "
            "for the verdict and count; a responder would open the raw "
            "stderr first - the exact wasted triage the record exists "
            "to prevent",
        )

    def test_runbook_teaches_the_drift_discriminator(self):
        self.assertRegex(
            self.runbook_text,
            TRIAGE_DISCRIMINATOR_RE,
            "the failure runbook's changelog-drift triage entry no "
            "longer names the drift verdict as this gate reddening the "
            "job; without the discriminator a responder cannot tell the "
            "fold gate's red from a suite failure",
        )

    def test_runbook_teaches_the_remedy(self):
        self.assertRegex(
            self.runbook_text,
            TRIAGE_REMEDY_RE,
            "the failure runbook's changelog-drift triage entry no "
            "longer teaches the mechanical fold remedy; a responder "
            "would hand-edit CHANGELOG.md instead of running the tested "
            "fold",
        )

    def test_triage_step_is_twenty_six(self):
        # The entry is the ladder's step 26 (after the twin-push step
        # 25). A renumbering that moves the entry must update this pin
        # in the same PR.
        self.assertRegex(
            self.runbook_text,
            re.compile(r"^26\. For a `Workflow failure: Validate Formulae`", re.MULTILINE),
            "the changelog-drift triage entry is no longer the ladder's "
            "step 26; update this pin in the same PR that renumbers the "
            "ladder",
        )


if __name__ == "__main__":
    unittest.main()
