"""Tests for scripts/check_workflow_mode_env.py (workflow mode-env gate).

The gate exists because three instances of the same gap have fired in this
repository (#989's class record): a workflow step invokes a mode of
``scripts/workflow_failure_notify.sh`` or ``scripts/startup_failure_patrol.sh``,
the mode's ``require`` list reads env vars the step never binds, and the mode
refuses at run time on the branch that reaches it - twice found only by a
reddened scheduled run after merge (#982's credential-less re-query, #983's
never-exported ``WEEKLY_FILE``), once dormant for weeks because only the alarm
path reaches the body mode (both canary liveness steps' ``GITHUB_SERVER_URL``/
``GITHUB_RUN_ID``). The mode suites pin the script's contract by exporting the
env themselves and the wiring suites pin named per-step facts, so nothing
compares the mode's declared requires against what each invoking step
supplies; this gate does exactly that comparison, the same discipline the
four sibling workflow gates (timeouts, concurrency, action pins, path
filters) enforce for their classes.

Red-first against the real tree: the gate's ``check_all`` on this repository
reports exactly the four live missing bindings (the two liveness steps x two
URL vars) and nothing else - that is the finding's own repro, held as a test
so the fix's landing and any future regression both flip this suite. The
synthetic-tree cases pin the parser's contracts the sibling gates' suites
pin for theirs: comment lines contribute nothing on either side, multi-var
``export A B`` supplies both, invocations inside command substitutions count,
an added env binding clears its violation, and a step that supplies
everything passes clean.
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
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    echo rendered
    ;;
  count-mode)
    require REPOSITORY
    echo counted
    ;;
  opt-mode)
    require REPOSITORY
    echo "optional ${GITHUB_SERVER_URL:-default}"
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
        "body-mode": ["REPOSITORY", "GITHUB_SERVER_URL", "GITHUB_RUN_ID"],
        "count-mode": ["REPOSITORY"],
        "opt-mode": ["REPOSITORY"],
    }
}


def _step(name: str, lines: tuple[str, ...]) -> str:
    body = "\n".join(f"          {line}" for line in lines)
    return f"      - name: {name}\n{body}"


class ParseTests(unittest.TestCase):
    def test_mode_requires_extracts_each_arms_requires(self):
        self.assertEqual(
            gate.mode_requires(SCRIPT),
            {
                "body-mode": ["REPOSITORY", "GITHUB_SERVER_URL", "GITHUB_RUN_ID"],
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
        step = _step(
            "s",
            (
                "env:",
                "          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}",
                "          REPOSITORY: kubestellar/homebrew-tap",
            ),
        )
        # The env entries above sit at ten spaces inside _step's eight;
        # build the realistic indentation directly instead.
        step = (
            "      - name: s\n"
            "        env:\n"
            "          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}\n"
            "          REPOSITORY: kubestellar/homebrew-tap\n"
            "        run: |\n"
            "          echo hi\n"
        )
        self.assertEqual(
            gate.step_supplies(step), {"GH_TOKEN", "REPOSITORY"}
        )

    def test_multi_var_export_supplies_both(self):
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          export GITHUB_SERVER_URL GITHUB_RUN_ID\n"
            "          echo hi\n"
        )
        self.assertEqual(
            gate.step_supplies(step), {"GITHUB_SERVER_URL", "GITHUB_RUN_ID"}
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
        self.assertEqual(gate.step_supplies(step), {"REPOSITORY"})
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
        self.assertIn(("scripts/workflow_failure_notify.sh body-mode", "GITHUB_SERVER_URL"), problems)
        self.assertIn(("scripts/workflow_failure_notify.sh body-mode", "GITHUB_RUN_ID"), problems)
        self.assertNotIn(("scripts/workflow_failure_notify.sh body-mode", "REPOSITORY"), problems)

    def test_added_env_binding_clears_its_violation(self):
        # The fix shape for the live instance: two env lines on the step.
        step = (
            "      - name: s\n"
            "        env:\n"
            "          REPOSITORY: x\n"
            "          GITHUB_SERVER_URL: ${{ github.server_url }}\n"
            "          GITHUB_RUN_ID: ${{ github.run_id }}\n"
            "        run: |\n"
            "          BODY=$(scripts/workflow_failure_notify.sh body-mode)\n"
        )
        self.assertEqual(gate.missing_env_for_step("s", step, REQUIRES), [])

    def test_export_before_invocation_clears_its_violation(self):
        # The fix shape #983's instance took: export at the loop head.
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          export GITHUB_SERVER_URL GITHUB_RUN_ID REPOSITORY\n"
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
    """The real tree: the gate's own finding is its red-first repro."""

    def test_real_tree_reports_exactly_the_live_instance(self):
        violations = gate.check_all(REPO_ROOT)
        self.assertEqual(len(violations), 4, violations)
        url_var_lines = 0
        for v in violations:
            self.assertIn("alert-canary.yml", v)
            # Two steps x two vars: the missing set is exactly the two
            # URL vars on both liveness steps (the body modes' shared
            # requires), one var per violation line, and no other
            # workflow, step or var appears.
            self.assertTrue(
                "canary-body" in v or "patrol-canary-body" in v,
                f"unexpected mode in violation: {v}",
            )
            self.assertTrue(
                "GITHUB_SERVER_URL" in v or "GITHUB_RUN_ID" in v,
                f"unexpected var in violation: {v}",
            )
            if "GITHUB_SERVER_URL" in v:
                url_var_lines += 1
        self.assertEqual(url_var_lines, 2, violations)
        self.assertEqual(
            sum(1 for v in violations if "GITHUB_RUN_ID" in v), 2, violations
        )

    def test_real_tree_fixed_by_the_two_env_lines(self):
        # The workflow half's exact fix, applied to a copy of the real
        # tree: the gate must go green, so the suite holds both
        # directions of the finding's flip.
        text = (REPO_ROOT / ".github/workflows/alert-canary.yml").read_text(encoding="utf-8")
        fixed = text.replace(
            "          ALERT_FILE: scheduled-workflow-failure-issue.yml\n        run: |",
            "          ALERT_FILE: scheduled-workflow-failure-issue.yml\n"
            "          GITHUB_SERVER_URL: ${{ github.server_url }}\n"
            "          GITHUB_RUN_ID: ${{ github.run_id }}\n"
            "        run: |",
            1,
        ).replace(
            "          PATROL_FILE: startup-failure-patrol.yml\n        run: |",
            "          PATROL_FILE: startup-failure-patrol.yml\n"
            "          GITHUB_SERVER_URL: ${{ github.server_url }}\n"
            "          GITHUB_RUN_ID: ${{ github.run_id }}\n"
            "        run: |",
            1,
        )
        self.assertNotEqual(fixed, text, "fix anchors must match the real workflow")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "scripts").mkdir(parents=True)
            (root / ".github" / "workflows" / "alert-canary.yml").write_text(fixed)
            for wf in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
                if wf.name != "alert-canary.yml":
                    shutil_copy(wf, root / ".github" / "workflows" / wf.name)
            for s in gate.MODE_SCRIPTS:
                shutil_copy(REPO_ROOT / s, root / s)
            self.assertEqual(gate.check_all(root), [])

    def test_main_exit_codes_on_real_tree(self):
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 1)
        self.assertIn("workflow mode-env gate: FAIL", err.getvalue())
        self.assertIn("GITHUB_SERVER_URL", err.getvalue())


class BranchCoverageTests(unittest.TestCase):
    """The four remaining branches of the gate, one test each."""

    def test_arm_close_line_ends_the_mode(self):
        # `;;` closes a mode arm: requires after it belong to no mode.
        # (SCRIPT's first arm closes before the second opens; this pins
        # the close branch directly with a require-looking line after.)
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
                        "        run: |\n"
                        "          scripts/workflow_failure_notify.sh body-mode\n"
                        "          GITHUB_SERVER_URL: also-bound\n"
                    )
                )
            )
            # The env block above is not valid YAML indent-wise for the
            # gate's parser; build the step with the realistic shape.
            (root / ".github" / "workflows" / "demo.yml").write_text(
                WORKFLOW.format(
                    steps=(
                        "      - name: s\n"
                        "        env:\n"
                        "          REPOSITORY: x\n"
                        "          GITHUB_SERVER_URL: y\n"
                        "          GITHUB_RUN_ID: z\n"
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


if __name__ == "__main__":
    unittest.main()
