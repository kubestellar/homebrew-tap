"""Tests for scripts/check_workflow_mode_env.py (workflow mode-env gate).

The gate exists because the class has fired in this repository (#989's
class record): a workflow step invokes a mode of
``scripts/workflow_failure_notify.sh`` or ``scripts/startup_failure_patrol.sh``,
the mode's ``require`` list reads env vars the step never binds, and the mode
refuses at run time on the branch that reaches it - twice found only by a
reddened scheduled run after merge (#982's credential-less re-query, #983's
never-exported ``WEEKLY_FILE``). A third instance shows the shape is easy to
write by accident: both canary liveness steps' body modes require
``GITHUB_SERVER_URL``/``GITHUB_RUN_ID`` with no binding - runner defaults,
so that one would never refuse at run time (the gate's runner-default set
keeps it out of the report; a ``require`` outside that set still reports).
The mode suites pin the script's contract by exporting the env themselves
and the wiring suites pin named per-step facts, so nothing compares the
mode's declared requires against what each invoking step supplies; this
gate does exactly that comparison, the same discipline the four sibling
workflow gates (timeouts, concurrency, action pins, path filters) enforce
for their classes.

Red-first against the real tree: before the runner-default set, the gate's
``check_all`` on this repository reported exactly the four alert-canary.yml
bindings (the two liveness steps x two runner-default URL vars) and nothing
else. Those four were review's false-positive finding - GitHub Actions sets
both vars on every step - so the corrected statement, held as a test, is
zero violations on today's tree, and the suite's broken-tree case (a real
``missing required env var`` shape, ``WEEKLY_FILE``) holds the other
direction: the gate still catches a genuinely unsupplied require. The
synthetic-tree cases pin the parser's contracts the sibling gates' suites
pin for theirs: comment lines contribute nothing on either side, multi-var
``export A B`` supplies both, invocations inside command substitutions
count, an added env binding clears its violation, a nested ``case`` with
its ``;;`` on its own line does not truncate the arm, and a step that
supplies everything passes clean.
"""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_workflow_mode_env as gate
from lib_workflow_steps import resolve_modes_dir

REPO_ROOT = Path(__file__).resolve().parent.parent

SCRIPT = """\
#!/usr/bin/env bash
require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "missing required env var $var_name" >&2
    exit 1
  fi
}
case "$1" in
  body-mode)
    require REPOSITORY
    require RUN_URL
    require ISSUE_NUMBER
    echo rendered
    ;;
  count-mode)
    require REPOSITORY
    echo counted
    ;;
  opt-mode)
    require REPOSITORY
    echo "optional ${RUN_URL:-default}"
    ;;
  *)
    echo "unknown mode" >&2
    exit 1
    ;;
esac
"""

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

REQUIRES = {
    "scripts/workflow_failure_notify.sh": {
        "body-mode": ["REPOSITORY", "RUN_URL", "ISSUE_NUMBER"],
        "count-mode": ["REPOSITORY"],
        "opt-mode": ["REPOSITORY"],
    }
}


