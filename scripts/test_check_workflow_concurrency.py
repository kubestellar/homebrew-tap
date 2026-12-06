"""Tests for scripts/check_workflow_concurrency.py (push-concurrency gate)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_workflow_concurrency as gate

NO_PUSH = """\
name: demo
on:
  schedule:
    - cron: '0 6 * * 1'
permissions: read-all
jobs:
  build:
    runs-on: ubuntu-latest
"""

PUSH = """\
name: demo
on:
  push:
    branches: [main]
permissions: read-all
jobs:
  build:
    runs-on: ubuntu-latest
"""


def _with_concurrency(text: str, block: str) -> str:
    return text.replace("permissions: read-all\n", block, 1)


GOOD_GROUP = "concurrency:\n  group: demo-${{ github.ref }}\n  cancel-in-progress: true\n"


class PushTriggerTests(unittest.TestCase):
    def test_push_branches_trigger_counts(self):
        self.assertTrue(gate.push_triggers(PUSH))

    def test_non_push_trigger_is_ignored(self):
        self.assertFalse(gate.push_triggers(NO_PUSH))

    def test_workflow_without_on_block_is_ignored(self):
        self.assertFalse(gate.push_triggers("name: demo\npermissions: read-all\n"))

    def test_trigger_after_on_block_ended_is_not_a_trigger(self):
        # A two-space `push:` key that belongs to a later top-level block
        # (not `on:`) must not count as a push trigger.
        text = "name: demo\non:\n  schedule:\n    - cron: '0 6 * * 1'\nenv:\n  push: never\n"
        self.assertFalse(gate.push_triggers(text))

    def test_push_commented_out_is_not_a_trigger(self):
        text = "name: demo\non:\n  # push:\n  schedule:\n    - cron: '0 6 * * 1'\n"
        self.assertFalse(gate.push_triggers(text))


class ViolationTests(unittest.TestCase):
    def test_missing_group_is_reported(self):
        self.assertEqual(gate.concurrency_violations(PUSH), ["no concurrency group"])

    def test_good_group_passes(self):
        text = _with_concurrency(PUSH, GOOD_GROUP)
        self.assertEqual(gate.concurrency_violations(text), [])

    def test_group_without_cancel_in_progress_is_reported(self):
        text = _with_concurrency(PUSH, "concurrency:\n  group: demo-${{ github.ref }}\n")
        self.assertEqual(gate.concurrency_violations(text), ["no cancel-in-progress"])

    def test_cancel_in_progress_false_is_reported(self):
        text = _with_concurrency(PUSH, "concurrency:\n  group: demo\n  cancel-in-progress: false\n")
        self.assertEqual(gate.concurrency_violations(text), ["cancel-in-progress is not true"])

    def test_quoted_true_passes(self):
        text = _with_concurrency(PUSH, "concurrency:\n  group: demo\n  cancel-in-progress: \"true\"\n")
        self.assertEqual(gate.concurrency_violations(text), [])

    def test_block_ends_at_next_top_level_key(self):
        # A `cancel-in-progress` that belongs to a later block must not
        # satisfy the gate, and a `jobs:` key must end the scan.
        text = PUSH + GOOD_GROUP + "jobs:\n  build:\n    runs-on: ubuntu-latest\n"
        self.assertEqual(gate.concurrency_violations(text), [])


class RepoTests(unittest.TestCase):
    """Each test builds a throwaway repo tree via `_repo_with`."""

    def _repo_with(self, text: str, name: str = "demo.yml") -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        workflows = root / ".github/workflows"
        workflows.mkdir(parents=True)
        (workflows / name).write_text(text)
        return root

    def test_check_all_skips_non_push_workflow(self):
        root = self._repo_with(NO_PUSH)
        self.assertEqual(gate.check_all(root), [])

    def test_check_all_reports_file_and_problem(self):
        root = self._repo_with(PUSH)
        self.assertEqual(
            gate.check_all(root),
            [".github/workflows/demo.yml: no concurrency group (push-triggered workflows must cancel superseded runs)"],
        )

    def test_check_all_reads_yaml_extension_too(self):
        root = self._repo_with(PUSH, name="demo.yaml")
        self.assertEqual(len(gate.check_all(root)), 1)

    def test_main_exit_codes(self):
        root = self._repo_with(PUSH)
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.run_cli(["--root", str(root)]), 1)
        self.assertIn("workflow push-concurrency gate: FAIL", err.getvalue())
        root = self._repo_with(_with_concurrency(PUSH, GOOD_GROUP))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.run_cli(["--root", str(root)]), 0)
        self.assertIn("OK", out.getvalue())


if __name__ == "__main__":
    unittest.main()
