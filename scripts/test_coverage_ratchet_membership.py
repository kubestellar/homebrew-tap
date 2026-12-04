"""Gate: every CI-invoked production script must be on the 100% ratchet.

Implements the gate accepted in kubestellar/homebrew-tap#816 (maintainer
decision, 2026-12-04). Three landed changes each forgot to add a new
CI-invoked production script to the coverage ratchet's include list, and
each time the miss was caught only after the module had already shipped:

  * #510 missed ``scripts/formula_test_fixtures.py``;
  * #518 missed ``scripts/coverage_gate.py`` itself (the gate was not
    guarded);
  * #814 missed ``scripts/check_workflow_paths.py`` (#793) and
    ``scripts/check_workflow_timeouts.py`` (#807).

The ratchet membership list in ``.coveragerc`` (kept in sync with
``scripts/coverage_gate.py``'s ``--include`` default by
``scripts/test_coverage_gate_include_parity.py``) is maintained by hand,
and nothing failed when a new production script that CI invokes was
simply absent from it: the parity test enforces that the two lists are
identical, non-empty and point at existing files, not that they are
complete. A module could be 100% covered by unit tests and still
silently un-ratcheted, so a regression below the floor landed green.

This test closes that gap by making membership mandatory-by-default. It
collects every non-test ``scripts/*.py`` module a workflow invokes
(directly or one import level deep, exactly what
``scripts/check_workflow_paths.py``'s ``referenced_files()`` returns
today) and fails while any collected module is missing from
``.coveragerc``'s ``[run] include`` list. The escape hatch is a literal
exclusion in ``RATCHET_EXCLUSIONS`` below, which must carry a reason
comment, so an opt-out is always a diff line a reviewer can question.

Runs as part of the existing ``scripts/test_*.py`` discovery in
``.github/workflows/validate-formulae.yml``'s "Run all scripts/test_*.py
unit tests" step: no new workflow job, no new tooling.
"""
from __future__ import annotations

import configparser
import tempfile
import unittest
from pathlib import Path

import check_workflow_paths as workflow_paths

REPO_ROOT = Path(__file__).resolve().parent.parent

# Modules deliberately excluded from mandatory ratchet membership. An
# entry must name a module CI actually invokes (the stale-exclusion test
# below fails otherwise) and must carry a reason comment, so every
# opt-out is a diff line a reviewer can question (#816).
RATCHET_EXCLUSIONS: frozenset[str] = frozenset(
    {
        # scripts/__init__.py: the scripts package marker / sys.path
        # shim. It carries no production logic, only the import-path
        # setup the test modules need (see its module docstring), so the
        # 100% floor does not apply to it.
        "scripts/__init__.py",
    }
)


def _ci_invoked_scripts(root: Path) -> dict[str, set[str]]:
    """Map each non-test ``scripts/*.py`` module CI invokes to its workflows.

    A module counts as invoked when any ``.github/workflows/*.yml`` or
    ``*.yaml`` names it, directly or one import level deep - exactly the
    dependency set ``check_workflow_paths.py``'s ``referenced_files()``
    computes for its own gate, reused here so the two gates can never
    disagree about what CI runs.
    """
    workflow_dir = root / ".github" / "workflows"
    workflows = sorted(workflow_dir.glob("*.yml")) + sorted(workflow_dir.glob("*.yaml"))
    collected: dict[str, set[str]] = {}
    for workflow in workflows:
        rel = workflow.relative_to(root).as_posix()
        text = workflow.read_text(encoding="utf-8")
        for ref in workflow_paths.referenced_files(root, rel, text):
            name = Path(ref).name
            if ref.startswith("scripts/") and ref.endswith(".py") and not name.startswith("test_"):
                collected.setdefault(ref, set()).add(rel)
    return collected


def _ratchet_modules(root: Path) -> set[str]:
    """The ``[run] include`` module set from ``root``'s ``.coveragerc``."""
    parser = configparser.ConfigParser()
    with (root / ".coveragerc").open(encoding="utf-8") as handle:
        parser.read_file(handle)
    raw = parser["run"]["include"]
    return {line.strip() for line in raw.splitlines() if line.strip()}


def _missing_ratchet_modules(
    root: Path, exclusions: frozenset[str] = RATCHET_EXCLUSIONS
) -> list[str]:
    """Sorted CI-invoked production modules absent from the ratchet."""
    invoked = _ci_invoked_scripts(root)
    return sorted(set(invoked) - _ratchet_modules(root) - exclusions)