class ParseTests(unittest.TestCase):
    def test_mode_requires_extracts_each_arms_requires(self):
        self.assertEqual(
            gate.mode_requires(SCRIPT),
            {
                "body-mode": ["REPOSITORY", "RUN_URL", "ISSUE_NUMBER"],
                "count-mode": ["REPOSITORY"],
                "opt-mode": ["REPOSITORY"],
            },
        )

    def test_unknown_mode_arm_is_not_a_mode(self):
        # `*)` is the dispatch's error arm; it must never appear as a mode
        # (an invocation naming it is a bug the gate should not silently
        # vouch for, and treating it as a mode with unknown requires would
        # crash the comparison instead).
        self.assertNotIn("*", gate.mode_requires(SCRIPT))

    def test_requires_outside_any_arm_are_ignored(self):
        # The `require()` definition sits outside the case arms; it must
        # not be attributed to any mode (none exists there).
        parsed = gate.mode_requires(SCRIPT)
        for reqs in parsed.values():
            self.assertNotIn("var_name", reqs)

    def test_env_block_keys_are_collected(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}\n"
            "          REPOSITORY: kubestellar/homebrew-tap\n"
            "        run: |\n"
            "          echo hi\n"
        )
        self.assertEqual(
            gate.step_supplies(step), {"GH_TOKEN", "REPOSITORY"} | set(gate.RUNNER_DEFAULT_ENV)
        )

    def test_runner_default_env_is_always_supplied(self):
        # Review's false-positive finding: GITHUB_SERVER_URL/GITHUB_RUN_ID
        # are in the runner's default env, set on every step, so a mode
        # requiring them never refuses at run time. step_supplies must
        # count them even on an empty step with no env block and no
        # export.
        step = "      - name: s\n        run: |\n          echo hi\n"
        supplied = gate.step_supplies(step)
        self.assertIn("GITHUB_SERVER_URL", supplied)
        self.assertIn("GITHUB_RUN_ID", supplied)
        self.assertIn("GITHUB_WORKSPACE", supplied)
        self.assertNotIn("GH_TOKEN", supplied)
        self.assertNotIn("REPOSITORY", supplied)
        self.assertNotIn("WEEKLY_FILE", supplied)

    def test_runner_default_var_never_reports(self):
        # The gate's own alert-canary.yml finding flips clean once the
        # runner defaults count: a mode requiring only runner-default
        # vars, invoked from a step that binds nothing, reports nothing.
        requires = {
            "scripts/workflow_failure_notify.sh": {
                "body-mode": ["GITHUB_SERVER_URL", "GITHUB_RUN_ID"],
            }
        }
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          scripts/workflow_failure_notify.sh body-mode\n"
        )
        self.assertEqual(gate.missing_env_for_step("s", step, requires), [])

    def test_multi_var_export_supplies_both(self):
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          export RUN_URL ISSUE_NUMBER\n"
            "          echo hi\n"
        )
        self.assertEqual(
            gate.step_supplies(step), {"RUN_URL", "ISSUE_NUMBER"} | set(gate.RUNNER_DEFAULT_ENV)
        )

    def test_comment_lines_contribute_nothing(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          # REPOSITORY: commented out\n"
            "          REPOSITORY: real\n"
            "        run: |\n"
            "          # export GONE\n"
            "          # scripts/workflow_failure_notify.sh body-mode\n"
            "          echo hi\n"
        )
        self.assertEqual(
            gate.step_supplies(step), {"REPOSITORY"} | set(gate.RUNNER_DEFAULT_ENV)
        )
        self.assertEqual(gate.step_modes(step, REQUIRES), [])

    def test_invocation_in_command_substitution_counts(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "        run: |\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        self.assertEqual(
            gate.step_modes(step, REQUIRES), ["scripts/workflow_failure_notify.sh body-mode"]
        )


class MissingTests(unittest.TestCase):
    def test_missing_required_var_is_reported(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "        run: |\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        problems = gate.missing_env_for_step("s", step, REQUIRES)
        self.assertIn(("scripts/workflow_failure_notify.sh body-mode", "RUN_URL"), problems)
        self.assertIn(("scripts/workflow_failure_notify.sh body-mode", "ISSUE_NUMBER"), problems)
        self.assertNotIn(("scripts/workflow_failure_notify.sh body-mode", "REPOSITORY"), problems)

    def test_added_env_binding_clears_its_violation(self):
        # The fix shape for a genuinely missing var: two env lines on the
        # step (the #982 shape - bind what the mode requires).
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "          RUN_URL: ${{ github.event.workflow_run.html_url }}\n"
            "          ISSUE_NUMBER: ${{ steps.check.outputs.issue_number }}\n"
            "        run: |\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        self.assertEqual(gate.missing_env_for_step("s", step, REQUIRES), [])

    def test_export_before_invocation_clears_its_violation(self):
        # The fix shape #983's instance took: export at the loop head.
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          export RUN_URL ISSUE_NUMBER REPOSITORY\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        self.assertEqual(gate.missing_env_for_step("s", step, REQUIRES), [])

    def test_mode_with_all_requires_bound_passes(self):
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "        run: |\n"
            "          scripts/workflow_failure_notify.sh count-mode\n"
        )
        self.assertEqual(gate.missing_env_for_step("s", step, REQUIRES), [])


