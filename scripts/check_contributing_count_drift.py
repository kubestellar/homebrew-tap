#!/usr/bin/env python3
"""Gate: CONTRIBUTING.md's suite counts must match the suites themselves.

Implements the count-drift gate accepted in kubestellar/console#25685
(option A, ruling 2026-12-11) for this repository's instance of the
class. The ruling's scope names homebrew-tap: CONTRIBUTING.md's
local-gates comment carried "676 tests" for ``scripts/test_*.py`` while
the suite ran 732 (five suites landed in the two days after #954
corrected the previous drift to 676; the shell count was still right at
36). Every correction so far (#910, #954) fixed the number by hand and
re-stated it with a fresh as-of date, so the same drift was one
lands-a-suite-without-touching-the-doc PR away every time - exactly the
class the accepted ruling covers, third instance overall (console
#25653, tap #952, console #25685's INVENTORY counts).

Source-driven, in the spirit of console's
``scripts/check-inventory-count-drift.sh``: the gate recomputes each
count the way the doc's own sentence describes it and fails when the
doc disagrees, so a PR that adds a test file without touching
CONTRIBUTING.md fails in its own CI run instead of drifting until the
next manual recount.

The two pinned claims:

* "all scripts/test_*.py (N tests ...)" — N is the number unittest's
  ``discover -s scripts -p 'test_*.py'`` counts, i.e. the sum of the
  ``test*`` methods of every ``unittest.TestCase`` subclass in every
  discovered module (inherited methods included: the burst-tracker
  suite's subclasses each re-run their base class's five tests, which
  is why a static per-file ``def test_`` grep undercounts by 25). The
  gate counts by importing the discovered modules and asking
  unittest's own loader, so it can never disagree with the number
  ``scripts/unittest_summary.sh`` reports in ``UNITTEST_SUMMARY:``.
  Importing a module runs its module-level code but never executes
  tests, so the gate stays cheap; a module that fails to import fails
  the gate loudly (it would fail the suite itself).
* "all scripts/test_*.sh (N tests)" — N is the number of
  ``scripts/test_*.sh`` files ``scripts/run_shell_tests.sh`` discovers
  (``find -maxdepth 1 -name 'test_*.sh'`` minus the shared
  ``test_lib.sh`` scaffolding; the runner's self-exclusion guard never
  applies because the runner is not named ``test_*.sh``), the same
  total its ``RUN_SHELL_TESTS_SUMMARY:`` record carries.

Both directions fail: a doc that overstates (stale count after suites
land) and a doc that understates (a count corrected by hand ahead of
the suite). The as-of date sentence #954 added stays in the doc; the
gate only pins the integer.

Usage: ``python3 scripts/check_contributing_count_drift.py [--root DIR]``

Exit codes:
    0 — every pinned count matches its source
    1 — at least one mismatch (named on stderr)
    2 — CONTRIBUTING.md or scripts/ missing, or a claim line not found
        (a doc rewrite that moves the claim must update the gate)
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRIBUTING = "CONTRIBUTING.md"
SCRIPTS_DIR = "scripts"

# The two claim anchors. The doc's local-gates comment states each count
# inside a longer sentence; the gate pins only the integer, so the
# as-of-date clause #954 added can be reworded freely. The anchors match
# the claim sentence's stable prefix, not the whole line, so a re-wrap
# cannot hide the claim from the gate.
PY_COUNT_ANCHOR_RE = re.compile(
    r"all\s+scripts/test_\*\.py\s+\(\s*(\d+)\s+tests?\b"
)
SH_COUNT_ANCHOR_RE = re.compile(
    r"all\s+scripts/test_\*\.sh\s+\(\s*(\d+)\s+tests?\b"
)

# The shared shell scaffolding run_shell_tests.sh excludes from its own
# discovery total (its self-exclusion guard names the runner itself,
# which the test_*.sh pattern never matches).
SHELL_EXCLUDED_BASENAMES = frozenset({"test_lib.sh"})


def _fail_hard(message: str) -> "None":  # pragma: no cover - trivial exit
    sys.stderr.write(f"check_contributing_count_drift: {message}\n")
    raise SystemExit(2)


def python_suite_count(root: Path) -> int:
    """Count the tests unittest discovery would run, without running them.

    Mirrors ``unittest.TestLoader.discover``'s counting: every module
    matched by the ``test_*.py`` pattern is imported, and each of its
    ``unittest.TestCase`` subclasses contributes every ``test*``
    attribute (``dir``-visible, so inherited methods count once per
    subclass exactly as they do at run time; callable only, because
    unittest's loader skips non-callable ``test*`` attributes such as
    a ``test_data = {...}`` fixture constant, and the gate must report
    the number the loader runs, not one more). Import errors propagate:
    a module that cannot be imported fails the suite itself, and
    failing here keeps the gate from reporting a count that CI cannot
    reproduce.
    """
    scripts_dir = root / SCRIPTS_DIR
    sys.path.insert(0, str(scripts_dir.resolve()))
    try:
        count = 0
        for path in sorted(scripts_dir.glob("test_*.py")):
            spec = importlib.util.spec_from_file_location(path.stem, path)
            if spec is None or spec.loader is None:  # pragma: no cover
                _fail_hard(f"cannot load {path}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for name in dir(module):
                obj = getattr(module, name)
                if (
                    isinstance(obj, type)
                    and issubclass(obj, unittest.TestCase)
                    and obj is not unittest.TestCase
                ):
                    for attr in dir(obj):
                        if attr.startswith("test") and callable(getattr(obj, attr)):
                            count += 1
        return count
    finally:
        sys.path.pop(0)


def shell_suite_count(root: Path) -> int:
    """Count the suites run_shell_tests.sh discovers under ``scripts/``.

    Same derivation the runner performs: ``test_*.sh`` files at depth 1,
    minus the shared ``test_lib.sh`` scaffolding. The runner's own
    self-exclusion never applies (it is not named ``test_*.sh``).
    """
    scripts_dir = root / SCRIPTS_DIR
    return sum(
        1
        for path in sorted(scripts_dir.glob("test_*.sh"))
        if path.is_file() and path.name not in SHELL_EXCLUDED_BASENAMES
    )


def documented_counts(contributing_text: str) -> dict[str, int]:
    """Extract the two claimed counts from CONTRIBUTING.md's text.

    Returns a dict keyed by ``"py"`` and ``"sh"``. A missing anchor is
    exit 2 (a rewrite that moves or drops the claim must update this
    gate in the same PR, not silently pass it).
    """
    counts: dict[str, int] = {}
    match = PY_COUNT_ANCHOR_RE.search(contributing_text)
    if match is None:
        _fail_hard(
            "no 'all scripts/test_*.py (N tests' claim found in "
            "CONTRIBUTING.md; if the local-gates comment was rewritten, "
            "update PY_COUNT_ANCHOR_RE in check_contributing_count_drift.py "
            "in the same PR"
        )
    counts["py"] = int(match.group(1))
    match = SH_COUNT_ANCHOR_RE.search(contributing_text)
    if match is None:
        _fail_hard(
            "no 'all scripts/test_*.sh (N tests' claim found in "
            "CONTRIBUTING.md; if the local-gates comment was rewritten, "
            "update SH_COUNT_ANCHOR_RE in check_contributing_count_drift.py "
            "in the same PR"
        )
    counts["sh"] = int(match.group(1))
    return counts


def mismatches(root: Path) -> list[str]:
    """One line per claim whose documented count differs from its source."""
    contributing = root / CONTRIBUTING
    if not contributing.is_file():
        _fail_hard(f"{CONTRIBUTING} not found under {root}")
    if not (root / SCRIPTS_DIR).is_dir():
        _fail_hard(f"{SCRIPTS_DIR}/ not found under {root}")
    doc = documented_counts(contributing.read_text(encoding="utf-8"))
    derived = {"py": python_suite_count(root), "sh": shell_suite_count(root)}
    findings: list[str] = []
    for key in ("py", "sh"):
        if doc[key] != derived[key]:
            findings.append(
                f"  - scripts/test_*.{key}: CONTRIBUTING.md says {doc[key]}, "
                f"the suite holds {derived[key]}"
            )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail when CONTRIBUTING.md's local-gates suite counts drift "
            "from the suites themselves (console#25685 class, tap instance)."
        ),
    )
    parser.add_argument(
        "--root",
        default=str(REPO_ROOT),
        help="repository root to check (default: this checkout's root)",
    )
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])
    findings = mismatches(Path(args.root))
    if findings:
        sys.stderr.write(
            "contributing-count-drift: CONTRIBUTING.md's suite counts "
            "differ from the suites:\n" + "\n".join(findings) + "\n"
        )
        sys.stderr.write(
            "\n"
            "  Update the count in CONTRIBUTING.md's local-gates comment in\n"
            "  the same PR that adds or removes a suite, or correct it now\n"
            "  (scripts/unittest_summary.sh and scripts/run_shell_tests.sh\n"
            "  print the live totals in their *_SUMMARY: lines). The\n"
            "  derivation for each count lives in\n"
            "  scripts/check_contributing_count_drift.py.\n"
        )
        return 1
    print(
        "contributing-count-drift: CONTRIBUTING.md's suite counts match "
        "the suites"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
