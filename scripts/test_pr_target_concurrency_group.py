#!/usr/bin/env python3
"""Gate: a ``pull_request_target`` workflow's group must not key on ``github.ref``.

Implements the same-PR regression pin for the burst-cancel defect filed
in #1158. ``pr-verifier.yml``'s top-level concurrency group keyed on
``${{ github.ref }}`` (landed by #646), but for a ``pull_request_target``
event ``github.ref`` evaluates to the BASE branch ref (``refs/heads/main``),
not a per-PR ref: every PR in the repository therefore shared the single
group ``PR Verifier-refs/heads/main``, and with ``cancel-in-progress:
true`` any second PR whose run was created while an earlier PR's run was
in flight cancelled the earlier run - seven cross-PR cancellations
between 2026-10-05 and 2026-12-21, each dependabot multi-PR burst
cancelling the burst's other members before any step ran.

The fix keys the group on ``github.event.pull_request.number`` (the key
issue #645 originally recommended and ``copilot-automation.yml`` already
uses), which restores the intended per-PR supersession - for the SAME
PR, a newer ``edited``/``synchronize``/``reopened`` event still cancels
that PR's older run (#645's intent), while different PRs run
concurrently like the sibling ``pull_request`` workflows always did
(for that event class ``github.ref`` IS the per-PR merge ref, which is
why only the ``pull_request_target`` workflows carry the defect).

This suite scans every ``.github/workflows/*.yml`` file and fails when
a workflow that (a) declares a two-space-indented ``pull_request_target:``
trigger and (b) carries a top-level ``concurrency:`` block has a
``group:`` expression referencing ``github.ref``, so the substitution
cannot quietly return with the next concurrency group a PR adds.
Workflows with no concurrency block (``greetings.yml``, ``ai-fix.yml``,
``alert-canary.yml``) are out of scope: the rule constrains only files
that declare a group to key. Standard-library ``unittest`` only, same
discipline as ``scripts/check_workflow_concurrency.py`` and
``scripts/test_check_workflow_concurrency.py`` (the push-trigger
sibling of this class), discovered by ``.github/workflows/
validate-formulae.yml``'s unittest discovery.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

# `pull_request_target:` at exactly two spaces of indentation = a trigger
# key under `on:`, not a nested `types:` entry (the same regex shape
# scripts/test_pr_target_startup_failure_doc_drift.py uses).
PR_TARGET_TRIGGER_RE = re.compile(r"^  pull_request_target:", re.MULTILINE)
# A top-level key: column 0, no leading whitespace (the same top-level
# boundary scripts/check_workflow_concurrency.py uses to end a block).
TOP_LEVEL_RE = re.compile(r"^([A-Za-z_][\w-]*):\s*(?:#.*)?$")
# A property indented two spaces under `concurrency:`.
CONCURRENCY_PROP_RE = re.compile(r"^  ([A-Za-z_][\w-]*):")


def has_pr_target_trigger(text: str) -> bool:
    """True when the workflow's ``on:`` block lists ``pull_request_target``."""
    return bool(PR_TARGET_TRIGGER_RE.search(text))


def concurrency_group(text: str) -> str | None:
    """Return the top-level ``concurrency:`` block's ``group:`` value.

    ``None`` when the workflow declares no top-level ``concurrency:``
    block or the block carries no ``group:`` property. The scan ends at
    the next top-level key, matching the conservative line-based
    extraction style of ``scripts/check_workflow_concurrency.py``.
    """
    lines = text.splitlines()
    try:
        conc_idx = next(
            i for i, line in enumerate(lines) if re.match(r"^concurrency:", line)
        )
    except StopIteration:
        return None
    for line in lines[conc_idx + 1 :]:
        if TOP_LEVEL_RE.match(line):
            break  # the block ended at the next top-level key
        prop = CONCURRENCY_PROP_RE.match(line)
        if prop and prop.group(1) == "group":
            return line.split(":", 1)[1].strip()
    return None