class RepoTests(unittest.TestCase):
    """The real tree: the gate's coverage statement, both directions."""

    def test_real_tree_is_clean(self):
        # Before the runner-default set this reported four violations on
        # alert-canary.yml's two liveness steps (the body modes'
        # GITHUB_SERVER_URL/GITHUB_RUN_ID requires, no binding) - review's
        # false-positive finding, because GitHub Actions sets both vars on
        # every step, so the alarm branch renders and files today. The
        # corrected coverage statement is zero: no step in this repository
        # invokes a mode with a genuinely unsupplied require. A future
        # workflow that does (the #982/#983 class) re-reddens this test
        # until its binding lands.
        self.assertEqual(gate.check_all(REPO_ROOT), [])

    def test_real_tree_minus_runner_defaults_reports_the_six(self):
        # The other direction of the statement: the same real tree with
        # the runner-default set emptied reports exactly the six
        # alert-canary.yml bindings and nothing else, so the zero above is
        # the runner-default set doing its job rather than the gate being
        # blind to the tree's only candidate steps. The six are the three
        # body-mode steps' GITHUB_SERVER_URL/GITHUB_RUN_ID pairs: the
        # liveness step's canary-body, the health step's
        # alert-failure-body (issue #1063's workflow half) and the
        # patrol-liveness step's patrol-canary-body, each relying on the
        # runner's always-present defaults instead of an explicit env
        # binding.
        original = gate.RUNNER_DEFAULT_ENV
        gate.RUNNER_DEFAULT_ENV = ()
        try:
            violations = gate.check_all(REPO_ROOT)
        finally:
            gate.RUNNER_DEFAULT_ENV = original
        self.assertEqual(len(violations), 6, violations)
        url_var_lines = 0
        for v in violations:
            self.assertIn("alert-canary.yml", v)
            self.assertTrue(
                "canary-body" in v or "patrol-canary-body" in v
                or "alert-failure-body" in v,
                f"unexpected mode in violation: {v}",
            )
            self.assertTrue(
                "GITHUB_SERVER_URL" in v or "GITHUB_RUN_ID" in v,
                f"unexpected var in violation: {v}",
            )
            if "GITHUB_SERVER_URL" in v:
                url_var_lines += 1
        self.assertEqual(url_var_lines, 3, violations)
        self.assertEqual(
            sum(1 for v in violations if "GITHUB_RUN_ID" in v), 3, violations
        )

    def test_genuinely_missing_var_reddens_the_real_tree_copy(self):
        # The #983 shape on a copy of the real tree: delete the weekly
        # loop's WEEKLY_FILE export and the gate must report it, so the
        # zero on the real tree is not "the gate never fires".
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        # The #1273 widening made the export multi-var (WEEKLY_FILE plus
        # the per-file PERIOD_HOURS/GRACE_HOURS the loop table feeds);
        # deleting the whole line still removes every binding the gate
        # reads, so the #983-shape simulation is unchanged.
        export_line = "            export WEEKLY_FILE PERIOD_HOURS GRACE_HOURS\n"
        self.assertIn(export_line, text, "weekly export line must match the real workflow")
        broken = text.replace(export_line, "", 1)
        self.assertNotEqual(broken, text, "the export deletion must change the file")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _copy_tree(root, workflow_override={"alert-canary.yml": broken})
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 2, violations)
        for v in violations:
            self.assertIn("Check weekly workflows are not stale", v)
            self.assertIn("WEEKLY_FILE", v)
            self.assertIn("weekly-stale", v)

    def test_delegated_mode_file_missing_fails_loudly(self):
        # The per-mode split (#1077): a dispatcher that delegates to a mode
        # file the tree does not carry fails loudly instead of reading a
        # vacuously empty require list (the vanished-corpus polarity the
        # lockstep gate's empty-glob rule carries).
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _copy_tree(root)
            for p in (root / "scripts" / "notify-modes").glob("*.sh"):
                p.unlink()
            with self.assertRaises(FileNotFoundError):
                gate.script_requires(root)

    def test_main_ok_path_on_real_tree(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 0)
        self.assertIn("workflow mode-env gate: OK", out.getvalue())

    def test_main_fail_path_prints_the_violation(self):
        # A copy of the real tree with one binding removed exits 1 and
        # prints the FAIL banner, the violation and the guidance (the
        # real tree's OK path is pinned above; both exit codes of main
        # stay covered).
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        broken = text.replace(
            "            export WEEKLY_FILE PERIOD_HOURS GRACE_HOURS\n", "", 1
        )
        self.assertNotEqual(broken, text, "the export deletion must change the file")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _copy_tree(root, workflow_override={"alert-canary.yml": broken})
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gate.main(["--root", str(root)]), 1)
        self.assertIn("workflow mode-env gate: FAIL", err.getvalue())
        self.assertIn("WEEKLY_FILE", err.getvalue())


