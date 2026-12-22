"""Tests for scripts/check_workflow_step_outputs.py (workflow step-output gate).

The gate exists because the class is live in this repository right now:
``alert-canary.yml``'s summary step has bound
``RUN_COUNT: ${{ steps.alert-liveness.outcome == 'success' &&
steps.alert-liveness.outputs.run_count || 'unknown' }}`` since the #971
wiring landed (586d3ce, 2026-12-11), the alert-liveness step has never
written a ``run_count`` output, and the binding's ``|| 'unknown'``
fallback converted the dead read into the literal ``unknown`` in the
step env on every canary run since - verified on the Dec-14 06:59 UTC
run's log (``RUN_COUNT: unknown`` in the step's env group, while the
record's ``run_count`` reads 72 only because the step's run block
re-queries the Actions API, a second authenticated query per run that
exists to paper over the dead hand-off). The gate also pins the two
shapes the tree carries beyond the plain single-line write: the
multi-line ``{ ... } >> "$GITHUB_OUTPUT"`` block (the weekly tally) and
the passthrough (a captured mode stdout appended through its variable,
the ``check-existing-issue`` contract).

Red-first against the real tree: the gate reports exactly one violation
on today's main - the ``run_count`` dead read - and nothing else, so
every other hand-off in every workflow (the 12 ``steps.*.outputs.*``
reads the tree carries) resolves. The suite's broken-tree cases hold
the other directions: a missing write, a missing ``id:``, a missing
step, a comment-line write (writes nothing), and a passthrough of a
mode that emits no literal key line.
"""
from __future__ import annotations

import io
import sys
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from shutil import copy as shutil_copy
from shutil import copytree as shutil_copytree

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_workflow_step_outputs as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

WORKFLOW = """\
name: demo
on:
  push:
jobs:
  canary:
    runs-on: ubuntu-latest
    steps:
{steps}
"""

# The mode script's relevant arm, extracted from the real contract: a
# synthetic tree needs it only when a passthrough case is exercised, so
# it is written by the helper that builds those trees.
MODE_SCRIPT = """\
#!/usr/bin/env bash
case "$1" in
  check-existing-issue)
    require REPOSITORY
    printf 'exists=true\\n'
    printf 'issue_number=%s\\n' "$existing"
    ;;
  silent-mode)
    require REPOSITORY
    echo "nothing with an equals key here"
    ;;
  nested-mode)
    case "$status" in
      pass)
        printf 'count=%s\\n' "$n"
        ;;
    esac
    ;;
  *)
    echo "unknown mode" >&2
    exit 1
    ;;
esac
"""


def _steps(*step_blocks: str) -> str:
    return "\n\n".join(step_blocks)


WRITER_STEP = """\
      - name: Write outputs
        id: writer
        run: |
          echo "count=3" >> "$GITHUB_OUTPUT"
          echo "status=clean" >> "$GITHUB_OUTPUT\""""

READER_STEP = """\
      - name: Read outputs
        env:
          COUNT: ${{ steps.writer.outputs.count || 'unknown' }}
          STATUS: ${{ steps.writer.outputs.status || 'unknown' }}
        run: |
          echo "$COUNT $STATUS\""""

BLOCK_WRITER_STEP = """\
      - name: Write tallies
        id: weekly
        run: |
          {
            echo "fresh=4"
            echo "stale=0"
            echo "error=0"
          } >> "$GITHUB_OUTPUT\""""

PASSTHROUGH_WRITER_STEP = """\
      - name: Check for existing open issue
        id: check
        run: |
          OUTPUT=$(scripts/workflow_failure_notify.sh check-existing-issue)
          printf '%s\\n' "$OUTPUT" >> "$GITHUB_OUTPUT\""""

PASSTHROUGH_READER_STEP = """\
      - name: Comment on existing issue
        if: steps.check.outputs.exists == 'true'
        env:
          NUMBER: ${{ steps.check.outputs.issue_number || '' }}
        run: |
          echo "$NUMBER\""""


