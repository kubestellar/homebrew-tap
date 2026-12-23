#!/usr/bin/env python3
r"""Tests for scripts/check_mode_arm_lockstep.py (mode-arm lockstep gate).

The gate exists because the dispatch scripts' unknown-mode error
string is spot-checked, not derived: the notify suites assert 3 of 11
mode names and the patrol suite 1 of 5 (issue #1042), so a new ``case``
arm that forgets its error-string name passes every existing test and
the failure surfaces only when an operator hits the message at run
time. These tests pin the gate's both-directions contract on the real
tree and on synthetic trees, mirroring how
``scripts/test_check_workflow_mode_env.py`` pins its gate:

- the real tree passes clean (the error strings are in lockstep
  today);
- a synthetic script whose new arm is missing from the error string
  fails with that arm named (the exact miss the gate exists to
  catch);
- a stale error-string name for a removed arm fails too (the other
  direction);
- a nested ``case`` inside a mode arm (whose own ``;;`` sits alone)
  does not end the outer arm early and drop the arms after it;
- the ``*)`` error arm is not a mode;
- a script with no error string reports the missing-string violation
  rather than crashing.
- the fourth lockstep site (#1192): the real tree's canary-summary
  action guards derive their case patterns from the notify_lib.sh
  vocabulary constants; a hand-copied spelling and a guard whose
  constant the library does not define both fail.

Standard-library ``unittest`` only, matching the sibling gate suites.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_mode_arm_lockstep as gate

REPO_ROOT = Path(__file__).resolve().parent.parent


def _synthetic_script(arms: list[str], error_names: list[str] | None) -> str:
    """A minimal dispatch script with the given arms and error string.

    ``error_names=None`` omits the error string entirely (the
    missing-string case). The arm bodies carry one ``require`` each and,
    for the nested-case fixture, the nested ``case`` shape the real
    canary-summary arm uses.
    """
    lines = [
        "#!/usr/bin/env bash",
        "require() { :; }",
        'mode="${1:-}"',
        'case "$mode" in',
    ]
    for arm in arms:
        lines.append(f"  {arm})")
        lines.append("    require REPOSITORY")
        if arm == "nested-guard-arm":
            # A nested case whose own ;; sits alone on its own line must
            # not close the outer arm early.
            lines.append('    case "$inner" in')
            lines.append("      one)")
            lines.append("        :")
            lines.append("        ;;")
            lines.append("    esac")
        lines.append("    echo done")
        lines.append("    ;;")
    if error_names is not None:
        joined = "|".join(error_names)
        lines.append("  *)")
        lines.append(
            f"    echo \"script: unknown mode '$mode' (expected {joined})\" >&2"
        )
        lines.append("    exit 1")
        lines.append("    ;;")
    lines.append("esac")
    return "\n".join(lines) + "\n"


class ParseTests(unittest.TestCase):
    def test_mode_arms_lists_every_case_arm_in_order(self):
        script = _synthetic_script(["alpha-mode", "beta-mode"], ["alpha-mode", "beta-mode"])
        self.assertEqual(gate.mode_arms(script), ["alpha-mode", "beta-mode"])

    def test_error_arm_is_not_a_mode(self):
        script = _synthetic_script(["alpha-mode"], ["alpha-mode"])
        self.assertNotIn("*", gate.mode_arms(script))

    def test_nested_case_does_not_end_outer_arm_early(self):
        # canary-summary's real shape: a nested case whose ;; sits alone.
        # If the walker treated it as the outer arm's close, the arms
        # after nested-guard-arm would be dropped and the error string
        # would read as carrying stale names.
        script = _synthetic_script(
            ["nested-guard-arm", "after-arm"], ["nested-guard-arm", "after-arm"]
        )
        self.assertEqual(gate.mode_arms(script), ["nested-guard-arm", "after-arm"])

    def test_no_dispatch_returns_no_arms(self):
        self.assertEqual(gate.mode_arms("#!/usr/bin/env bash\necho hi\n"), [])


class LockstepTests(unittest.TestCase):
    def test_real_tree_passes_clean(self):
        # The held statement: both dispatch scripts' error strings name
        # every case arm today. This is the green side of the ratchet -
        # a new arm landed without its error-string name turns this red.
        self.assertEqual(gate.check_all(REPO_ROOT), [])

    def test_missing_error_string_name_fails_with_the_arm_named(self):
        script = _synthetic_script(
            ["alpha-mode", "new-mode"], ["alpha-mode"]  # new-mode forgotten
        )
        violations = gate.check_script(script, "synthetic.sh")
        self.assertTrue(any("new-mode" in v for v in violations), violations)
        self.assertTrue(
            any("missing from the unknown-mode error string" in v for v in violations),
            violations,
        )

    def test_stale_error_string_name_fails(self):
        script = _synthetic_script(
            ["alpha-mode"], ["alpha-mode", "removed-mode"]  # removed-mode stale
        )
        violations = gate.check_script(script, "synthetic.sh")
        self.assertTrue(
            any(
                "removed-mode" in v and "no such arm" in v for v in violations
            ),
            violations,
        )

    def test_both_directions_fail_together(self):
        script = _synthetic_script(
            ["kept-mode", "added-mode"], ["kept-mode", "dropped-mode"]
        )
        violations = gate.check_script(script, "synthetic.sh")
        self.assertTrue(any("added-mode" in v for v in violations))
        self.assertTrue(any("dropped-mode" in v for v in violations))

    def test_in_lockstep_script_has_no_violations(self):
        script = _synthetic_script(
            ["alpha-mode", "beta-mode"], ["alpha-mode", "beta-mode"]
        )
        self.assertEqual(gate.check_script(script, "synthetic.sh"), [])

    def test_missing_error_string_reports_missing_string(self):
        script = _synthetic_script(["alpha-mode"], None)
        violations = gate.check_script(script, "synthetic.sh")
        self.assertEqual(len(violations), 1)
        self.assertIn("no unknown-mode error string", violations[0])

    def test_reordered_set_is_not_a_violation(self):
        # Same set, different order: the set comparison is the gate; the
        # order difference is a printed note only.
        import contextlib
        import io

        script = _synthetic_script(
            ["alpha-mode", "beta-mode"], ["beta-mode", "alpha-mode"]
        )
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            violations = gate.check_script(script, "synthetic.sh")
        self.assertEqual(violations, [])
        self.assertIn("different order", stdout.getvalue())


class ActionVocabDerivationTests(unittest.TestCase):
    """The fourth lockstep site (#1192): derived action-vocabulary guards."""

    @staticmethod
    def _stub_action_guard(pattern_line: str) -> str:
        """A top-level action guard with the given arm pattern line.

        The two red-first fixtures (hand-copied spelling, unknown
        constant) and the green fixture differ only in that line, so
        the surrounding guard shape is shared once - the same rule
        the b70c55a stub-403-arm extraction follows for the shell
        suites.
        """
        return (
            '  case "$stuck_action" in\n'
            f"    {pattern_line}\n"
            "    *)\n"
            '      echo refused >&2\n'
            "      exit 1\n"
            "      ;;\n"
            "  esac\n"
        )

    def _synthetic_root(self, mode_text: str, lib_text: str):
        import tempfile

        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        for rel in gate.DISPATCH_SCRIPTS:
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            # Arms and error string in lockstep, so only the vocabulary
            # derivation's violations reach the assertions.
            path.write_text(
                _synthetic_script(["alpha-mode"], ["alpha-mode"]), encoding="utf-8"
            )
        lib_path = root / gate.NOTIFY_LIB
        lib_path.parent.mkdir(parents=True, exist_ok=True)
        lib_path.write_text(lib_text, encoding="utf-8")
        mode_path = root / gate.CANARY_SUMMARY
        mode_path.parent.mkdir(parents=True, exist_ok=True)
        mode_path.write_text(mode_text, encoding="utf-8")
        return tmp, root

    def test_real_tree_derivation_is_clean(self):
        # The held statement: every canary-summary action guard derives
        # its pattern from a constant notify_lib.sh defines. The green
        # side of the derivation pin - the pre-#1192 hand-copied shape
        # (which main carried until this issue's fix) turns this red.
        self.assertEqual(gate.check_action_vocab_derivations(REPO_ROOT), [])

    def test_hand_copied_spelling_fails_with_the_guard_named(self):
        # The widening direction: a member added to the case spelling
        # but not the constant is invisible to every other gate (the
        # suites pin refusals of out-of-vocabulary values, never that
        # the spelling equals the constant).
        mode_text = self._stub_action_guard(
            "none|issue|comment|coment|unknown) ;;"
        )
        lib_text = "STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'\n"
        tmp, root = self._synthetic_root(mode_text, lib_text)
        try:
            violations = gate.check_action_vocab_derivations(root)
        finally:
            tmp.cleanup()
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("stuck_action", violations[0])
        self.assertIn("hand-copies", violations[0])
        self.assertIn("coment", violations[0])

    def test_unknown_constant_fails_with_the_constant_named(self):
        # The missing-constant direction: a guard deriving from a
        # constant notify_lib.sh does not define matches nothing and
        # refuses every binding, honest ones included.
        mode_text = self._stub_action_guard("@($STUCK_ACTIN_VOCABULARY)) ;;")
        lib_text = "STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'\n"
        tmp, root = self._synthetic_root(mode_text, lib_text)
        try:
            violations = gate.check_action_vocab_derivations(root)
        finally:
            tmp.cleanup()
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("STUCK_ACTIN_VOCABULARY", violations[0])
        self.assertIn("no such constant", violations[0])

    def test_derived_guard_against_defined_constant_passes(self):
        mode_text = self._stub_action_guard("@($STUCK_ACTION_VOCABULARY)) ;;")
        lib_text = "STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'\n"
        tmp, root = self._synthetic_root(mode_text, lib_text)
        try:
            violations = gate.check_action_vocab_derivations(root)
        finally:
            tmp.cleanup()
        self.assertEqual(violations, [])

    def test_coherence_subsets_are_not_hand_copies(self):
        # The status/action coherence sub-cases deliberately restrict
        # to subsets (success requires none, failure a filing action)
        # at a deeper indent; they are not the vocabulary guard's
        # site and must not be flagged.
        mode_text = (
            '  case "$stuck_action" in\n'
            "    @($STUCK_ACTION_VOCABULARY)) ;;\n"
            "    *)\n"
            '      echo refused >&2\n'
            "      ;;\n"
            "  esac\n"
            '  if true; then\n'
            '    case "$stuck_action" in\n'
            "      unknown|none) ;;\n"
            "      *)\n"
            '        echo refused >&2\n'
            "        ;;\n"
            "    esac\n"
            "  fi\n"
        )
        lib_text = "STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'\n"
        tmp, root = self._synthetic_root(mode_text, lib_text)
        try:
            violations = gate.check_action_vocab_derivations(root)
        finally:
            tmp.cleanup()
        self.assertEqual(violations, [])

    def test_missing_notify_library_is_reported_not_skipped(self):
        # A root without the notify split reports it, so NOTIFY_LIB
        # cannot silently go stale after a move.
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            violations = gate.check_action_vocab_derivations(root)
        self.assertEqual(len(violations), 1)
        self.assertIn("notify library not found", violations[0])


if __name__ == "__main__":
    unittest.main()


class CliAndMissingFileTests(unittest.TestCase):
    """The CLI entry point and the missing-script report, covered."""

    def test_main_passes_on_the_real_tree(self):
        # The `main()` happy path on the real repository (the same
        # statement test_real_tree_passes_clean holds through
        # check_all; this one exercises the entry point end to end,
        # including the OK banner).
        import contextlib
        import io

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = gate.main([])
        self.assertEqual(code, 0)
        self.assertIn("mode-arm lockstep: OK", stdout.getvalue())

    def test_main_fails_with_error_annotations_when_violating(self):
        # A synthetic-root violation surfaces through the CLI as the
        # FAIL banner on stdout and ::error:: lines on stderr, exit 1.
        import contextlib
        import io
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in gate.DISPATCH_SCRIPTS:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                # One script violates (missing error-string name), the
                # other exists cleanly.
                if rel.endswith("workflow_failure_notify.sh"):
                    (root / rel).write_text(
                        _synthetic_script(["alpha-mode", "new-mode"], ["alpha-mode"]),
                        encoding="utf-8",
                    )
                else:
                    (root / rel).write_text(
                        _synthetic_script(["beta-mode"], ["beta-mode"]),
                        encoding="utf-8",
                    )
            stderr = io.StringIO()
            stdout = io.StringIO()
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
                code = gate.main_with_root(root)
        self.assertEqual(code, 1)
        self.assertIn("mode-arm lockstep: FAIL", stdout.getvalue())
        self.assertIn("new-mode", stderr.getvalue())
        self.assertIn("::error::", stderr.getvalue())

    def test_missing_dispatch_script_is_reported_not_skipped(self):
        # A root missing one of DISPATCH_SCRIPTS reports it, so the
        # constant cannot silently go stale after a split moves a
        # script.
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            violations = gate.check_all(root)
        # The empty root also lacks the notify library, so the
        # vocabulary-derivation check adds its own report (#1192).
        self.assertEqual(
            len(violations), len(gate.DISPATCH_SCRIPTS) + 1, violations
        )
        for rel in gate.DISPATCH_SCRIPTS:
            self.assertTrue(
                any(
                    rel in v and "dispatch script not found" in v for v in violations
                ),
                violations,
            )

    def test_arms_after_the_error_arm_are_not_vouched_for(self):
        # `*)` ends the dispatch: a (malformed or adversarial) script
        # with arms after the error arm must not have them counted as
        # modes, the same rule test_error_arm_is_not_a_mode pins for
        # the arm itself.
        script = "\n".join(
            [
                "#!/usr/bin/env bash",
                'case "$mode" in',
                "  real-mode)",
                "    require REPOSITORY",
                "    ;;",
                "  *)",
                '    echo "script: unknown mode \'$mode\' (expected real-mode)" >&2',
                "    ;;",
                "  unreachable-mode)",
                "    :",
                "    ;;",
                "esac",
            ]
        )
        self.assertEqual(gate.mode_arms(script), ["real-mode"])

    def test_no_arms_with_error_string_reports_no_arms(self):
        # The parser finds the dispatch but no arm headers: the
        # no-arms violation, not a crash.
        script = "\n".join(
            [
                "#!/usr/bin/env bash",
                'case "$mode" in',
                "  *)",
                '    echo "script: unknown mode \'$mode\' (expected alpha-mode)" >&2',
                "    ;;",
                "esac",
            ]
        )
        violations = gate.check_script(script, "synthetic.sh")
        self.assertEqual(len(violations), 1)
        self.assertIn("dispatch arms found", violations[0])


class InvocationPinTests(unittest.TestCase):
    """The third lockstep site (issue #1068): every arm is invoked."""

    def _write_tree(
        self, root: Path, arms: list[str], invoked: list[str]
    ) -> None:
        """A synthetic repo: both dispatch scripts with ``arms``; the notify
        suites invoke exactly ``invoked`` (the patrol suite invokes all
        its arms so only the notify side is under test unless overridden).
        """
        scripts = root / "scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        notify = _synthetic_script(arms, arms)
        (scripts / "workflow_failure_notify.sh").write_text(notify, encoding="utf-8")
        patrol_arms = ["p-one"]
        (scripts / "startup_failure_patrol.sh").write_text(
            _synthetic_script(patrol_arms, patrol_arms), encoding="utf-8"
        )
        suite_lines = ['#!/usr/bin/env bash', 'SCRIPT="scripts/workflow_failure_notify.sh"']
        for arm in invoked:
            suite_lines.append(f'output=$("$SCRIPT" {arm} 2>&1)')
        (scripts / "test_workflow_failure_notify_main.sh").write_text(
            "\n".join(suite_lines) + "\n", encoding="utf-8"
        )
        patrol_lines = [
            "#!/usr/bin/env bash",
            'SCRIPT="scripts/startup_failure_patrol.sh"',
            'output=$("$SCRIPT" p-one 2>&1)',
        ]
        (scripts / "test_startup_failure_patrol.sh").write_text(
            "\n".join(patrol_lines) + "\n", encoding="utf-8"
        )

    def test_real_tree_passes_clean_with_invocations(self):
        # The held statement, extended: every arm of both dispatch
        # scripts is invoked by its suites today (13 notify arms across
        # the 11 notify suites, 5 patrol arms in the patrol suite).
        self.assertEqual(gate.check_all(REPO_ROOT), [])

    def test_uninvoked_arm_fails_with_the_arm_named(self):
        # The exact miss the pin exists to catch: a mode that landed
        # with its error-string name (so the two-site pins stay green)
        # but no suite invocation - dispatchable and untested.
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_tree(
                root, ["alpha-mode", "ghost-mode"], invoked=["alpha-mode"]
            )
            violations = gate.check_all(root)
        self.assertTrue(
            any(
                "ghost-mode" in v and "never invoked" in v for v in violations
            ),
            violations,
        )
        # The other arms are not flagged.
        self.assertFalse(
            any("alpha-mode" in v and "never invoked" in v for v in violations),
            violations,
        )
        self.assertFalse(
            any("p-one" in v and "never invoked" in v for v in violations),
            violations,
        )

    def test_vanished_suite_corpus_fails_not_greens(self):
        # A glob that matches nothing (the suites moved or were
        # renamed) reads as a red gate, never as a vacuously green
        # pin: the empty corpus fails every arm.
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_tree(root, ["alpha-mode"], invoked=["alpha-mode"])
            # Remove the suite files: the corpus is now empty.
            for p in (root / "scripts").glob("test_workflow_failure_notify*.sh"):
                p.unlink()
            violations = gate.check_all(root)
        self.assertTrue(
            any(
                "alpha-mode" in v and "never invoked" in v for v in violations
            ),
            violations,
        )

    def test_prefixed_arm_name_does_not_satisfy_neighbor(self):
        # `"$SCRIPT" alpha-mode` must not satisfy an arm named
        # `alpha-mode-2`: the invocation guard's boundary.
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_tree(
                root, ["alpha-mode", "alpha-mode-2"], invoked=["alpha-mode"]
            )
            violations = gate.check_all(root)
        self.assertTrue(
            any(
                "alpha-mode-2" in v and "never invoked" in v for v in violations
            ),
            violations,
        )
        self.assertFalse(
            any(
                v.startswith("scripts/workflow_failure_notify.sh")
                and "alpha-mode" in v
                and "alpha-mode-2" not in v
                and "never invoked" in v
                for v in violations
            ),
            violations,
        )