def _copy_tree(root: Path, workflow_override: dict[str, str] | None = None) -> None:
    """Copy the real workflows and mode scripts into ``root``.

    ``workflow_override`` replaces named workflow bodies after the copy,
    so a test can break exactly one binding in the real shape.
    """
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / "scripts").mkdir(parents=True)
    for wf in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
        body = (workflow_override or {}).get(wf.name, wf.read_text(encoding="utf-8"))
        (root / ".github" / "workflows" / wf.name).write_text(body, encoding="utf-8")
    for s in gate.MODE_SCRIPTS:
        shutil_copy(REPO_ROOT / s, root / s)
    # The per-mode splits (#1077 notify, the patrol port): each
    # dispatcher delegates to its scripts/<name>-modes/<mode>.sh, so
    # the copied tree needs the mode files the dispatchers name or
    # _mode_file_requires fails.
    for modes_name in ("notify-modes", "patrol-modes"):
        modes_dir = REPO_ROOT / "scripts" / modes_name
        if modes_dir.is_dir():
            shutil_copytree(modes_dir, root / "scripts" / modes_name)


class BranchCoverageTests(unittest.TestCase):
    """The gate's remaining branches, one test each."""

    def test_arm_close_line_ends_the_mode(self):
        # `;;` at depth 0 closes a mode arm: requires after it belong to
        # no mode. (SCRIPT's first arm closes before the second opens;
        # this pins the close branch directly with a require-looking
        # line after.)
        text = (
            "case \"$1\" in\n"
            "  a-mode)\n"
            "    require REPO\n"
            "    ;;\n"
            "  # require GHOST\n"
            "  b-mode)\n"
            "    require REPO2\n"
            "    ;;\n"
            "esac\n"
        )
        parsed = gate.mode_requires(text)
        self.assertEqual(parsed, {"a-mode": ["REPO"], "b-mode": ["REPO2"]})

    def test_nested_case_own_line_close_does_not_truncate_the_arm(self):
        # Review's latent hazard: an arm's `;;` close used to match any
        # indented `;;`, including a nested case's, so a nested case
        # inside a mode arm with its `;;` alone on its own line would
        # end the arm early and silently drop every require after it.
        # The close is depth-aware now: the nested case's own-line `;;`
        # and its `esac` must both leave the arm open, so the require
        # after them is still attributed. (The real tree's one nested
        # case, startup_failure_patrol.sh's window_total guard, writes
        # its `;;` inline; this case pins the shape it would break.)
        text = (
            "case \"$1\" in\n"
            "  a-mode)\n"
            "    require REPO\n"
            "    case \"$flag\" in\n"
            "      x) echo x ;;\n"
            "      *)\n"
            "        echo other\n"
            "        ;;\n"
            "    esac\n"
            "    require REPO2\n"
            "    ;;\n"
            "  b-mode)\n"
            "    require REPO3\n"
            "    ;;\n"
            "esac\n"
        )
        parsed = gate.mode_requires(text)
        self.assertEqual(parsed, {"a-mode": ["REPO", "REPO2"], "b-mode": ["REPO3"]})

    def test_nested_case_inline_close_does_not_truncate_the_arm(self):
        # The real tree's shape (startup_failure_patrol.sh list-runs'
        # window_total guard): a nested case whose `;;` is inline on the
        # arm line must not close the arm, and the requires after it stay
        # attributed - the pre-fix behavior for this shape, now pinned so
        # the depth change cannot regress it either.
        text = (
            "case \"$1\" in\n"
            "  a-mode)\n"
            "    case \"$flag\" in\n"
            "      ''|*[!0-9]*) flag='' ;;\n"
            "    esac\n"
            "    require REPO\n"
            "    require REPO2\n"
            "    ;;\n"
            "esac\n"
        )
        parsed = gate.mode_requires(text)
        self.assertEqual(parsed, {"a-mode": ["REPO", "REPO2"]})

    def test_missing_script_is_skipped(self):
        # A MODE_SCRIPTS entry whose file does not exist contributes no
        # modes (a synthetic tree carrying only one of the two scripts).
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "scripts").mkdir(parents=True)
            (root / "scripts" / "workflow_failure_notify.sh").write_text(SCRIPT)
            got = gate.script_requires(root)
            self.assertEqual(list(got.keys()), ["scripts/workflow_failure_notify.sh"])

    def test_repeated_invocations_dedupe(self):
        # The same mode invoked on two executed lines reports once.
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "        run: |\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
            "          BODY2=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        self.assertEqual(
            gate.step_modes(step, REQUIRES), ["scripts/workflow_failure_notify.sh body-mode"]
        )

    def test_main_ok_path_prints_ok(self):
        # A clean tree exits 0 printing the OK banner (the fixed-tree
        # case; the FAIL path is pinned in RepoTests above).
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "scripts").mkdir(parents=True)
            (root / ".github" / "workflows" / "demo.yml").write_text(
                WORKFLOW.format(
                    steps=(
                        "      - name: s\n"
                        "        env:\n"
                        "          REPOSITORY: x\n"
                        "          RUN_URL: y\n"
                        "          ISSUE_NUMBER: z\n"
                        "        run: |\n"
                        "          scripts/workflow_failure_notify.sh body-mode\n"
                    )
                )
            )
            (root / "scripts" / "workflow_failure_notify.sh").write_text(SCRIPT)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(gate.main(["--root", str(root)]), 0)
            self.assertIn("OK", out.getvalue())


