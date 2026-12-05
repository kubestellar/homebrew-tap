"""Tests for scripts/check_workflow_action_pins.py (action-pin gate)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_workflow_action_pins as gate

SHA_A = "3d3c42e5aac5ba805825da76410c181273ba90b1"
SHA_A_TYPO = "3d3c42e5aac5ba805825da76410c181275ba90b1"  # #842's 3->5 typo
SHA_B = "9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"

WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
jobs:
  first:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{sha_a} # v7.0.1
      - uses: ./.github/actions/local-thing
      - run: echo hi
"""


def _workflow(sha: str) -> str:
    return WORKFLOW.format(sha_a=sha)


class ParseTests(unittest.TestCase):
    def test_one_ref_per_action_collects_a_single_pin(self):
        self.assertEqual(gate.action_pins(_workflow(SHA_A)), {"actions/checkout": {SHA_A}})

    def test_two_refs_in_one_file_collect_both(self):
        text = _workflow(SHA_A) + _workflow(SHA_A_TYPO).split("on:\n", 1)[1]
        self.assertEqual(
            gate.action_pins(text),
            {"actions/checkout": {SHA_A, SHA_A_TYPO}},
        )

    def test_floating_tag_pins_are_ignored(self):
        # `@v7` and `@main` are a Scorecard finding, not a pin mismatch;
        # mixing them with SHAs must not fire this gate.
        self.assertEqual(gate.action_pins(_workflow("v7")), {})

    def test_local_action_without_ref_is_ignored(self):
        self.assertNotIn(
            "./.github/actions/local-thing", gate.action_pins(_workflow(SHA_A))
        )

    def test_inconsistent_pins_returns_only_multi_ref_actions(self):
        self.assertEqual(
            gate.inconsistent_pins({"actions/checkout": {SHA_A, SHA_A_TYPO}}),
            {"actions/checkout": {SHA_A, SHA_A_TYPO}},
        )
        self.assertEqual(gate.inconsistent_pins({"actions/checkout": {SHA_A}}), {})

    def test_reusable_workflow_call_is_collected(self):
        # `uses:` at job level (reusable workflow call) has the same
        # shape as a step `uses:`; a kubestellar/infra workflow pinned
        # two ways must fire like any action.
        text = (
            "jobs:\n"
            "  one:\n"
            f"    uses: kubestellar/infra/.github/workflows/reusable-x.yml@{SHA_A}\n"
            "  two:\n"
            f"    uses: kubestellar/infra/.github/workflows/reusable-x.yml@{SHA_B}\n"
        )
        self.assertEqual(
            gate.action_pins(text),
            {"kubestellar/infra/.github/workflows/reusable-x.yml": {SHA_A, SHA_B}},
        )


class RepoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".github/workflows").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name: str, sha: str) -> None:
        (self.root / ".github/workflows" / name).write_text(
            _workflow(sha), encoding="utf-8"
        )

    def test_typo_in_one_file_against_ten_others_is_reported(self):
        # The exact #842 shape: ten workflows pin the right SHA, one
        # workflow (with a single checkout use) pins a one-character
        # typo. Per-file consistency cannot see it; the repo-wide
        # aggregation must.
        for i in range(10):
            self._write(f"good{i}.yml", SHA_A)
        self._write("patrol.yml", SHA_A_TYPO)
        violations = gate.check_all(self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn("actions/checkout is pinned to 2 different SHAs", violations[0])
        self.assertIn(SHA_A_TYPO, violations[0])

    def test_consistent_repo_is_clean(self):
        for i in range(3):
            self._write(f"demo{i}.yml", SHA_A)
        self.assertEqual(gate.check_all(self.root), [])

    def test_different_actions_may_carry_different_shas(self):
        # The gate compares an action against itself, never against a
        # sibling action: dorny/paths-filter and actions/checkout pin
        # unrelated upstream commits and that is fine.
        self._write("one.yml", SHA_A)
        other = _workflow(SHA_B).replace("actions/checkout", "dorny/paths-filter")
        (self.root / ".github/workflows/two.yml").write_text(other, encoding="utf-8")
        self.assertEqual(gate.check_all(self.root), [])

    def test_empty_workflow_dir_is_clean(self):
        self.assertEqual(gate.check_all(self.root), [])

    def test_main_exit_codes(self):
        self._write("good.yml", SHA_A)
        self._write("patrol.yml", SHA_A_TYPO)
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--root", str(self.root)]), 1)
        self.assertIn("workflow action-pin gate: FAIL", err.getvalue())
        self.assertIn("#842", err.getvalue())
        (self.root / ".github/workflows/patrol.yml").unlink()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(self.root)]), 0)
        self.assertIn("OK", out.getvalue())


class RealRepoTests(unittest.TestCase):
    maxDiff = None

    def test_repository_workflows_are_pin_consistent(self):
        # The #842 fix: startup-failure-patrol.yml pins the same
        # actions/checkout SHA as every other workflow. Layout guard:
        # no collected pins means the glob or the parser went blind,
        # not a clean pass.
        root = Path(__file__).resolve().parent.parent
        pins = gate.repo_pins(root)
        self.assertIn("actions/checkout", pins, "no actions/checkout pin parsed; parser went blind?")
        self.assertTrue(pins, "no workflow pins collected; layout changed?")
        self.assertEqual(gate.check_all(root), [])


if __name__ == "__main__":
    unittest.main()