class ParseTests(unittest.TestCase):
    """The extraction contracts on synthetic step bodies."""

    def test_single_line_writes_are_collected(self):
        self.assertEqual(
            gate.step_output_writes(WRITER_STEP), {"count", "status"}
        )

    def test_block_writes_are_collected(self):
        self.assertEqual(
            gate.step_output_writes(BLOCK_WRITER_STEP), {"fresh", "stale", "error"}
        )

    def test_comment_lines_contribute_nothing(self):
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          # echo \"count=3\" >> \"$GITHUB_OUTPUT\"\n"
            "          echo \"real=1\" >> \"$GITHUB_OUTPUT\"\n"
        )
        self.assertEqual(gate.step_output_writes(step), {"real"})

    def test_id_is_extracted(self):
        self.assertEqual(gate.STEP_ID_RE.findall(WRITER_STEP), ["writer"])

    def test_reads_are_extracted(self):
        reads = gate.step_output_reads(READER_STEP)
        self.assertIn(("writer", "count"), reads)
        self.assertIn(("writer", "status"), reads)
        self.assertEqual(len(reads), 2)

    def test_mode_arm_keys_extracts_emitted_keys(self):
        keys = gate._mode_arm_keys(MODE_SCRIPT)
        self.assertEqual(keys["check-existing-issue"], {"exists", "issue_number"})
        self.assertEqual(keys["silent-mode"], set())
        # The nested-mode arm pins the walker's depth tracking: the
        # emission inside the nested case credits the mode, and the
        # arm's own `;;` (at depth 0, after the nested case closed)
        # still closes the arm rather than leaking later arms' keys
        # into it.
        self.assertEqual(keys["nested-mode"], {"count"})

    def test_passthrough_write_credits_the_modes_keys(self):
        mode_keys = {"scripts/workflow_failure_notify.sh": gate._mode_arm_keys(MODE_SCRIPT)}
        self.assertEqual(
            gate.step_output_writes(PASSTHROUGH_WRITER_STEP, mode_keys),
            {"exists", "issue_number"},
        )

    def test_passthrough_of_a_keyless_mode_credits_nothing(self):
        step = PASSTHROUGH_WRITER_STEP.replace(
            "check-existing-issue", "silent-mode"
        )
        mode_keys = {"scripts/workflow_failure_notify.sh": gate._mode_arm_keys(MODE_SCRIPT)}
        self.assertEqual(gate.step_output_writes(step, mode_keys), set())

    def test_env_binding_is_not_a_step_output_read(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          PATH_HINT: ${{ env.HOME }}\n"
            "        run: |\n"
            "          echo hi\n"
        )
        self.assertEqual(gate.step_output_reads(step), set())


class _Tree:
    """A synthetic repository tree with one workflow and the mode script."""

    def __init__(self, root: Path, steps: str, with_mode_script: bool = True):
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "scripts").mkdir(parents=True)
        (root / ".github" / "workflows" / "demo.yml").write_text(
            WORKFLOW.format(steps=steps), encoding="utf-8"
        )
        if with_mode_script:
            (root / "scripts" / "workflow_failure_notify.sh").write_text(
                MODE_SCRIPT, encoding="utf-8"
            )


