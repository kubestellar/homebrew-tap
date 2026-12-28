"""Behavior tests for ``scripts/check_canary_summary_legs.py`` - the
leg-set derivation gate for the canary-summary record (issue #1117,
applying the console-kb#4315 ruling, the same drift-gate class as
console #25916).

The gate exists because the record's leg set is hand-assembled at four
lockstep sites - the mode's ``${LEG:-unknown}`` reads, the
``emit_ci_summary CANARY_SUMMARY`` key list, the summary step's
``env:`` map in ``alert-canary.yml``, and the per-leg wiring drift
suites - and nothing derived any of them from the others until this
gate. The landed history shows the half-landing shape the lockstep
allowed: #1019/#1020 and #1028/#1029 (action legs script-side with the
workflow half unwired), #978 (``PATROL_LIVENESS`` bound but never read),
and the event-caller legs landing record-side first (#1111) with the
wiring a PR later (#1112). The closest gate,
``check_workflow_mode_env.py``, checks only ``require``-declared vars
and is documented out of scope for optional-default legs - every
canary-summary leg is one.

The suite drives the gate on synthetic trees (the
``test_check_workflow_step_outputs.py`` convention: a minimal workflow
plus a minimal mode file, no copy of the real tree), plus one green-first
case against the real tree itself: the four sites agree there today (16
optional legs, 19 record keys with the two documented renames, 20
workflow bindings, six suite families), so the gate reports OK on main
and every violation below comes from the suite's own broken-tree cases.

The broken-tree cases hold all four sites in both directions plus the
exemption ledger:

1. a sixth leg landing in the mode but missing its record key,
2. a record key whose leg read was removed,
3. a leg missing its workflow env binding,
4. a workflow binding for a leg the mode does not read,
5. a leg family with no wiring suite,
6. a wiring suite for a family the mode no longer reads,
7. the ledger exempting a record-side-first leg from the sites it
   deliberately skips (the #1111 shape, the ruling's exemption).

``ProseIntegerSiteTests`` holds the fifth site (issue #1144): the two
documents a triager reads state the record's coverage as hand-
maintained integers ("carries all six detector windows", "binds all
eighteen detector legs"), and the class fired three times (#978,
#1078, #1119) before this gate derived them. The synthetic tree's
documents state the counts its summary step derives (three windows,
six bound legs), and each case breaks one side of that agreement: a
stale over-claim, an over-claim after a binding's removal (the
reverse direction), a rewritten-away claim sentence, an unmapped
integer word (digits), duplicate claims in one document, a new window
landing that moves the derived count, and a split-runbook page
renamed away. One case pins the reflow property itself: a cosmetic
re-wrap of the claim sentence must not fail the pin.

``RecordSideClauseSiteTests`` holds the sixth site (issue #1184): the
window integer counts wired windows only, so a record-side landing
(the #1173 stranded-check shape) moves no integer - this site pins the
"plus ... record-side legs" clause that names those families to the
families the derivation holds (read, unbound, ledgered), in both
directions. The pre-existing ledgered-exemption case grew the clause
with the site: an exemption that carries the docs is the recorded
decision; an exemption whose docs still count only the wired windows
is the drift PR #1173 shipped.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_canary_summary_legs as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

# A minimal mode file carrying the real shapes the gate parses: two leg
# families read through the shell-var layer, the two documented renames,
# one constant, and the required identity fields.
MODE_SCRIPT = """#!/usr/bin/env bash
# canary-summary mode (synthetic, for the gate tests)
demo_status="${DEMO_STATUS:-unknown}"
demo_action="${DEMO_ACTION:-unknown}"
other_status="${OTHER_STATUS:-unknown}"
case "$demo_action" in
  none|issue|comment|unknown) ;;
  *) exit 1 ;;
esac
emit_ci_summary CANARY_SUMMARY \\
  status:str="${CANARY_STATUS}" \\
  run_count:str="${RUN_COUNT}" \\
  demo_status:str="${demo_status}" \\
  demo_action:str="${demo_action}" \\
  other_status:str="${other_status}" \\
  window_hours="${WINDOW_HOURS:-24}" \\
  action:str="${CANARY_ACTION:-unknown}"