def _remedy(missing: list[str], invoked: dict[str, set[str]]) -> str:
    """The failure message naming the module and the two files to edit."""
    lines = ["CI-invoked production script(s) missing from the 100% coverage ratchet:"]
    for module in missing:
        lines.append(f"  {module}  (invoked via {', '.join(sorted(invoked[module]))})")
    lines += [
        "",
        "Add each module to BOTH of these files (they must stay in sync;",
        "scripts/test_coverage_gate_include_parity.py fails if only one changes):",
        "  * .coveragerc's [run] include list",
        "  * scripts/coverage_gate.py's --include default",
        "",
        "If partial coverage is deliberate, name the module in RATCHET_EXCLUSIONS",
        "in scripts/test_coverage_ratchet_membership.py with a reason comment,",
        "so the opt-out is a diff line a reviewer can question",
        "(kubestellar/homebrew-tap#816).",
    ]
    return "\n".join(lines)


SYNTHETIC_WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
jobs:
  demo:
    runs-on: ubuntu-latest
    steps:
      - run: python3 scripts/{invoked}
"""


def _make_repo(
    tmp: str,
    ratchet: list[str],
    invoked: str,
    invoked_body: str = "SENTINEL = 0\n",
    extra_files: dict[str, str] | None = None,
) -> Path:
    """A minimal repo whose demo workflow invokes ``scripts/<invoked>``.

    ``ratchet`` is the ``.coveragerc`` include list to plant, so a test
    can control exactly which modules the synthetic ratchet covers.
    """
    root = Path(tmp)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / "scripts").mkdir()
    include = "".join(f"    {entry}\n" for entry in ratchet)
    (root / ".coveragerc").write_text(f"[run]\ninclude =\n{include}", encoding="utf-8")
    (root / ".github" / "workflows" / "demo.yml").write_text(
        SYNTHETIC_WORKFLOW.format(invoked=invoked), encoding="utf-8"
    )
    (root / "scripts" / invoked).write_text(invoked_body, encoding="utf-8")
    for name, body in (extra_files or {}).items():
        (root / "scripts" / name).write_text(body, encoding="utf-8")
    return root


class MechanismTests(unittest.TestCase):
    """The gate fires on a synthetic repo, so real drift fails CI."""

    def test_invoked_module_missing_from_ratchet_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=["scripts/unrelated.py"], invoked="prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), ["scripts/prod_helper.py"])

    def test_invoked_module_listed_in_ratchet_is_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=["scripts/prod_helper.py"], invoked="prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_excluded_module_is_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=[], invoked="prod_helper.py")
            self.assertEqual(
                _missing_ratchet_modules(root, frozenset({"scripts/prod_helper.py"})),
                [],
            )

    def test_helper_imported_by_invoked_script_is_reported(self):
        # One import level deep: a helper the CI-invoked script imports
        # is as production as the script itself, so it must be ratcheted
        # too (the same expansion check_workflow_paths.py applies).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                invoked_body="import helper_mod\n",
                extra_files={"helper_mod.py": "VALUE = 1\n"},
            )
            self.assertEqual(_missing_ratchet_modules(root), ["scripts/helper_mod.py"])

    def test_test_modules_are_never_collected(self):
        # scripts/test_*.py files are tests, not production: the
        # membership duty does not apply to them (see the .coveragerc
        # comment for why they are excluded from the 100% floor).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=[], invoked="test_prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_repo_without_workflows_collects_nothing(self):
        # An empty workflow directory must not crash the collection (and
        # the real-repo test below guards against it passing vacuously).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / ".coveragerc").write_text("[run]\ninclude =\n", encoding="utf-8")
            self.assertEqual(_ci_invoked_scripts(root), {})
            self.assertEqual(_missing_ratchet_modules(root), [])


class RealRepoTests(unittest.TestCase):
    maxDiff = None

    def test_every_ci_invoked_production_script_is_ratcheted(self):
        invoked = _ci_invoked_scripts(REPO_ROOT)
        # Layout guard: an empty collection means the workflow directory
        # moved or the glob stopped matching, not a clean pass - the gate
        # would go green while checking nothing (the same silent-skip
        # class the parity test's non-empty assertion guards against).
        self.assertTrue(invoked, "no workflows scanned; repository layout changed?")
        missing = _missing_ratchet_modules(REPO_ROOT)
        self.assertEqual(missing, [], msg=_remedy(missing, invoked))

    def test_every_exclusion_names_a_module_ci_actually_invokes(self):
        # A stale exclusion (module renamed, retired, or no longer named
        # by any workflow) matches nothing and rots the allowlist into
        # an unreviewable grab-bag; delete it instead.
        invoked = _ci_invoked_scripts(REPO_ROOT)
        for module in sorted(RATCHET_EXCLUSIONS):
            self.assertIn(
                module,
                invoked,
                msg=(
                    f"{module} is excluded from the ratchet but CI no longer "
                    "invokes it; delete the stale exclusion."
                ),
            )


if __name__ == "__main__":
    unittest.main()