def shutil_copy(src: Path, dst: Path) -> None:
    import shutil

    shutil.copy(src, dst)


def shutil_copytree(src: Path, dst: Path) -> None:
    import shutil

    shutil.copytree(src, dst)


if __name__ == "__main__":
    unittest.main()


class ResolveModesDirTests(unittest.TestCase):
    """The shared MODES_DIR resolution helper (the patrol-modes port's
    generalization of the gate's former notify-modes-only suffix)."""

    def test_monolith_dispatcher_resolves_to_none(self):
        # A dispatcher with no delegation lines keeps the monolith arm
        # walk: the helper must read as None, not as a directory.
        monolith = "case \"$mode\" in\n  one)\n    echo hi\n    ;;\nesac\n"
        self.assertIsNone(resolve_modes_dir(monolith, "scripts/x.sh"))

    def test_delegating_dispatcher_without_assignment_fails_loudly(self):
        # A dispatcher that delegates via ${MODES_DIR} but declares no
        # resolvable MODES_DIR assignment cannot be followed; reading it
        # as a vacuous pass would credit modes with nothing.
        delegating = (
            'case "$mode" in\n'
            '  one)\n'
            '    . "${MODES_DIR}/one.sh"\n'
            '    ;;\n'
            'esac\n'
        )
        with self.assertRaises(FileNotFoundError):
            resolve_modes_dir(delegating, "scripts/x.sh")

    def test_delegating_dispatcher_resolves_its_own_directory(self):
        # The directory name comes from the dispatcher's own MODES_DIR
        # assignment literal, so a second split (patrol-modes) needs no
        # gate edit.
        delegating = (
            'MODES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/patrol-modes"\n'
            'case "$mode" in\n'
            '  one)\n'
            '    . "${MODES_DIR}/one.sh"\n'
            '    ;;\n'
            'esac\n'
        )
        self.assertEqual(
            resolve_modes_dir(delegating, "scripts/x.sh"),
            Path("scripts") / "patrol-modes",
        )
