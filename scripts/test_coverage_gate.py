"""
Tests for scripts/coverage_gate.py.

The helper wraps `coverage run -m unittest discover ...` and enforces a
minimum coverage threshold on scripts/validate_formulae.py. These tests
exercise argument parsing, env-var override, threshold defaults, and the
`_import_coverage()` guard — everything except the actual subprocess call
into `coverage run`, which is validated in CI via a dry green run.
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

# The helper lives alongside this test file under scripts/.
import coverage_gate


class ParseArgsTests(unittest.TestCase):
    def setUp(self):
        # Clear COVERAGE_MIN between tests so a stray env var from the
        # host doesn't skew the "default threshold" assertions.
        self._saved_env = os.environ.pop("COVERAGE_MIN", None)

    def tearDown(self):
        if self._saved_env is not None:
            os.environ["COVERAGE_MIN"] = self._saved_env
        else:
            os.environ.pop("COVERAGE_MIN", None)

    def test_default_threshold_matches_module_constant(self):
        args = coverage_gate._parse_args([])
        self.assertEqual(args.min, coverage_gate.DEFAULT_THRESHOLD)
        self.assertEqual(coverage_gate.DEFAULT_THRESHOLD, 95)

    def test_min_flag_overrides_default(self):
        args = coverage_gate._parse_args(["--min", "80"])
        self.assertEqual(args.min, 80)

    def test_env_var_override_when_flag_absent(self):
        os.environ["COVERAGE_MIN"] = "88"
        args = coverage_gate._parse_args([])
        self.assertEqual(args.min, 88)

    def test_flag_beats_env_var(self):
        os.environ["COVERAGE_MIN"] = "88"
        args = coverage_gate._parse_args(["--min", "99"])
        self.assertEqual(args.min, 99)

    def test_env_var_with_whitespace_or_non_digits_falls_back_to_default(self):
        os.environ["COVERAGE_MIN"] = "  not-a-number  "
        args = coverage_gate._parse_args([])
        self.assertEqual(args.min, coverage_gate.DEFAULT_THRESHOLD)

    def test_xml_flag_default_false(self):
        args = coverage_gate._parse_args([])
        self.assertFalse(args.xml)

    def test_xml_flag_toggles_true(self):
        args = coverage_gate._parse_args(["--xml"])
        self.assertTrue(args.xml)

    def test_include_default_targets_validate_formulae(self):
        args = coverage_gate._parse_args([])
        self.assertEqual(
            args.include,
            "scripts/validate_formulae.py,scripts/formula_parser.py,"
            "scripts/formula_test_fixtures.py,scripts/lib_emit_summary.py,"
            "scripts/coverage_gate.py,scripts/check_workflow_paths.py,"
            "scripts/check_workflow_timeouts.py,"
            "scripts/check_workflow_action_pins.py,"
            "scripts/check_workflow_concurrency.py,"
            "scripts/check_contributing_count_drift.py,"
            "scripts/check_burst_tracker_closes.py,"
            "scripts/lib_burst_close_rules.py,"
            "scripts/lib_burst_api_walk.py,"
            "scripts/lib_wiring_doc_drift.py,"
            "scripts/lib_gate_doc_drift.py,"
            "scripts/lib_alert_canary_step.py,"
            "scripts/lib_filing_step.py,"
            "scripts/check_workflow_mode_env.py,"
            "scripts/assemble_changelog.py,"
            "scripts/check_workflow_download_digests.py,"
            "scripts/check_workflow_step_outputs.py,"
            "scripts/lib_workflow_steps.py,"
            "scripts/check_mode_arm_lockstep.py,"
            "scripts/lib_runbook_pages.py,"
            "scripts/lib_slo_pages.py,"
            "scripts/check_canary_summary_legs.py,"
            "scripts/check_formula_currency.py,"
            "scripts/repin_quickstart_tag.py,"
            "scripts/check_action_vocabulary_derivation.py,"
            "scripts/lib_canary_leg_wiring.py",
        )

    def test_include_flag_overrides_default(self):
        args = coverage_gate._parse_args(["--include", "scripts/*.py"])
        self.assertEqual(args.include, "scripts/*.py")


class ImportCoverageTests(unittest.TestCase):
    def test_returns_true_when_coverage_importable(self):
        # Inject a stub `coverage` module so the positive path is exercised
        # even when the real `coverage` dev dep isn't installed in CI.
        stub = types.ModuleType("coverage")
        with mock.patch.dict(sys.modules, {"coverage": stub}):
            self.assertTrue(coverage_gate._import_coverage())

    def test_returns_false_and_prints_hint_when_missing(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with mock.patch.dict(sys.modules, {"coverage": None}):
                # `sys.modules[name] = None` makes `import name` raise ImportError.
                result = coverage_gate._import_coverage()
        self.assertFalse(result)
        self.assertIn("pip install coverage", stderr.getvalue())


class _GateEnvIsolationMixin:
    """Pop the gate's env-var knobs before each test and restore them after.

    The ambient-environment complement of #747's fix (which closed the
    intra-suite leak: ParseArgsTests methods writing COVERAGE_MIN and
    polluting these tests in the same interpreter). MainGuardTests calls
    ``coverage_gate.main([])`` with no flags and asserts the
    default-threshold record, so an ambient ``COVERAGE_MIN`` - the gate's
    own documented invocation is ``COVERAGE_MIN=100 python3
    scripts/coverage_gate.py`` (its docstring) - overrides the threshold
    under test before the assertion runs (issue #1126:
    ``COVERAGE_MIN=100`` reddens three MainGuardTests with
    ``threshold: 100`` where 95 is expected, so the gate's documented
    invocation fails its own suite: the subprocess inherits the var).
    ``COVERAGE_GATE_REPORT_ONLY`` rides the same class: ``main([])`` with
    it truthy never reaches ``_run_tests_under_coverage``.
    """

    _GATE_ENV_VARS = ("COVERAGE_MIN", "COVERAGE_GATE_REPORT_ONLY")

    def setUp(self):
        super().setUp()
        self._saved_gate_env = {}
        for var in self._GATE_ENV_VARS:
            self._saved_gate_env[var] = os.environ.pop(var, None)

    def tearDown(self):
        for var, value in self._saved_gate_env.items():
            if value is not None:
                os.environ[var] = value
            else:
                os.environ.pop(var, None)
        super().tearDown()


class MainGuardTests(_GateEnvIsolationMixin, unittest.TestCase):
    def test_missing_coverage_returns_exit_code_3(self):
        with mock.patch.object(coverage_gate, "_import_coverage", return_value=False), \
             mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
            self.assertEqual(coverage_gate.main([]), 3)
        # Every exit path — including this early guard — must still leave a
        # grep-able COVERAGE_GATE_SUMMARY record (see module docstring).
        emit.assert_called_once_with(
            "COVERAGE_GATE_SUMMARY",
            {"status": "error", "threshold": coverage_gate.DEFAULT_THRESHOLD, "percent_covered": None},
        )

    def test_missing_scripts_dir_returns_1(self):
        # Point SCRIPTS_DIR at a nonexistent path to exercise the guard
        # without touching the on-disk layout.
        with mock.patch.object(coverage_gate, "SCRIPTS_DIR", coverage_gate.REPO_ROOT / "nope-does-not-exist"):
            with mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
                 mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    rc = coverage_gate.main([])
                self.assertEqual(rc, 1)
                self.assertIn("scripts/ not found", stderr.getvalue())
                emit.assert_called_once_with(
                    "COVERAGE_GATE_SUMMARY",
                    {"status": "error", "threshold": coverage_gate.DEFAULT_THRESHOLD, "percent_covered": None},
                )

    def test_tests_failure_returns_1_without_reaching_report(self):
        # If `coverage run` exits non-zero (unittest failure), main() must
        # short-circuit to 1 and NOT invoke the report step (which would
        # otherwise mask the failure by returning a coverage-pass code).
        with mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage", return_value=1) as run, \
             mock.patch.object(coverage_gate, "_report") as report, \
             mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
            rc = coverage_gate.main([])
        self.assertEqual(rc, 1)
        self.assertEqual(run.call_count, 1)
        report.assert_not_called()
        emit.assert_called_once_with(
            "COVERAGE_GATE_SUMMARY",
            {"status": "fail", "threshold": coverage_gate.DEFAULT_THRESHOLD, "percent_covered": None},
        )

    def test_ambient_coverage_min_cannot_redden_the_gate_suite(self):
        # Issue #1126's regression arm: the gate's own docstring documents
        # `COVERAGE_MIN=100 python3 scripts/coverage_gate.py` as an
        # invocation, and main() runs the unittest suite as a subprocess
        # that inherits the environment, so that documented invocation
        # used to fail this class's three default-threshold assertions
        # inside the gate's own run (reproduced on main: `FAILED
        # (failures=3)` with threshold 100 where 95 was expected). The
        # mixin's per-test scrub is what keeps the class green under an
        # ambient var; this arm re-creates the ambient shape - a
        # subprocess running the suite with COVERAGE_MIN in its inherited
        # environment, the same reproduction that reddened main - and
        # pins that every MainGuardTests test passes in it. Without the
        # mixin's setUp scrub the three threshold assertions fail here
        # (verified red-first), so the isolation cannot silently regress.
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
        env["COVERAGE_MIN"] = "100"
        # Only the three default-threshold assertions, not this arm itself:
        # the child inherits COVERAGE_MIN, so re-entering this test would
        # recurse (a subprocess spawning the same subprocess).
        child_tests = [
            "test_missing_coverage_returns_exit_code_3",
            "test_missing_scripts_dir_returns_1",
            "test_tests_failure_returns_1_without_reaching_report",
        ]
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                *[f"test_coverage_gate.MainGuardTests.{name}" for name in child_tests],
            ],
            capture_output=True,
            text=True,
            check=False,
            cwd=str(Path(__file__).resolve().parent),
            env=env,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=(
                "MainGuardTests' default-threshold assertions must stay green "
                "with an ambient COVERAGE_MIN (the gate's documented "
                f"invocation); stderr:\n{result.stderr}"
            ),
        )

    def test_tests_pass_delegates_to_report(self):
        with mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage", return_value=0), \
             mock.patch.object(coverage_gate, "_report", return_value=0) as report:
            rc = coverage_gate.main(["--min", "90", "--xml"])
        self.assertEqual(rc, 0)
        report.assert_called_once_with(
            90,
            "scripts/validate_formulae.py,scripts/formula_parser.py,"
            "scripts/formula_test_fixtures.py,scripts/lib_emit_summary.py,"
            "scripts/coverage_gate.py,scripts/check_workflow_paths.py,"
            "scripts/check_workflow_timeouts.py,"
            "scripts/check_workflow_action_pins.py,"
            "scripts/check_workflow_concurrency.py,"
            "scripts/check_contributing_count_drift.py,"
            "scripts/check_burst_tracker_closes.py,"
            "scripts/lib_burst_close_rules.py,"
            "scripts/lib_burst_api_walk.py,"
            "scripts/lib_wiring_doc_drift.py,"
            "scripts/lib_gate_doc_drift.py,"
            "scripts/lib_alert_canary_step.py,"
            "scripts/lib_filing_step.py,"
            "scripts/check_workflow_mode_env.py,"
            "scripts/assemble_changelog.py,"
            "scripts/check_workflow_download_digests.py,"
            "scripts/check_workflow_step_outputs.py,"
            "scripts/lib_workflow_steps.py,"
            "scripts/check_mode_arm_lockstep.py,"
            "scripts/lib_runbook_pages.py,"
            "scripts/lib_slo_pages.py,"
            "scripts/check_canary_summary_legs.py,"
            "scripts/check_formula_currency.py,"
            "scripts/repin_quickstart_tag.py,"
            "scripts/check_action_vocabulary_derivation.py,"
            "scripts/lib_canary_leg_wiring.py",
            True,
        )

    def test_coverage_below_threshold_propagates_exit_code_2(self):
        with mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage", return_value=0), \
             mock.patch.object(coverage_gate, "_report", return_value=2):
            rc = coverage_gate.main([])
        self.assertEqual(rc, 2)

    def test_report_only_flag_skips_run_tests(self):
        # With --report-only, main() must NOT invoke _run_tests_under_coverage
        # (the whole point of the flag: the caller already produced .coverage
        # via a prior `coverage run` — see kubestellar/homebrew-tap#612).
        with mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage") as run, \
             mock.patch.object(coverage_gate, "_report", return_value=0) as report:
            rc = coverage_gate.main(["--report-only", "--min", "100"])
        self.assertEqual(rc, 0)
        run.assert_not_called()
        report.assert_called_once()
        self.assertEqual(report.call_args.args[0], 100)

    def test_report_only_env_var_skips_run_tests(self):
        # COVERAGE_GATE_REPORT_ONLY=1 must have the same effect as the flag,
        # matching the existing COVERAGE_MIN env-var override pattern.
        with mock.patch.dict(os.environ, {"COVERAGE_GATE_REPORT_ONLY": "1"}, clear=False), \
             mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage") as run, \
             mock.patch.object(coverage_gate, "_report", return_value=0):
            rc = coverage_gate.main([])
        self.assertEqual(rc, 0)
        run.assert_not_called()

    def test_report_only_env_var_ignored_when_not_truthy(self):
        # A non-truthy value (e.g. "0", "no", "") must NOT flip the mode on,
        # so a stray unset-to-empty in a CI matrix cannot silently skip the
        # test run.
        with mock.patch.dict(os.environ, {"COVERAGE_GATE_REPORT_ONLY": "0"}, clear=False), \
             mock.patch.object(coverage_gate, "_import_coverage", return_value=True), \
             mock.patch.object(coverage_gate, "_run_tests_under_coverage", return_value=0) as run, \
             mock.patch.object(coverage_gate, "_report", return_value=0):
            rc = coverage_gate.main([])
        self.assertEqual(rc, 0)
        run.assert_called_once()


class RunTestsUnderCoverageTests(unittest.TestCase):
    def test_command_shape_matches_ci_invocation(self):
        # `_run_tests_under_coverage` must mirror the CI-side invocation in
        # .github/workflows/validate-formulae.yml exactly, otherwise "runs
        # green locally" no longer implies "runs green in CI". Capture the
        # exact argv coverage_gate builds and pin the flags that matter.
        captured: dict = {}

        def fake_call(cmd, cwd=None):
            captured["cmd"] = cmd
            captured["cwd"] = cwd
            return 0

        with mock.patch.object(coverage_gate.subprocess, "call", side_effect=fake_call):
            rc = coverage_gate._run_tests_under_coverage()
        self.assertEqual(rc, 0)
        cmd = captured["cmd"]
        self.assertEqual(cmd[0], sys.executable)
        # coverage-driven unittest discovery with the CI-side flags.
        self.assertIn("coverage", cmd)
        self.assertIn("run", cmd)
        self.assertIn("--source=scripts", cmd)
        self.assertIn("unittest", cmd)
        self.assertIn("discover", cmd)
        self.assertIn("--buffer", cmd)
        # -p test_*.py and -s scripts must both be present in that shape.
        self.assertIn("-s", cmd)
        self.assertIn("scripts", cmd)
        self.assertIn("-p", cmd)
        self.assertIn("test_*.py", cmd)
        # cwd pins execution to the repo root so unittest discovery finds scripts/.
        self.assertEqual(captured["cwd"], str(coverage_gate.REPO_ROOT))

    def test_propagates_nonzero_exit_from_subprocess(self):
        # A unittest failure surfaces here as a non-zero subprocess exit;
        # the helper must return that code unchanged so main() can map it
        # to its own exit 1 without ambiguity.
        with mock.patch.object(coverage_gate.subprocess, "call", return_value=7):
            self.assertEqual(coverage_gate._run_tests_under_coverage(), 7)


class ReportTests(unittest.TestCase):
    """`_report()` now shells out to `coverage report` via `subprocess.run`
    (capturing stdout/stderr so the TOTAL row can be parsed for the summary
    line) instead of `subprocess.call`; `coverage xml` still uses
    `subprocess.call` unchanged, since its output isn't parsed."""

    @staticmethod
    def _fake_run(returncode: int, stdout: str = "", stderr: str = ""):
        def fake_run(cmd, cwd=None, capture_output=None, text=None):
            return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr=stderr)
        return fake_run

    def test_report_builds_include_args_from_comma_separated_list(self):
        captured: dict = {}
        total_output = (
            "Name   Stmts   Miss Branch BrPart  Cover\n"
            "TOTAL     10      0      0      0   100%\n"
        )

        def fake_run(cmd, cwd=None, capture_output=None, text=None):
            captured["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout=total_output, stderr="")

        with mock.patch.object(coverage_gate.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
            rc = coverage_gate._report(95, "scripts/a.py, scripts/b.py", want_xml=False)
        self.assertEqual(rc, 0)
        cmd = captured["cmd"]
        # `coverage report` only honors the LAST `--include` flag (later
        # ones silently override earlier ones), so the patterns must be
        # collapsed into a single comma-joined value under one `--include`.
        include_flags = [i for i, arg in enumerate(cmd) if arg == "--include"]
        self.assertEqual(len(include_flags), 1)
        self.assertEqual(cmd[include_flags[0] + 1], "scripts/a.py,scripts/b.py")
        self.assertIn("--fail-under=95", cmd)
        emit.assert_called_once_with(
            "COVERAGE_GATE_SUMMARY",
            {"status": "pass", "threshold": 95, "percent_covered": 100.0},
        )

    def test_report_emits_xml_when_requested(self):
        captured: dict = {}

        with mock.patch.object(
            coverage_gate.subprocess, "run", side_effect=self._fake_run(0)
        ), mock.patch.object(coverage_gate, "emit_ci_summary"):
            def fake_call(cmd, cwd=None):
                captured.setdefault("cmds", []).append(cmd)
                return 0

            with mock.patch.object(coverage_gate.subprocess, "call", side_effect=fake_call):
                coverage_gate._report(95, "scripts/x.py", want_xml=True)
        self.assertEqual(len(captured["cmds"]), 1)
        xml_cmd = captured["cmds"][0]
        self.assertIn("xml", xml_cmd)
        self.assertIn("coverage.xml", xml_cmd)

    def test_report_below_threshold_returns_2(self):
        with mock.patch.object(
            coverage_gate.subprocess, "run", side_effect=self._fake_run(2, "TOTAL 1 0 0 0 80%\n")
        ), mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
            self.assertEqual(coverage_gate._report(95, "scripts/x.py", False), 2)
        emit.assert_called_once_with(
            "COVERAGE_GATE_SUMMARY",
            {"status": "fail", "threshold": 95, "percent_covered": 80.0},
        )

    def test_report_other_nonzero_exit_propagates_as_is(self):
        with mock.patch.object(
            coverage_gate.subprocess, "run", side_effect=self._fake_run(7, "No data to report.\n")
        ), mock.patch.object(coverage_gate, "emit_ci_summary") as emit:
            self.assertEqual(coverage_gate._report(95, "scripts/x.py", False), 7)
        emit.assert_called_once_with(
            "COVERAGE_GATE_SUMMARY",
            {"status": "error", "threshold": 95, "percent_covered": None},
        )

    def test_report_skips_empty_include_patterns(self):
        # A comma-separated --include value with empty segments (e.g. from
        # a trailing comma or double comma) must be filtered before joining
        # — an empty pattern inside the joined value would match nothing
        # and quietly zero the report. The whitespace-trim + drop-empty
        # step exercises the pattern-filter branch.
        captured: dict = {}

        def fake_run(cmd, cwd=None, capture_output=None, text=None):
            captured["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout="TOTAL 1 0 0 0 100%\n", stderr="")

        with mock.patch.object(coverage_gate.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(coverage_gate, "emit_ci_summary"):
            rc = coverage_gate._report(95, "scripts/a.py,,  ,scripts/b.py", want_xml=False)
        self.assertEqual(rc, 0)
        cmd = captured["cmd"]
        include_flags = [i for i, arg in enumerate(cmd) if arg == "--include"]
        # Exactly one --include, joining only the real patterns.
        self.assertEqual(len(include_flags), 1)
        self.assertEqual(cmd[include_flags[0] + 1], "scripts/a.py,scripts/b.py")

    def test_report_all_empty_patterns_produces_no_include_flag(self):
        # When every segment is empty/whitespace, no --include flag is passed
        # at all — coverage.py then falls back to its own defaults instead of
        # being handed an invalid empty include arg.
        captured: dict = {}

        def fake_run(cmd, cwd=None, capture_output=None, text=None):
            captured["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout="TOTAL 1 0 0 0 100%\n", stderr="")

        with mock.patch.object(coverage_gate.subprocess, "run", side_effect=fake_run), \
             mock.patch.object(coverage_gate, "emit_ci_summary"):
            coverage_gate._report(95, " , ,   ,", want_xml=False)
        cmd = captured["cmd"]
        self.assertNotIn("--include", cmd)

    def test_report_writes_captured_stdout_and_stderr(self):
        # The table must still reach the real stdout/stderr (unchanged CI
        # log / local-run behavior) even though it's now captured first.
        with mock.patch.object(
            coverage_gate.subprocess,
            "run",
            side_effect=self._fake_run(0, stdout="TABLE\nTOTAL 1 0 0 0 100%\n", stderr="warn\n"),
        ), mock.patch.object(coverage_gate, "emit_ci_summary"):
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err):
                coverage_gate._report(95, "scripts/x.py", False)
        self.assertIn("TOTAL 1 0 0 0 100%", out.getvalue())
        self.assertIn("warn", err.getvalue())


class ParseTotalPercentTests(unittest.TestCase):
    def test_parses_integer_percent_from_total_row(self):
        output = (
            "Name   Stmts   Miss Branch BrPart  Cover\n"
            "------------------------------------------\n"
            "TOTAL     53      0     14      0   100%\n"
        )
        self.assertEqual(coverage_gate._parse_total_percent(output), 100.0)

    def test_parses_decimal_percent_from_total_row(self):
        output = "TOTAL  200  10  40  2  94.50%\n"
        self.assertEqual(coverage_gate._parse_total_percent(output), 94.5)

    def test_returns_none_when_no_total_row(self):
        self.assertIsNone(coverage_gate._parse_total_percent("No data to report.\n"))


if __name__ == "__main__":
    unittest.main()