def violations(root: Path) -> list[str]:
    """Human-readable per-file violations (empty = clean repo)."""
    problems: list[str] = []
    for path in sorted(root.glob("*.yml")) + sorted(root.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        if not has_pr_target_trigger(text):
            continue
        group = concurrency_group(text)
        if group is not None and "github.ref" in group:
            problems.append(
                f"{path.name}: pull_request_target group keys on github.ref "
                "(the base branch for this event class, so every PR shares "
                "one group and cancel-in-progress cancels across PRs; key on "
                "github.event.pull_request.number instead, issue #1158)"
            )
    return problems


# --- synthetic fixtures: the defect shape and the fixed shape -------------

_WORKFLOW_BODY = """\
name: demo
on:
  {trigger}:
    types: [opened, synchronize]
permissions: read-all
concurrency:
  group: ${{{{ github.workflow }}}}-${{{{ {group_key} }}}}
  cancel-in-progress: true
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
"""


def _workflow(trigger: str, group_key: str) -> str:
    """Render the demo workflow for a trigger/group-key pair.

    The defect and fixed shapes differ only in the group key (and the
    out-of-scope sibling differs only in the trigger class), so the
    fixtures are one parameterized body rather than four near-identical
    copies the jscpd ratchet (baseline 0) would reject.
    """
    return _WORKFLOW_BODY.format(trigger=trigger, group_key=group_key)


# The pre-fix pr-verifier.yml shape: github.ref keyed group on a
# pull_request_target trigger (#646's substitution, #1158's defect).
DEFECT_WORKFLOW = _workflow("pull_request_target", "github.ref")
# The fix: the per-PR key issue #645 recommended and
# copilot-automation.yml already uses.
FIXED_WORKFLOW = _workflow("pull_request_target", "github.event.pull_request.number")
# A pull_request workflow keyed on github.ref is immune: for that event
# class github.ref IS the per-PR merge ref, so the group is per-PR.
PULL_REQUEST_WORKFLOW = _workflow("pull_request", "github.ref")

NO_GROUP_WORKFLOW = """\
name: demo
on:
  pull_request_target:
    types: [opened]
permissions: read-all
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
"""

# A workflow that both triggers on pull_request_target and (in a separate
# top-level block) mentions github.ref: the group itself must be read
# from the concurrency block, not from the whole file.
PR_TARGET_WITH_REF_ELSEWHERE = """\
name: demo
on:
  pull_request_target:
    types: [opened]
permissions: read-all
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number }}
  cancel-in-progress: true
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - run: echo "ref is ${{ github.ref }}"
"""

# The concurrency block ends the file with no group property at all: the
# scan runs off the end and reports None, not a stale group.
BLOCK_ENDS_FILE_NO_GROUP = """\
name: demo
on:
  pull_request_target:
    types: [opened]
permissions: read-all
concurrency:
  cancel-in-progress: true
"""


class MechanismTests(unittest.TestCase):
    """The detector's pieces, red-first against the defect shape."""

    def test_defect_shape_is_a_violation(self):
        # The pre-fix pr-verifier.yml shape: red-first pin (this is the
        # exact body the #646 substitution produced).
        self.assertTrue(len(violations_from_text(DEFECT_WORKFLOW)) == 1)

    def test_fixed_shape_is_clean(self):
        self.assertEqual(violations_from_text(FIXED_WORKFLOW), [])

    def test_pull_request_workflow_is_out_of_scope(self):
        # github.ref IS per-PR for pull_request events; the rule only
        # constrains pull_request_target workflows.
        self.assertEqual(violations_from_text(PULL_REQUEST_WORKFLOW), [])

    def test_no_group_workflow_is_out_of_scope(self):
        # greetings.yml / ai-fix.yml / alert-canary.yml shape: the rule
        # constrains only files that declare a group to key.
        self.assertEqual(violations_from_text(NO_GROUP_WORKFLOW), [])

    def test_ref_mentioned_outside_the_group_is_clean(self):
        # The verdict must come from the concurrency block's group line,
        # not from a whole-file substring match.
        self.assertEqual(violations_from_text(PR_TARGET_WITH_REF_ELSEWHERE), [])

    def test_block_ending_file_without_group_reads_none(self):
        self.assertIsNone(concurrency_group(BLOCK_ENDS_FILE_NO_GROUP))

    def test_missing_concurrency_block_reads_none(self):
        self.assertIsNone(concurrency_group(NO_GROUP_WORKFLOW))

    def test_group_value_is_extracted_not_just_detected(self):
        # The scanner reads the actual expression, so a future key that
        # merely contains the substring (e.g. github.reference) is
        # judged on what it keys on.
        self.assertIn(
            "github.event.pull_request.number", concurrency_group(FIXED_WORKFLOW)
        )


def violations_from_text(text: str) -> list[str]:
    """Run ``violations`` over a throwaway directory holding one file."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "demo.yml").write_text(text, encoding="utf-8")
        return violations(root)


class RealRepoTests(unittest.TestCase):
    maxDiff = None

    def test_no_pr_target_workflow_groups_on_github_ref(self):
        # Layout guard: the repo carries pull_request_target workflows
        # today, so an empty workflow directory means the glob stopped
        # matching, not a clean pass.
        scanned = sorted(
            path.name
            for path in WORKFLOWS_DIR.glob("*.yml")
            if has_pr_target_trigger(path.read_text(encoding="utf-8"))
        )
        self.assertTrue(scanned, "no workflows scanned; repository layout changed?")
        problems = violations(WORKFLOWS_DIR)
        self.assertEqual(problems, [], msg="\n".join(problems))

    def test_pr_verifier_keys_on_the_pr_number(self):
        # The fix itself: pr-verifier.yml's group expression carries the
        # per-PR key #645 recommended and copilot-automation.yml already
        # uses, so a revert of the fix fails here even if the generic
        # scanner above were weakened.
        group = concurrency_group(
            (WORKFLOWS_DIR / "pr-verifier.yml").read_text(encoding="utf-8")
        )
        self.assertIsNotNone(group)
        self.assertIn("github.event.pull_request.number", group)
        self.assertNotIn("github.ref", group or "")

    def test_pr_verifier_keeps_cancel_in_progress(self):
        # #645's intent is preserved per-PR: a newer event on the SAME
        # PR must still supersede that PR's older run.
        text = (WORKFLOWS_DIR / "pr-verifier.yml").read_text(encoding="utf-8")
        lines = text.splitlines()
        conc_idx = next(i for i, line in enumerate(lines) if line == "concurrency:")
        block: list[str] = []
        for line in lines[conc_idx + 1 :]:
            if TOP_LEVEL_RE.match(line):
                break
            block.append(line)
        self.assertIn("  cancel-in-progress: true", block)


if __name__ == "__main__":
    unittest.main()
