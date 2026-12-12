"""Tests for scripts/check_contributing_count_drift.py (count-drift gate).

Implements the tap-side adoption of the count-drift gate accepted in
kubestellar/console#25685 (option A). The gate pins CONTRIBUTING.md's
two local-gates suite counts to the suites themselves; this suite holds
it to the same red-first discipline the sibling gate suites
(``test_check_workflow_*.py``) take:

* the mechanism tests build synthetic repositories (a CONTRIBUTING.md
  plus scripts/ trees) so every failure mode fires on a fixture rather
  than waiting for real drift: an overstated count (a suite lands
  without the doc), an understated count (a hand correction ahead of
  the suite), a missing claim line, a missing file, and the real-repo
  pass;
* the counting-derivation tests pin the two derivations against the
  behaviours that make them agree with what CI runs: the python count
  includes inherited ``test*`` methods (the burst-tracker suite's
  subclassing shape, which a static ``def test_`` grep undercounts),
  and the shell count excludes the shared ``test_lib.sh``
  scaffolding but not the runner itself (it never matches the
  pattern).

Red-first verified: with the gate's comparison removed, every
mismatch test fails; with the count anchored at the pre-PR doc value
(676), ``check_contributing_count_drift.py`` exits 1 naming the drift.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import check_contributing_count_drift as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

# The local-gates comment shape CONTRIBUTING.md carries today, with
# placeholder counts the fixtures control.
_PY_CLAIM_TMPL = (
    "# \"unit tests + drift check\": all scripts/test_*.py "
    "({py} tests at the\n"
    "# 2026-12-11 count; scripts/unittest_summary.sh prints the live "
    "tests_run\n"
    "# in its UNITTEST_SUMMARY: line) + coverage ratchet\n"
)
_SH_CLAIM_TMPL = (
    "# \"unit tests + drift check\": all scripts/test_*.sh ({sh} tests)\n"
)


def _contributing(py: int, sh: int) -> str:
    return _PY_CLAIM_TMPL.format(py=py) + _SH_CLAIM_TMPL.format(sh=sh)


def _make_repo(
    tmp: str,
    *,
    py_count_claim: int,
    sh_count_claim: int,
    py_bodies: dict[str, str] | None = None,
    sh_names: list[str] | None = None,
    contributing: str | None = None,
) -> Path:
    """A synthetic repo: CONTRIBUTING.md plus the two suite trees.

    ``py_bodies`` maps a ``test_*.py`` filename to its source; the
    default pair holds one base TestCase with two tests and a subclass
    re-running one of them, so the inherited-method counting is
    exercised by default. ``sh_names`` lists the ``test_*.sh`` files to
    create (plain empty files; the shell count is a file count).
    """
    root = Path(tmp)
    (root / "scripts").mkdir(parents=True)
    py_bodies = py_bodies if py_bodies is not None else {
        "test_alpha.py": (
            "import unittest\n"
            "\n"
            "class AlphaTests(unittest.TestCase):\n"
            "    def test_one(self):\n"
            "        pass\n"
            "\n"
            "    def test_two(self):\n"
            "        pass\n"
            "\n"
            "class AlphaSubTests(AlphaTests):\n"
            "    def test_sub(self):\n"
            "        pass\n"
        ),
    }
    for name, body in py_bodies.items():
        (root / "scripts" / name).write_text(body, encoding="utf-8")
    for name in sh_names if sh_names is not None else ["test_a.sh", "test_b.sh"]:
        (root / "scripts" / name).write_text("", encoding="utf-8")
    text = contributing if contributing is not None else _contributing(
        py_count_claim, sh_count_claim
    )
    (root / "CONTRIBUTING.md").write_text(text, encoding="utf-8")
    return root


class CountingDerivationTests(unittest.TestCase):
    """The two derivations must agree with what CI actually runs."""

    def test_python_count_includes_inherited_methods(self):
        # The burst-tracker suite's shape: subclasses re-run the base
        # class's tests, so unittest counts them per subclass. A static
        # `def test_` grep would say 3; the loader-compatible count is
        # 5 (AlphaTests: test_one, test_two; AlphaSubTests: test_one,
        # test_two, test_sub).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=0, sh_count_claim=0)
            self.assertEqual(gate.python_suite_count(root), 5)

    def test_python_count_is_zero_for_no_suites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                py_count_claim=0,
                sh_count_claim=0,
                py_bodies={},
                sh_names=[],
            )
            self.assertEqual(gate.python_suite_count(root), 0)

    def test_python_count_skips_non_callable_test_attributes(self):
        # unittest's loader only collects attributes it can call, so a
        # `test_data = {...}` class-level fixture constant (a plausible
        # name for one) runs zero tests while still being `dir()`-visible
        # with a `test` prefix. Without the callable() check the gate
        # would report one more than CI runs and fail "wrong" with the
        # suite green - the reviewer's note on PR #970. Red-first: the
        # pristine gate counted 2 here (reproduced 2026-12-11); the
        # loader runs 1, so the fixed count must say 1.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                py_count_claim=0,
                sh_count_claim=0,
                py_bodies={
                    "test_fixture.py": (
                        "import unittest\n"
                        "\n"
                        "class FixtureTests(unittest.TestCase):\n"
                        "    def test_runs(self):\n"
                        "        pass\n"
                        "\n"
                        "FixtureTests.test_data = {\"not\": \"a test method\"}\n"
                    ),
                },
            )
            self.assertEqual(gate.python_suite_count(root), 1)

    def test_python_count_fails_loudly_on_an_unimportable_suite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                py_count_claim=0,
                sh_count_claim=0,
                py_bodies={"test_broken.py": "import does_not_exist_xyz\n"},
            )
            with self.assertRaises(ImportError):
                gate.python_suite_count(root)

    def test_shell_count_excludes_the_shared_scaffolding(self):
        # run_shell_tests.sh's own exclusion: test_lib.sh is sourced
        # scaffolding, not a suite. The runner itself is not named
        # test_*.sh, so its self-exclusion guard never fires here.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                py_count_claim=0,
                sh_count_claim=0,
                sh_names=["test_a.sh", "test_b.sh", "test_lib.sh"],
            )
            self.assertEqual(gate.shell_suite_count(root), 2)

    def test_shell_count_is_zero_for_no_suites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp, py_count_claim=0, sh_count_claim=0, sh_names=[]
            )
            self.assertEqual(gate.shell_suite_count(root), 0)


class DocumentedCountsTests(unittest.TestCase):
    """The doc-side anchors: what counts, and what fails loudly."""

    def test_both_counts_are_extracted(self):
        counts = gate.documented_counts(_contributing(732, 36))
        self.assertEqual(counts, {"py": 732, "sh": 36})

    def test_re_wrapped_claim_still_matches(self):
        # The claim sentence may be re-flowed across lines (the doc is
        # prose inside a comment block); only the integer is pinned.
        text = _contributing(10, 20).replace(
            "all scripts/test_*.py (10", "all\n  scripts/test_*.py ( 10"
        )
        self.assertEqual(gate.documented_counts(text), {"py": 10, "sh": 20})

    def test_missing_py_claim_exits_2(self):
        with self.assertRaises(SystemExit) as raised:
            gate.documented_counts(_SH_CLAIM_TMPL.format(sh=36))
        self.assertEqual(raised.exception.code, 2)

    def test_missing_sh_claim_exits_2(self):
        with self.assertRaises(SystemExit) as raised:
            gate.documented_counts(_PY_CLAIM_TMPL.format(py=732))
        self.assertEqual(raised.exception.code, 2)


class MismatchTests(unittest.TestCase):
    """The comparison: each direction fails, agreement passes."""

    def test_matching_counts_report_no_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=5, sh_count_claim=2)
            self.assertEqual(gate.mismatches(root), [])

    def test_overstated_python_count_is_reported(self):
        # The #952 shape, and this PR's own starting state: suites
        # landed, the doc still carries yesterday's number.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=676, sh_count_claim=2)
            self.assertEqual(
                gate.mismatches(root),
                [
                    "  - scripts/test_*.py: CONTRIBUTING.md says 676, "
                    "the suite holds 5"
                ],
            )

    def test_understated_python_count_is_reported(self):
        # The reverse drift: a count corrected by hand ahead of the
        # suites (or a suite removed without the doc).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=1, sh_count_claim=2)
            self.assertEqual(
                gate.mismatches(root),
                [
                    "  - scripts/test_*.py: CONTRIBUTING.md says 1, "
                    "the suite holds 5"
                ],
            )

    def test_overstated_shell_count_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=5, sh_count_claim=99)
            self.assertEqual(
                gate.mismatches(root),
                [
                    "  - scripts/test_*.sh: CONTRIBUTING.md says 99, "
                    "the suite holds 2"
                ],
            )

    def test_both_mismatches_are_reported_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=1, sh_count_claim=1)
            findings = gate.mismatches(root)
            self.assertEqual(len(findings), 2)
            self.assertIn("scripts/test_*.py", findings[0])
            self.assertIn("scripts/test_*.sh", findings[1])

    def test_missing_contributing_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            with self.assertRaises(SystemExit) as raised:
                gate.mismatches(root)
            self.assertEqual(raised.exception.code, 2)

    def test_missing_scripts_dir_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CONTRIBUTING.md").write_text(
                _contributing(1, 1), encoding="utf-8"
            )
            with self.assertRaises(SystemExit) as raised:
                gate.mismatches(root)
            self.assertEqual(raised.exception.code, 2)


class CliTests(unittest.TestCase):
    """The CLI wrapper: exit codes and the failure prose."""

    def test_pass_exits_0_and_prints_the_ok_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=5, sh_count_claim=2)
            self.assertEqual(gate.main(["--root", str(root)]), 0)

    def test_mismatch_exits_1_and_names_the_remedy_on_stderr(self):
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, py_count_claim=676, sh_count_claim=2)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = gate.main(["--root", str(root)])
            self.assertEqual(code, 1)
            text = err.getvalue()
            self.assertIn("CONTRIBUTING.md says 676", text)
            self.assertIn("the suite holds 5", text)
            self.assertIn("check_contributing_count_drift.py", text)

    def test_default_root_is_this_repository(self):
        # The CLI with no --root checks the checkout the suite runs in.
        self.assertEqual(gate.main([]), 0)


class RealRepoTests(unittest.TestCase):
    """The real repository: the doc's counts equal the suites' counts.

    This is the gate's CI wiring: validate-formulae.yml's "Run all
    scripts/test_*.py unit tests" step discovers this suite on every
    pull_request (the PR trigger carries no paths filter) and on every
    push that touches ``scripts/test_*.py``, plus the daily scheduled
    catch-up run, so a CONTRIBUTING.md count that drifts from the
    suites fails the "unit tests + drift check" context on the PR that
    caused it (or, for a main-side doc-only edit, on the next daily
    run). The workflow-side ``run:`` step in actionlint.yml's
    workflow-paths job would also cover main-side doc-only pushes
    immediately; that edit lives under ``.github/workflows/`` and needs
    a workflows-capable lane or a maintainer, tracked separately.
    """

    def test_real_repo_has_no_drift(self):
        self.assertEqual(gate.mismatches(REPO_ROOT), [])


if __name__ == "__main__":
    unittest.main()
