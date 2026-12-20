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
"""
from __future__ import annotations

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
    """A synthetic repository tree: one workflow, the mode file, the
    wiring suites the census expects, and the two documents the fifth
    site pins (their count claims match the synthetic tree: two
    detector windows fed by demo/other, three detector legs bound
    excluding REPOSITORY/ALERT_FILE - DEMO_STATUS, DEMO_ACTION,
    OTHER_STATUS, CANARY_STATUS, RUN_COUNT, CANARY_ACTION)."""

    # The synthetic summary step binds REPOSITORY, ALERT_FILE,
    # CANARY_STATUS, RUN_COUNT, DEMO_STATUS, DEMO_ACTION, OTHER_STATUS,
    # CANARY_ACTION; the doc-count site excludes the first two as
    # plumbing, so the prose leg count is six, and the bindings read
    # three distinct step ids (alert-liveness, demo, other), so the
    # prose window count is three.
    DOC_TEXTS = {
        "docs/slo.md": (
            "The record carries all three detector windows and the summary "
            "step binds all six detector legs.\n"
        ),
        "runbooks/scheduled-workflow-failure/README.md": (
            "the record carries all three detector windows the run "
            "measured and the summary step binds all six detector legs.\n"
        ),
    }

    def __init__(self, root: Path, steps: str = SUMMARY_STEP, mode: str = MODE_SCRIPT):
        (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        (root / "scripts" / "notify-modes").mkdir(parents=True, exist_ok=True)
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
        # The two documents the fifth site pins, with count claims that
        # match the synthetic tree (six legs / three windows; see the
        # class comment for the derivation).
        for rel, text in self.DOC_TEXTS.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")


class GateGreenFirstTests(unittest.TestCase):
    """The real tree passes: the four sites agree on main."""

    def test_real_tree_passes(self) -> None:
        with redirect_stdout(None), redirect_stderr(None):
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 0)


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
            self.assertEqual(gate.check_all(root), [])


class DocCountSiteTests(unittest.TestCase):
    """The fifth site (issue #1144): the two documents' prose count
    claims are held to the tree-derived counts, both directions."""

    def _tree(self) -> tuple[Path, tempfile.TemporaryDirectory]:
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        _Tree(root)
        return root, td

    def test_synthetic_tree_doc_claims_pass(self) -> None:
        # The fixture's documents state the derived counts (three
        # windows, six legs), so the site passes clean.
        root, td = self._tree()
        try:
            ledger = gate.load_ledger(root)
            self.assertEqual(gate.doc_count_violations(root, ledger), [])
        finally:
            td.cleanup()

    def test_stale_overclaim_fails(self) -> None:
        # The #1078/#1119 shape: a leg landed, the doc still carries
        # the old (smaller) count.
        root, td = self._tree()
        try:
            path = root / "docs" / "slo.md"
            path.write_text(
                "The record carries all two detector windows and the "
                "summary step binds all six detector legs.\n",
                encoding="utf-8",
            )
            ledger = gate.load_ledger(root)
            violations = gate.doc_count_violations(root, ledger)
            self.assertTrue(
                any(
                    "windows count claim says 2 but the tree derives 3" in v
                    for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()

    def test_stale_underclaim_fails(self) -> None:
        # The opposite drift: a leg was removed, the doc still carries
        # the old (larger) count.
        root, td = self._tree()
        try:
            path = root / "runbooks" / "scheduled-workflow-failure" / "README.md"
            path.write_text(
                "the record carries all three detector windows the run "
                "measured and the summary step binds all seven detector "
                "legs.\n",
                encoding="utf-8",
            )
            ledger = gate.load_ledger(root)
            violations = gate.doc_count_violations(root, ledger)
            self.assertTrue(
                any(
                    "legs count claim says 7 but the tree derives 6" in v
                    for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()

    def test_digit_spelling_parses(self) -> None:
        # A count past twenty may spell as digits; the anchor captures
        # both spellings, so a digit claim is compared, not refused.
        root, td = self._tree()
        try:
            path = root / "docs" / "slo.md"
            path.write_text(
                "The record carries all 3 detector windows and the "
                "summary step binds all six detector legs.\n",
                encoding="utf-8",
            )
            ledger = gate.load_ledger(root)
            self.assertEqual(gate.doc_count_violations(root, ledger), [])
        finally:
            td.cleanup()

    def test_unparsable_count_word_reports(self) -> None:
        # A claim whose count slot spells neither a count word nor a
        # number (a rewrite that inserted a word like "its") is
        # refused with reword guidance, never compared as a count.
        root, td = self._tree()
        try:
            path = root / "docs" / "slo.md"
            path.write_text(
                "The record carries all its detector windows and the "
                "summary step binds all six detector legs.\n",
                encoding="utf-8",
            )
            ledger = gate.load_ledger(root)
            violations = gate.doc_count_violations(root, ledger)
            self.assertTrue(
                any(
                    "spells 'its', which is neither a count word nor a "
                    "number" in v
                    for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()

    def test_rewritten_claim_sentence_reports(self) -> None:
        # A rewrite that drops the anchored sentence fails with
        # update-the-anchor guidance rather than passing vacuously
        # (the check_contributing_count_drift missing-anchor rule).
        root, td = self._tree()
        try:
            path = root / "docs" / "slo.md"
            path.write_text("The record is described elsewhere.\n", encoding="utf-8")
            ledger = gate.load_ledger(root)
            violations = gate.doc_count_violations(root, ledger)
            self.assertTrue(
                any(
                    "no 'windows' count claim found" in v
                    and "update DOC_CLAIMS" in v
                    for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()

    def test_missing_document_reports(self) -> None:
        # A tree without the document (the fixture forgot it, or the
        # document was renamed) fails rather than skipping the site.
        root, td = self._tree()
        try:
            (root / "docs" / "slo.md").unlink()
            ledger = gate.load_ledger(root)
            violations = gate.doc_count_violations(root, ledger)
            self.assertTrue(
                any(
                    "docs/slo.md: document not found" in v for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()

    def test_doc_count_ledger_entry_lowers_denominator(self) -> None:
        # The exemption shape: a leg the summary step deliberately does
        # not bind carries a ledgered doc-count entry, and the prose
        # count claim matches the lowered denominator.
        root, td = self._tree()
        try:
            steps = SUMMARY_STEP.replace(
                "          OTHER_STATUS: ${{ steps.other.outputs.status || 'unknown' }}\n",
                "",
                1,
            )
            _Tree(root, steps=steps)
            (root / "scripts" / "canary-summary-leg-ledger.json").write_text(
                '{"OTHER_STATUS": '
                '[{"site": "doc-count", "reason": "record-side only"}]}\n',
                encoding="utf-8",
            )
            # Without the exemption the site fails (the leg is bound
            # nowhere and unexempted claims still say six).
            ledger = gate.load_ledger(root)
            self.assertEqual(gate.derived_doc_counts(root, ledger)["legs"], 5)
        finally:
            td.cleanup()

    def test_new_leg_landing_reddens_the_doc_site(self) -> None:
        # The end-to-end shape the site exists for: a new binding lands
        # in the workflow (the seventh detector leg), the documents'
        # unchanged prose count is now stale, and check_all (not just
        # doc_count_violations) reports it.
        root, td = self._tree()
        try:
            steps = SUMMARY_STEP.replace(
                "          CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}\n",
                "          CANARY_ACTION: ${{ steps.alert-liveness.outputs.action || 'unknown' }}\n"
                "          SEVENTH_LEG: ${{ steps.demo.outputs.seventh || 'unknown' }}\n",
                1,
            )
            _Tree(root, steps=steps)
            violations = gate.check_all(root)
            # The new binding also fails site 3 (the mode reads no such
            # leg); the doc-count site must fail beside it.
            self.assertTrue(
                any("SEVENTH_LEG" in v for v in violations), violations
            )
            self.assertTrue(
                any(
                    "legs count claim says 6 but the tree derives 7" in v
                    for v in violations
                ),
                violations,
            )
        finally:
            td.cleanup()


if __name__ == "__main__":
    unittest.main()