"""

# A minimal summary step binding every leg the mode reads (the green
# baseline the broken cases mutate).
SUMMARY_STEP = """      - name: Emit canary CI-observability summary
        if: always()
        env:
          REPOSITORY: kubestellar/homebrew-tap
          ALERT_FILE: scheduled-workflow-failure-issue.yml
          CANARY_STATUS: ${{ steps.alert-liveness.outcome }}
          RUN_COUNT: ${{ steps.alert-liveness.outputs.run_count || 'unknown' }}
          DEMO_STATUS: ${{ steps.demo.outputs.status || 'unknown' }}
          DEMO_ACTION: ${{ steps.demo.outputs.action || 'unknown' }}
          OTHER_STATUS: ${{ steps.other.outputs.status || 'unknown' }}
          CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}
        run: |
          scripts/workflow_failure_notify.sh canary-summary
"""

WORKFLOW = """name: Alert Canary
on:
  schedule:
    - cron: '30 6 * * *'
jobs:
  canary:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@1111111111111111111111111111111111111111 # v1
{steps}
"""


class _Tree:
    """A synthetic repository tree: one workflow, the mode file, and the
    wiring suites the census expects."""

    def __init__(self, root: Path, steps: str = SUMMARY_STEP, mode: str = MODE_SCRIPT):
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "scripts" / "notify-modes").mkdir(parents=True)
        (root / ".github" / "workflows" / "alert-canary.yml").write_text(
            WORKFLOW.format(steps=steps), encoding="utf-8"
        )
        (root / "scripts" / "notify-modes" / "canary-summary.sh").write_text(
            mode, encoding="utf-8"
        )
        # One wiring suite per leg family (demo -> demo, other -> other,
        # runwide -> CANARY_ACTION): the census baseline.
        for family in ("demo", "other", "runwide_action"):
            (
                root
                / "scripts"
                / f"test_canary_summary_{family}_wiring_doc_drift.py"
            ).write_text("# wiring suite\n", encoding="utf-8")
        # The docs the prose-integer site reads: the SLO entry and the
        # split runbook's pages, each carrying the two claims with the
        # counts the synthetic tree derives (three windows - alert-
        # liveness, demo, other - and six bound legs: the eight env
        # keys minus the two plumbing vars). The claims sit in their
        # own sentences so the anchors' quantifier requirement holds.
        # The SLO doc is the #1256 split directory: the synthetic
        # claims live on the split pages the same way the real ones
        # do, so the gate's page walk (not a single-file read) is
        # what the synthetic tree exercises.
        _write_slo_pages(root)
        runbook_dir = root / "runbooks" / "scheduled-workflow-failure"
        runbook_dir.mkdir(parents=True)
        (runbook_dir / "README.md").write_text(RUNBOOK_PAGE, encoding="utf-8")


# The synthetic documents' prose-integer claims, matched to the counts
# the synthetic summary step derives (three windows, six bound legs).
# The synthetic SLO entry text: the claims the prose-integer site
# reads, stated with the counts the synthetic tree derives (three
# windows, six bound legs). Every mutation case below rewrites this
# text and rebuilds the pages through synthetic_slo_pages().
SLO_DOC = (
    "# Synthetic SLO entry\n\n"
    "The record carries all three detector windows and the summary step\n"
    "binds all six detector legs, each leg defaulting to unknown.\n"
)


def synthetic_slo_pages(entry: str = SLO_DOC) -> dict[str, str]:
    """The #1256 split shape around a (possibly mutated) entry text.

    The claims live on the slo-core-targets page the gate's page walk
    reads, with an index page beside it, so the synthetic tree
    exercises the same page-walk read the real split carries.
    """
    return {
        "README.md": "# Synthetic SLO index\n",
        "slo-core-targets.md": entry,
    }


# The default pages the _Tree helper writes (the unmutated entry).
SLO_PAGES = synthetic_slo_pages()


def _write_slo_pages(
    root: Path, entry: str | dict[str, str] = SLO_DOC
) -> None:
    """Write the synthetic split pages under a synthetic tree root.

    ``entry`` is the entry text (str, wrapped in the split shape) or a
    full pages dict; ``exist_ok`` lets a caller overwrite the pages
    the ``_Tree`` helper already wrote.
    """
    pages = (
        synthetic_slo_pages(entry) if isinstance(entry, str) else entry
    )
    slo_dir = root / "docs" / "slo"
    slo_dir.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        (slo_dir / name).write_text(text, encoding="utf-8")

RUNBOOK_PAGE = """# Synthetic runbook page