class CheckAllTests(unittest.TestCase):
    """The gate's violations, on synthetic trees."""

    def test_wired_handoff_passes_clean(self):
        steps = _steps(WRITER_STEP, READER_STEP)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, steps)
            self.assertEqual(gate.check_all(root), [])

    def test_block_write_handoff_passes_clean(self):
        reader = """\
      - name: Read tallies
        env:
          FRESH: ${{ steps.weekly.outputs.fresh || 'unknown' }}
        run: |
          echo "$FRESH\""""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(BLOCK_WRITER_STEP, reader))
            self.assertEqual(gate.check_all(root), [])

    def test_passthrough_handoff_passes_clean(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(PASSTHROUGH_WRITER_STEP, PASSTHROUGH_READER_STEP))
            self.assertEqual(gate.check_all(root), [])

    def test_missing_write_reports(self):
        # The #971 shape: the reader names a key the id's step never
        # writes; the `|| 'unknown'` fallback is what makes it silent
        # at run time.
        reader = """\
      - name: Read outputs
        env:
          RUN_COUNT: ${{ steps.writer.outputs.run_count || 'unknown' }}
        run: |
          echo "$RUN_COUNT\""""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(WRITER_STEP, reader))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("steps.writer.outputs.run_count", violations[0])
        self.assertIn("never writes 'run_count'", violations[0])

    def test_missing_id_reports(self):
        # The write exists but carries no `id:`: the reader cannot
        # reach it, so the read is dead.
        unmarked = WRITER_STEP.replace("        id: writer\n", "")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(unmarked, READER_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 2, violations)
        for v in violations:
            self.assertIn("no step of that workflow declares id 'writer'", v)

    def test_missing_step_reports(self):
        # A renamed or deleted step leaves its readers reading the
        # empty string; the message must name the id.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(READER_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 2, violations)
        for v in violations:
            self.assertIn("no step of that workflow declares id 'writer'", v)

    def test_commented_write_does_not_clear_the_read(self):
        writer = WRITER_STEP.replace(
            'echo "count=3" >> "$GITHUB_OUTPUT"',
            '# echo "count=3" >> "$GITHUB_OUTPUT"',
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(writer, READER_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("never writes 'count'", violations[0])

    def test_passthrough_of_keyless_mode_reports(self):
        writer = PASSTHROUGH_WRITER_STEP.replace(
            "check-existing-issue", "silent-mode"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _Tree(root, _steps(writer, PASSTHROUGH_READER_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 2, violations)
        for v in violations:
            self.assertIn("steps.check.outputs.", v)
        self.assertIn("steps.check.outputs.exists", violations[0])

    def test_empty_workflow_dir_is_clean(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github" / "workflows").mkdir(parents=True)
            self.assertEqual(gate.check_all(root), [])


class RepoTests(unittest.TestCase):
    """The real tree: the gate's coverage statement, both directions."""

    @staticmethod
    def _copy_broken_tree(broken: str) -> Path:
        """A temp tree: the real workflows, the run_count write removed.

        The per-mode split (#1077) means the copy must also carry
        scripts/notify-modes/, the per-mode files the dispatcher
        delegates to.
        """
        import tempfile

        td = tempfile.mkdtemp()
        root = Path(td)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "scripts").mkdir(parents=True)
        (root / ".github" / "workflows" / "alert-canary.yml").write_text(
            broken, encoding="utf-8"
        )
        for s in gate.MODE_SCRIPTS:
            shutil_copy(REPO_ROOT / s, root / s)
        for modes_name in ("notify-modes", "patrol-modes"):
            modes_dir = REPO_ROOT / "scripts" / modes_name
            if modes_dir.is_dir():
                shutil_copytree(modes_dir, root / "scripts" / modes_name)
        return root

    def test_real_tree_reports_exactly_the_run_count_dead_read(self):
        # Flipped by #1034's workflow half: the pre-fix tree carried
        # exactly one dead hand-off - the #971 wiring's run_count
        # binding, whose `|| 'unknown'` fallback the Dec-14 06:59 UTC
        # run's env group showed firing (RUN_COUNT: unknown) while the
        # step's re-query papered over it in the record. The workflow
        # half wrote run_count to the alert-liveness step's
        # $GITHUB_OUTPUT ahead of its measured-pass exit, so the real
        # tree is clean now and this test pins that clean state: any
        # future dead hand-off re-reddens it (and, once wired, the
        # actionlint step it mirrors).
        violations = gate.check_all(REPO_ROOT)
        self.assertEqual(violations, [], violations)

    def test_real_tree_with_the_write_removed_reports_the_dead_read(self):
        # The other direction, carried from the pre-fix shape: removing
        # EVERY run_count write from the alert-liveness step re-creates
        # the dead read (the step wrote the key on its measured-pass
        # branch only from #1034 until #1172 widened the write to the
        # alarm branch, so the removal must take both writes), so the
        # clean assertion above is the write doing its job rather than
        # the gate being blind to the workflow.
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        write_ahead = '            echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"\n'
        self.assertIn(write_ahead, text, "the run_count write must match the real workflow")
        broken = text.replace(write_ahead, "")
        broken = broken.replace(
            '          echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"\n', ""
        )
        self.assertNotEqual(broken, text, "the write removal must change the file")
        self.assertNotIn(
            'echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"',
            broken,
            "the removal must take every run_count write (the alarm "
            "branch's measured-zero write is #1172's; a removal that "
            "leaves it cannot test the dead-read direction)",
        )
        root = self._copy_broken_tree(broken)
        try:
            violations = gate.check_all(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(len(violations), 2, violations)
        self.assertTrue(
            all("steps.alert-liveness.outputs.run_count" in v for v in violations),
            violations,
        )

    def test_real_tree_run_count_write_covers_the_alarm_branch(self):
        # The #1082 branch-coverage class on the #1034 leg (issue
        # #1172): the step-output gate above verifies a read resolves
        # to SOME write and is green for a pass-branch-only write, so
        # it cannot see a key written on one measured branch and not
        # the other. The alert-liveness step measures its count on
        # BOTH exits (N on the measured pass, 0 on the stale window
        # the alarm branch files), and the canary-summary mode's
        # documented contract reads "0 for a stale window, N for a
        # healthy one, or the literal 'unknown' after a failed query"
        # - a stale window that reads run_count:unknown (the summary
        # binding's outcome gate routing the failure away from the
        # output) is exactly the leg the record cannot distinguish
        # "measured zero" from "query died" through. This pin holds
        # the write to the alarm branch: the run_count write must
        # appear in the step's text AFTER the `if [ "$COUNT" -gt 0 ]`
        # guard closes and BEFORE the alarm branch's filing begins
        # (the WORKFLOW_NAME assignment), i.e. on the measured-zero
        # path, not only inside the guard's pass branch.
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        write = '            echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"\n'
        guard_close = "          fi\n"
        alarm_start = '          WORKFLOW_NAME="Open Issue on Scheduled Workflow Failure"\n'
        self.assertIn(
            guard_close, text, "the alert-liveness step's `if` guard must match the real workflow"
        )
        self.assertIn(alarm_start, text, "the alarm branch's start must match the real workflow")
        # The pass-branch write (inside the guard) must exist...
        self.assertIn(write, text, "the pass-branch run_count write must exist")
        # ...and the alarm-branch write must exist between the guard's
        # close and the filing start: slice the window and require a
        # run_count write inside it.
        fi_index = text.index(guard_close) + len(guard_close)
        alarm_index = text.index(alarm_start, fi_index)
        alarm_window = text[fi_index:alarm_index]
        self.assertIn(
            'echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"',
            alarm_window,
            "the alert-liveness step's alarm branch (the stale window, "
            "COUNT=0 by construction) carries no run_count write "
            "between the guard's close and the filing: the write is "
            "pass-branch-only, the #1082 branch-coverage class issue "
            "#1172 filed - the stale window's record reads "
            "run_count:unknown where the canary-summary contract "
            "documents 0",
        )

    def test_real_tree_run_count_binding_has_no_outcome_gate(self):
        # The summary step's RUN_COUNT binding, the other half of
        # #1172: with the alarm branch writing its measured zero, the
        # binding's outcome gate (`outcome == 'success' && outputs...`)
        # would still route the stale window away from the output and
        # into the 'unknown' fallback - the exact sibling shape every
        # other count leg rejects (STUCK_RUN_COUNT, EVENT_CALLER_RUN_
        # COUNT all read `steps.<id>.outputs.<key> || 'unknown'` with
        # no outcome gate, because the dead-query arm dies under
        # bash -e before any write and needs no gate to read unknown).
        # This pin holds the ungated shape: the binding must read the
        # output directly with only the || 'unknown' fallback.
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        gated = (
            "RUN_COUNT: ${{ steps.alert-liveness.outcome == 'success' && "
            "steps.alert-liveness.outputs.run_count || 'unknown' }}"
        )
        ungated = (
            "RUN_COUNT: ${{ steps.alert-liveness.outputs.run_count || 'unknown' }}"
        )
        self.assertIn(ungated, text, "the summary step's RUN_COUNT binding must be the ungated sibling shape")
        self.assertNotIn(
            gated,
            text,
            "the summary step's RUN_COUNT binding carries the outcome "
            "gate the #971 wiring added: on the alarm branch the gate "
            "routes the measured zero into the 'unknown' fallback even "
            "though the step wrote it - drop the gate, the shape every "
            "sibling count leg carries",
        )

    def test_delegated_mode_file_missing_fails_loudly(self):
        # The per-mode split (#1077): a dispatcher that delegates to a mode
        # file the tree does not carry fails loudly instead of crediting
        # every mode with an empty key set (reads would resolve to nothing,
        # the vacuous-pass shape the gates exist to prevent).
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "scripts").mkdir(parents=True)
            (root / ".github" / "workflows" / "alert-canary.yml").write_text(
                (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            for s in gate.MODE_SCRIPTS:
                shutil_copy(REPO_ROOT / s, root / s)
            for modes_name in ("notify-modes", "patrol-modes"):
                modes_dir = REPO_ROOT / "scripts" / modes_name
                if modes_dir.is_dir():
                    shutil_copytree(modes_dir, root / "scripts" / modes_name)
            for p in (root / "scripts" / "notify-modes").glob("*.sh"):
                p.unlink()
            with self.assertRaises(FileNotFoundError):
                gate.script_mode_keys(root)

    def test_main_ok_path_when_tree_is_clean(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 0)
        self.assertIn("workflow step-output gate: OK", out.getvalue())

    def test_main_fail_path_prints_the_violation(self):
        # The fail path exercised on a mutated copy of the real tree
        # (every run_count write removed, the pre-#1034 shape - the
        # removal takes the alarm branch's #1172 write too, or the
        # remaining write clears the read and the fail path never
        # fires): main() exits 1 naming the banner and the dead read.
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        write_ahead = '            echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"\n'
        self.assertIn(write_ahead, text, "the run_count write must match the real workflow")
        broken = text.replace(write_ahead, "")
        broken = broken.replace(
            '          echo "run_count=$COUNT" >> "$GITHUB_OUTPUT"\n', ""
        )
        root = self._copy_broken_tree(broken)
        try:
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gate.main(["--root", str(root)]), 1)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertIn("workflow step-output gate: FAIL", err.getvalue())
        self.assertIn("steps.alert-liveness.outputs.run_count", err.getvalue())


class BranchCoverageTests(unittest.TestCase):
    """The gate's remaining branches, one test each."""

    def test_passthrough_helper_returns_none_without_redirect(self):
        # A write-shaped line with no $GITHUB_OUTPUT redirection resolves
        # no passthrough variable.
        self.assertIsNone(
            gate._passthrough_var_written('printf \'%s\n\' "$OUTPUT"')
        )

    def test_passthrough_helper_returns_none_without_quoted_var(self):
        # A redirection line whose left side is neither a printf of a
        # quoted variable nor an echo of one (a cat into the output file)
        # resolves no passthrough variable.
        self.assertIsNone(
            gate._passthrough_var_written('cat body.txt >> "$GITHUB_OUTPUT"')
        )

    def test_block_inner_non_echo_line_is_ignored(self):
        # A multi-line block may carry non-echo lines (a comment-free
        # arithmetic or assignment line); they write no key.
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          total=0\n"
            "          {\n"
            "          total=$((total + 1))\n"
            "          echo \"fresh=4\"\n"
            "          } >> \"$GITHUB_OUTPUT\"\n"
        )
        self.assertEqual(gate.step_output_writes(step), {"fresh"})

    def test_redirect_line_with_no_key_and_no_var_writes_nothing(self):
        # The `cat file >> "$GITHUB_OUTPUT"` shape: a redirection with
        # neither a literal key nor a resolvable passthrough variable.
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          cat body.txt >> \"$GITHUB_OUTPUT\"\n"
        )
        self.assertEqual(gate.step_output_writes(step), set())

    def test_unclosed_block_still_collects_its_echo_lines(self):
        # A block whose closing line never arrives (malformed, or EOF)
        # still credits the echo lines inside it: the walker does not
        # drop writes because the close is missing.
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          {\n"
            "          echo \"fresh=4\"\n"
        )
        self.assertEqual(gate.step_output_writes(step), {"fresh"})

    def test_capture_of_unknown_mode_contributes_nothing(self):
        # A capture naming a mode the script does not declare (a typo)
        # holds no keys, so a passthrough of it writes nothing.
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          OUTPUT=$(scripts/workflow_failure_notify.sh no-such-mode)\n"
            "          printf '%s\\n' \"$OUTPUT\" >> \"$GITHUB_OUTPUT\"\n"
        )
        mode_keys = {"scripts/workflow_failure_notify.sh": gate._mode_arm_keys(MODE_SCRIPT)}
        self.assertEqual(gate.step_output_writes(step, mode_keys), set())

    def test_passthrough_of_uncaptured_variable_writes_nothing(self):
        # A passthrough of a variable the step never captured (an env
        # var or a typo) writes nothing the gate can vouch for.
        step = (
            "      - name: s\n"
            "        id: writer\n"
            "        run: |\n"
            "          printf '%s\\n' \"$OUTPUT\" >> \"$GITHUB_OUTPUT\"\n"
        )
        mode_keys = {"scripts/workflow_failure_notify.sh": gate._mode_arm_keys(MODE_SCRIPT)}
        self.assertEqual(gate.step_output_writes(step, mode_keys), set())


if __name__ == "__main__":
    unittest.main()