Every canary run leaves a record, and the record
carries all three detector windows the run measured. The summary step
binds all six detector legs (the synthetic wiring half).
"""


class GateGreenFirstTests(unittest.TestCase):
    """The real tree passes: the four sites agree on main."""

    def test_real_tree_passes(self) -> None:
        with redirect_stdout(None), redirect_stderr(None):
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 0)


class ProseIntegerSiteTests(unittest.TestCase):
    """Site 5 (issue #1144): the docs' prose integers vs the derived counts.

    The synthetic tree derives three windows (alert-liveness, demo,
    other) and six bound legs (eight env keys minus the two plumbing
    vars), and both synthetic documents state exactly those integers.
    Each case below breaks exactly one side of that agreement.
    """

    def _check(self, slo: str | dict[str, str] | None = None,
               runbook: str = RUNBOOK_PAGE,
               steps: str = SUMMARY_STEP) -> list[str]:
        # slo is the synthetic entry text (str) or a full pages dict;
        # None means the unmutated pages. A fresh copy each call so a
        # mutation in one test cannot leak into the next.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, steps)
            pages = synthetic_slo_pages(slo) if isinstance(slo, str) else (
                {k: v for k, v in (slo or SLO_PAGES).items()}
            )
            _write_slo_pages(root, pages)
            runbook_dir = root / "runbooks" / "scheduled-workflow-failure"
            (runbook_dir / "README.md").write_text(runbook, encoding="utf-8")
            return gate.check_all(root)

    def test_agreeing_docs_pass_clean(self) -> None:
        self.assertEqual(self._check(), [])

    def test_stale_overclaim_fails(self) -> None:
        # The #1078/#1119 shape: legs landed, the doc integer did not
        # move. The window claim stays three; the legs claim states an
        # integer below the derived six.
        slo = SLO_DOC.replace(
            "binds all six detector legs", "binds all five detector legs", 1
        )
        violations = self._check(slo=slo)
        self.assertTrue(
            any(
                "docs/slo/" in v and "bound detector legs" in v
                and "five (5)" in v and "derives 6" in v
                for v in violations
            ),
            violations,
        )

    def test_underclaim_after_leg_removal_fails(self) -> None:
        # The reverse direction: a binding removed from the summary
        # step's env map (the derived count drops) while the doc still
        # states the old integer - an over-claim on a smaller record.
        steps = SUMMARY_STEP.replace(
            "          OTHER_STATUS: ${{ steps.other.outputs.status || 'unknown' }}\n",
            "",
            1,
        )
        violations = self._check(steps=steps)
        # The doc integers (three windows, six legs) now over-claim a
        # tree that derives two windows and five legs.
        self.assertTrue(
            any(
                "detector windows" in v and "three (3)" in v and "derives 2" in v
                for v in violations
            ),
            violations,
        )
        self.assertTrue(
            any(
                "bound detector legs" in v and "six (6)" in v and "derives 5" in v
                for v in violations
            ),
            violations,
        )

    def test_missing_claim_sentence_fails(self) -> None:
        # A rewrite that drops the claim sentence entirely: the anchor
        # finds nothing and the gate says so with update-the-anchor
        # guidance instead of silently passing.
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step\n"
            "binds all six detector legs, each leg defaulting to unknown.",
            "The record covers the detector windows and the step binds the\n"
            "detector legs.",
            1,
        )
        violations = self._check(slo=slo)
        self.assertTrue(
            any(
                "docs/slo/" in v and "no 'detector windows' prose-integer claim" in v
                for v in violations
            ),
            violations,
        )
        self.assertTrue(
            any(
                "docs/slo/" in v and "no 'bound detector legs' prose-integer claim" in v
                for v in violations
            ),
            violations,
        )

    def test_unknown_integer_word_fails(self) -> None:
        # A claim restated with digits ("all 6") or an unmapped word:
        # the capture takes it, WORD_TO_INT rejects it, and the message
        # names the restatement rule rather than reading as a dropped
        # claim.
        runbook = RUNBOOK_PAGE.replace(
            "binds all six detector legs", "binds all 6 detector legs", 1
        )
        violations = self._check(runbook=runbook)
        self.assertTrue(
            any(
                "integer word" in v and "'6'" in v for v in violations
            ),
            violations,
        )

    def test_duplicate_claims_in_one_doc_fail(self) -> None:
        # Two claims of the same count in one document: the record's
        # coverage is stated once per document, and two statements can
        # disagree with each other even when one matches.
        slo = SLO_DOC.replace(
            "binds all six detector legs, each leg defaulting to unknown.",
            "binds all six detector legs, each leg defaulting to unknown.\n"
            "Again: the step binds all six detector legs.",
            1,
        )
        violations = self._check(slo=slo)
        self.assertTrue(
            any(
                "2 'bound detector legs' claims found" in v for v in violations
            ),
            violations,
        )

    def test_reflowed_claim_still_matches(self) -> None:
        # A cosmetic re-wrap of the doc (the claim sentence re-broken
        # across lines, wording unchanged) must not fail the pin: the
        # anchors are whitespace-flexible, the lib_wiring_doc_drift
        # reflow_safe convention.
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step\n"
            "binds all six detector legs, each leg defaulting to unknown.",
            "The record carries all three\ndetector windows and the summary step binds\nall six detector legs, each\nleg defaulting to unknown.",
            1,
        )
        self.assertEqual(self._check(slo=slo), [])

    def test_new_window_landing_needs_doc_integer(self) -> None:
        # The full incident shape: a seventh binding feeding from a new
        # step id lands in the env map (the derived window count moves
        # to four) and the docs must move in the same PR.
        steps = SUMMARY_STEP.replace(
            "          CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}\n",
            "          CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}\n"
            "          FOURTH_STATUS: ${{ steps.fourth.outputs.status || 'unknown' }}\n",
            1,
        )
        violations = self._check(steps=steps)
        for doc in ("docs/slo/", "runbooks/scheduled-workflow-failure/"):
            self.assertTrue(
                any(
                    doc in v and "detector windows" in v
                    and "derives 4" in v
                    for v in violations
                ),
                violations,
            )

    def test_runbook_page_rename_reads_as_missing_anchor(self) -> None:
        # The runbook is a split directory; a page renamed away (the
        # #1047 shape changing again) reads as empty text, so the claim
        # on that page fails as a missing anchor rather than crashing.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root)
            (root / "runbooks" / "scheduled-workflow-failure" / "README.md").unlink()
            violations = gate.check_all(root)
            self.assertTrue(
                any(
                    "no 'detector windows' prose-integer claim" in v
                    for v in violations
                ),
                violations,
            )


class RecordSideClauseSiteTests(unittest.TestCase):
    """Site 6 (issue #1184): the docs' record-side clause vs the derived
    record-side families.

    The synthetic tree's baseline holds NO record-side families (every
    leg the mode reads is wired), so the baseline documents carry no
    clause - and the first case below adds one, the #1173 shape: a leg
    family landing record-side (ledgered exemption, no env binding)
    while the docs still count only the wired windows.
    """

    def _tree(
        self, slo: str | dict[str, str] | None = None,
        runbook: str = RUNBOOK_PAGE,
        mode: str = MODE_SCRIPT, steps: str = SUMMARY_STEP,
        ledger: dict | None = None,
    ) -> list[str]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, steps, mode)
            pages = synthetic_slo_pages(slo) if isinstance(slo, str) else (
                {k: v for k, v in (slo or SLO_PAGES).items()}
            )
            _write_slo_pages(root, pages)
            runbook_dir = root / "runbooks" / "scheduled-workflow-failure"
            (runbook_dir / "README.md").write_text(runbook, encoding="utf-8")
            if ledger is not None:
                (root / "scripts" / "canary-summary-leg-ledger.json").write_text(
                    json.dumps(ledger), encoding="utf-8"
                )
            return gate.check_all(root)

    def _record_side_tree(self, slo: str, runbook: str) -> list[str]:
        """A tree whose OTHER_* legs land record-side (unbound, ledgered)."""
        steps = SUMMARY_STEP.replace(
            "          OTHER_STATUS: ${{ steps.other.outputs.status || 'unknown' }}\n",
            "",
            1,
        )
        ledger = {
            "OTHER_STATUS": [
                {"site": "workflow-env", "reason": "record-side first"}
            ]
        }
        return self._tree(
            slo=slo, runbook=runbook, steps=steps, ledger=ledger
        )

    def test_wired_baseline_needs_no_clause(self) -> None:
        # No record-side families: the baseline documents carry no
        # clause and the tree passes clean.
        self.assertEqual(self._tree(), [])

    def test_stale_clause_without_families_fails(self) -> None:
        # The reverse direction: every family's workflow half landed
        # (the exemption retired) but a document still names one.
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "demo window's record-side legs and the summary step",
            1,
        )
        violations = self._tree(slo=slo)
        self.assertTrue(
            any(
                "docs/slo/" in v and "no record-side window family" in v
                for v in violations
            ),
            violations,
        )

    def test_record_side_family_without_clause_fails(self) -> None:
        # The #1173 shape: the legs landed record-side, the window
        # claim still counts only wired windows and names nothing.
        violations = self._record_side_tree(
            slo=SLO_DOC, runbook=RUNBOOK_PAGE
        )
        for doc in ("docs/slo/", "runbooks/scheduled-workflow-failure/"):
            self.assertTrue(
                any(
                    doc in v and "record-side window families (other)" in v
                    for v in violations
                ),
                violations,
            )

    def test_clause_naming_the_family_passes(self) -> None:
        # The fixed shape: the window claim names the record-side
        # family beside its wired count, in both documents.
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "other window's record-side legs and the summary step",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus "
            "the other window's record-side legs.",
            1,
        )
        # Site 3's ledgered exemption keeps the unbound leg out of the
        # env-map violations, so the only difference from clean is the
        # docs: both name the family, so no violation names either doc.
        violations = self._record_side_tree(slo=slo, runbook=runbook)
        self.assertFalse(
            any("record-side" in v for v in violations),
            violations,
        )

    def test_clause_naming_the_wrong_family_fails(self) -> None:
        # A clause that names a family the derivation does not hold:
        # the stale-name arm (a landed workflow half or a retired
        # exemption left the name behind).
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "demo window's record-side legs and the summary step",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus "
            "the demo window's record-side legs.",
            1,
        )
        violations = self._record_side_tree(slo=slo, runbook=runbook)
        for doc in ("docs/slo/", "runbooks/scheduled-workflow-failure/"):
            self.assertTrue(
                any(
                    doc in v and "omits" in v and "other" in v
                    for v in violations
                ),
                violations,
            )
            self.assertTrue(
                any(
                    doc in v and "no longer holds" in v and "demo" in v
                    for v in violations
                ),
                violations,
            )

    def test_reflowed_clause_still_matches(self) -> None:
        # A cosmetic re-wrap of the clause (line breaks inside the
        # sentence, wording unchanged) must not fail the pin.
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the\n"
            "other window's\nrecord-side legs and the summary step",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus\n"
            "the other window's record-side legs.",
            1,
        )
        violations = self._record_side_tree(slo=slo, runbook=runbook)
        self.assertFalse(
            any("record-side" in v for v in violations),
            violations,
        )

    def test_duplicate_clauses_in_one_doc_fail(self) -> None:
        # Two clauses in one document: the record-side families are
        # stated once per document, and two clauses can disagree with
        # each other even when one is right (the prose-integer site's
        # duplicate-claim rule, applied to the clause).
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "other window's record-side legs and the summary step\n"
            "binds all six detector legs. Again: plus the other "
            "window's record-side legs.",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus "
            "the other window's record-side legs.",
            1,
        )
        violations = self._record_side_tree(slo=slo, runbook=runbook)
        self.assertTrue(
            any(
                "docs/slo/" in v and "2 'record-side legs' clauses" in v
                for v in violations
            ),
            violations,
        )

    def test_unmapped_prefix_falls_back_to_family_token(self) -> None:
        # A record-side family whose prefix the name map does not
        # carry: the fallback derives the hyphenated census token, so
        # the docs' clause can name it without the map growing first
        # (the map exists for spellings the tokens cannot derive, the
        # WEEKLY -> weekly-stale shape; a token-shaped window like
        # OTHER_STATUS -> "other" needs no entry).
        # OTHER_STATUS is the unmapped shape: its family token is
        # "other", and the clause names "the other window's".
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "other window's record-side legs and the summary step",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus "
            "the other window's record-side legs.",
            1,
        )
        violations = self._record_side_tree(slo=slo, runbook=runbook)
        # The family derives as "other" (the fallback), the clause
        # names "other", so no record-side violation fires - the
        # fallback path resolving a name the map does not hold.
        self.assertFalse(
            any("record-side" in v for v in violations),
            violations,
        )

    def test_mapped_prefix_uses_the_window_name_map(self) -> None:
        # The mapped shape (STRANDED_CHECK -> stranded-check, the
        # #1173 landing's real spelling): a record-side family whose
        # prefix the name map carries must resolve through the map,
        # not the family-token fallback, so the docs' clause names the
        # window ("stranded-check") the map holds - the true-path
        # complement of the unmapped case above, added when the
        # stranded-check wiring retired the real tree's only
        # record-side family and with it the real-tree pass that
        # exercised this arc.
        mode = MODE_SCRIPT.replace(
            'other_status="${OTHER_STATUS:-unknown}"',
            'other_status="${OTHER_STATUS:-unknown}"\n'
            'stranded_check_status="${STRANDED_CHECK_STATUS:-unknown}"',
            1,
        ).replace(
            '  other_status:str="${other_status}" \\',
            '  other_status:str="${other_status}" \\\n'
            '  stranded_check_status:str="${stranded_check_status}" \\',
            1,
        )
        ledger = {
            "STRANDED_CHECK_STATUS": [
                {"site": "workflow-env", "reason": "record-side first"}
            ]
        }
        slo = SLO_DOC.replace(
            "The record carries all three detector windows and the summary step",
            "The record carries all three detector windows plus the "
            "stranded-check window's record-side legs and the summary step",
            1,
        )
        runbook = RUNBOOK_PAGE.replace(
            "carries all three detector windows the run measured.",
            "carries all three detector windows the run measured plus "
            "the stranded-check window's record-side legs.",
            1,
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, SUMMARY_STEP, mode)
            _write_slo_pages(root, slo)
            (root / "runbooks" / "scheduled-workflow-failure" / "README.md").write_text(
                runbook, encoding="utf-8"
            )
            (root / "scripts" / "canary-summary-leg-ledger.json").write_text(
                json.dumps(ledger), encoding="utf-8"
            )
            violations = gate.check_all(root)
            self.assertFalse(
                any("record-side" in v for v in violations),
                violations,
            )




class CheckAllTests(unittest.TestCase):
    """The gate's violations, on synthetic trees."""

    def _check(self, steps: str = SUMMARY_STEP, mode: str = MODE_SCRIPT) -> list[str]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, steps, mode)
            return gate.check_all(root)

    def test_agreeing_tree_passes_clean(self) -> None:
        self.assertEqual(self._check(), [])

    def test_leg_missing_its_record_key_fails(self) -> None:
        # A sixth leg landing in the mode without its record key: the
        # read exists, the emission does not.
        mode = MODE_SCRIPT.replace(
            'other_status="${OTHER_STATUS:-unknown}"',
            'other_status="${OTHER_STATUS:-unknown}"\n'
            'sixth_status="${SIXTH_STATUS:-unknown}"',
            1,
        )
        violations = self._check(mode=mode)
        self.assertTrue(
            any("SIXTH_STATUS" in v and "record" in v for v in violations),
            violations,
        )

    def test_record_key_without_a_leg_read_fails(self) -> None:
        # A record key whose leg read was removed: the emission names a
        # shell var nothing assigns from an env leg.
        mode = MODE_SCRIPT.replace(
            '  other_status:str="${other_status}" \\\n', "", 1
        ).replace('  other_status="${OTHER_STATUS:-unknown}"\n', "", 1)
        violations = self._check(mode=mode)
        self.assertTrue(
            any("'other_status'" in v for v in violations), violations
        )

    def test_leg_missing_its_workflow_binding_fails(self) -> None:
        steps = SUMMARY_STEP.replace(
            "          DEMO_STATUS: ${{ steps.demo.outputs.status || 'unknown' }}\n",
            "",
            1,
        )
        violations = self._check(steps=steps)
        self.assertTrue(
            any("DEMO_STATUS" in v and "summary step" in v for v in violations),
            violations,
        )

    def test_workflow_binding_without_a_leg_read_fails(self) -> None:
        steps = SUMMARY_STEP.replace(
            "          DEMO_STATUS: ${{ steps.demo.outputs.status || 'unknown' }}\n",
            "          DEMO_STATUS: ${{ steps.demo.outputs.status || 'unknown' }}\n"
            "          GHOST_LEG: ${{ steps.demo.outputs.ghost || 'unknown' }}\n",
            1,
        )
        violations = self._check(steps=steps)
        self.assertTrue(
            any("GHOST_LEG" in v for v in violations), violations
        )

    def test_leg_family_without_a_wiring_suite_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root)
            (root / "scripts" / "test_canary_summary_demo_wiring_doc_drift.py").unlink()
            violations = gate.check_all(root)
            self.assertTrue(
                any("demo" in v and "wiring drift suite" in v for v in violations),
                violations,
            )

    def test_wiring_suite_without_a_leg_family_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root)
            (
                root
                / "scripts"
                / "test_canary_summary_removed_family_wiring_doc_drift.py"
            ).write_text("# orphan suite\n", encoding="utf-8")
            violations = gate.check_all(root)
            self.assertTrue(
                any("removed_family" in v for v in violations), violations
            )

    def test_mode_without_an_emit_call_reports(self) -> None:
        # The emission line removed entirely: every leg loses its record
        # key at once (a mangled merge, not a per-leg landing).
        mode = MODE_SCRIPT.replace(
            'emit_ci_summary CANARY_SUMMARY \\\n', '# no emission\n', 1
        ).replace('  status:str="${CANARY_STATUS}" \\\n', '', 1)
        violations = self._check(mode=mode)
        self.assertTrue(violations)

    def test_tree_without_a_summary_step_reports(self) -> None:
        # The workflow loses the canary-summary invocation: every leg
        # loses its workflow binding at once.
        steps = SUMMARY_STEP.replace(
            "          scripts/workflow_failure_notify.sh canary-summary", "# gone"
        )
        violations = self._check(steps=steps)
        self.assertTrue(
            any("summary step" in v for v in violations), violations
        )

    def test_main_returns_one_and_prints_guidance(self) -> None:
        # The CLI halves: a broken tree exits 1 through main() with the
        # guidance line on stderr, the green tree exits 0 with OK.
        import io

        mode = MODE_SCRIPT.replace(
            'other_status="${OTHER_STATUS:-unknown}"',
            'other_status="${OTHER_STATUS:-unknown}"\n'
            'sixth_status="${SIXTH_STATUS:-unknown}"',
            1,
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, mode=mode)
            err = io.StringIO()
            with redirect_stderr(err):
                code = gate.main(["--root", str(root)])
            self.assertEqual(code, 1)
            self.assertIn("leg derivation gate: FAIL", err.getvalue())
            self.assertIn("kb#4315", err.getvalue())

    def test_main_green_tree_prints_ok(self) -> None:
        import io

        out = io.StringIO()
        with redirect_stdout(out):
            code = gate.main(["--root", str(REPO_ROOT)])
        self.assertEqual(code, 0)
        self.assertIn("leg derivation gate: OK", out.getvalue())

    def test_emitted_key_from_an_unread_var_fails(self) -> None:
        # A record key whose source var nothing assigns: a hand-edited
        # emission naming a var that exists nowhere else.
        mode = MODE_SCRIPT.replace(
            '  other_status:str="${other_status}" \\',
            '  ghost_key:str="${ghost_value}" \\\n'
            '  other_status:str="${other_status}"',
            1,
        )
        violations = self._check(mode=mode)
        self.assertTrue(
            any("'ghost_key'" in v for v in violations), violations
        )

    def test_non_leg_control_var_is_skipped(self) -> None:
        # A control var the mode reads with an unknown default but the
        # record deliberately does not carry (NON_LEG_VARS): the gate
        # skips it rather than demanding a record key. Patched into the
        # module for the test because the set is empty on the real tree
        # (no control vars today).
        mode = MODE_SCRIPT.replace(
            'other_status="${OTHER_STATUS:-unknown}"',
            'other_status="${OTHER_STATUS:-unknown}"\n'
            'ctrl="${CTRL_VAR:-unknown}"',
            1,
        )
        with unittest.mock.patch.object(gate, "NON_LEG_VARS", {"CTRL_VAR"}):
            violations = self._check(mode=mode)
        self.assertEqual(violations, [])

    def test_family_keyed_ledger_entry_exempts(self) -> None:
        # The ledger may key its wiring-suite exemption by the family
        # token (the census's own key) instead of the leg var.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root)
            (root / "scripts" / "test_canary_summary_demo_wiring_doc_drift.py").unlink()
            (root / "scripts" / "canary-summary-leg-ledger.json").write_text(
                '{"demo": [{"site": "wiring-suite", "reason": "family keyed"}]}\n',
                encoding="utf-8",
            )
            self.assertEqual(gate.check_all(root), [])

    def test_emit_only_leg_without_assignment_reports(self) -> None:
        # A leg read only inside the emission line (no shell-var
        # assignment, no rename, not required): the key_by_leg lookup
        # misses and the gate reports it rather than crashing or
        # skipping silently.
        mode = MODE_SCRIPT.replace(
            '  action:str="${CANARY_ACTION:-unknown}"',
            '  action:str="${CANARY_ACTION:-unknown}"\n'
            '  raw_leg:str="${RAW_LEG:-unknown}"',
            1,
        )
        violations = self._check(mode=mode)
        self.assertTrue(
            any(
                "RAW_LEG" in v and "maps it to a record key" in v
                for v in violations
            ),
            violations,
        )

    def test_ledgered_exemption_carries(self) -> None:
        # The #1111 shape: a leg whose guards and record key land while
        # the workflow binding and wiring suite wait. The ledger records
        # the decision with a reason per skipped site, and the gate
        # passes while the exemption stands.
        mode = MODE_SCRIPT.replace(
            'other_status="${OTHER_STATUS:-unknown}"',
            'other_status="${OTHER_STATUS:-unknown}"\n'
            'sixth_status="${SIXTH_STATUS:-unknown}"',
            1,
        ).replace(
            '  action:str="${CANARY_ACTION:-unknown}"',
            '  action:str="${CANARY_ACTION:-unknown}"\n'
            '  sixth_status:str="${sixth_status}"',
            1,
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, mode=mode)
            self.assertTrue(gate.check_all(root))
            (root / "scripts" / "canary-summary-leg-ledger.json").write_text(
                '{"SIXTH_STATUS": ['
                '{"site": "workflow-env", "reason": "record-side first"}, '
                '{"site": "wiring-suite", "reason": "wiring half pending"}'
                "]}\n",
                encoding="utf-8",
            )
            # Site 6 (issue #1184): the ledgered record-side family must
            # be NAMED in both documents' window claims, not only
            # exempted - the clause the docs carry beside the wired
            # count. The pre-#1184 shape of this case (exemption alone,
            # docs untouched) is the drift PR #1173 shipped; the ledger
            # carries it, the docs do not.
            _write_slo_pages(
                root,
                SLO_DOC.replace(
                    "The record carries all three detector windows and the "
                    "summary step",
                    "The record carries all three detector windows plus the "
                    "sixth window's record-side legs and the summary step",
                    1,
                ),
            )
            runbook_dir = root / "runbooks" / "scheduled-workflow-failure"
            (runbook_dir / "README.md").write_text(
                RUNBOOK_PAGE.replace(
                    "carries all three detector windows the run measured.",
                    "carries all three detector windows the run measured "
                    "plus the sixth window's record-side legs.",
                    1,
                ),
                encoding="utf-8",
            )
            self.assertEqual(gate.check_all(root), [])


if __name__ == "__main__":
    unittest.main()
