r"""Behavior tests for ``scripts/check_action_vocabulary_derivation.py`` -
the derivation gate that holds the canary-summary action guards to their
``*_ACTION_VOCABULARY`` constants (issue #1192).

The issue verified red-first on main ``e4c200f`` that the widening
direction was invisible to every gate: adding a typo'd member
(``coment``) to only a guard's hand-copied ``case`` spelling left every
suite green, because the suites pin the refusal of values *outside* the
vocabulary, never that the spelling *equals* the constant. The fix made
each guard call the shared ``in_action_vocabulary`` helper with its
constant, and this gate holds that state in both directions.

These tests pin the gate's contract on the real tree and on synthetic
trees (the ``test_check_mode_arm_lockstep.py`` convention):

- the real tree passes clean (the six guards derive from their
  constants today);
- a hand-copied ``case`` spelling (the pre-fix state, and the
  typo'd-member repro the issue verified) fails with the line named;
- a guard calling the helper with an undefined constant fails;
- a constant with no guard call fails (dead vocabulary);
- two guards naming one constant fail (the duplicated-copy shape);
- a guard reading one leg's variable against another leg's constant
  fails (the crossed-constant shape);
- a helper that stops comparing members whole fails (the metacharacter
  hole);
- the absent helper fails with the restore guidance.

Standard-library ``unittest`` only, matching the sibling gate suites.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_action_vocabulary_derivation as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

# A minimal library: two constants and the helper, the real shapes the
# gate parses.
LIB = """#!/usr/bin/env bash
# synthetic notify_lib (gate tests)
FIRST_ACTION_VOCABULARY='none|issue|comment|unknown'
SECOND_ACTION_VOCABULARY='none|issue|comment|skipped|unknown'
in_action_vocabulary() {
  local value="$1" vocabulary="$2" member
  local IFS='|'
  for member in $vocabulary; do
    if [ "$member" = "$value" ]; then
      return 0
    fi
  done
  return 1
}
"""

# A minimal mode: two derived guards, the green baseline the broken
# cases mutate.
MODE = """#!/usr/bin/env bash
# synthetic canary-summary (gate tests)
first_action="${FIRST_ACTION:-unknown}"
second_action="${SECOND_ACTION:-unknown}"
if ! in_action_vocabulary "$first_action" "$FIRST_ACTION_VOCABULARY"; then
  echo "first refused" >&2
  exit 1
fi
if ! in_action_vocabulary "$second_action" "$SECOND_ACTION_VOCABULARY"; then
  echo "second refused" >&2
  exit 1
fi
"""


def _tree(
    lib: str = LIB,
    mode: str = MODE,
) -> Path:
    """A synthetic repository tree carrying the given halves."""
    root = Path(tempfile.mkdtemp(prefix="vocab-gate-"))
    (root / "scripts" / "notify-modes").mkdir(parents=True)
    (root / "scripts" / "notify-modes" / "notify_lib.sh").write_text(
        lib, encoding="utf-8"
    )
    (root / "scripts" / "notify-modes" / "canary-summary.sh").write_text(
        mode, encoding="utf-8"
    )
    return root


class GreenFirstTests(unittest.TestCase):
    """The real tree passes: the six guards derive today."""

    def test_real_tree_passes(self) -> None:
        self.assertEqual(gate.check_all(REPO_ROOT), [])

    def test_main_green_tree_prints_ok(self) -> None:
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gate.main(["--root", str(REPO_ROOT)])
        self.assertEqual(code, 0)
        self.assertIn("action-vocabulary derivation gate: OK", out.getvalue())


class BrokenTreeTests(unittest.TestCase):
    """Every violation the gate exists to catch, one mutation each."""

    def test_agreeing_tree_passes_clean(self) -> None:
        self.assertEqual(gate.check_all(_tree()), [])

    def test_hand_copied_case_spelling_fails(self) -> None:
        # The pre-fix state and the issue's typo'd-member repro: a
        # case arm spelling the full vocabulary as literals. The gate
        # must name the line, so a reverted guard cannot hide.
        mode = MODE.replace(
            'if ! in_action_vocabulary "$first_action" '
            '"$FIRST_ACTION_VOCABULARY"; then\n'
            '  echo "first refused" >&2\n'
            "  exit 1\n"
            "fi",
            'case "$first_action" in\n'
            "    none|issue|comment|coment|unknown) ;;\n"
            "    *)\n"
            '      echo "first refused" >&2\n'
            "      exit 1\n"
            "      ;;\n"
            "  esac",
        )
        self.assertNotEqual(mode, MODE)  # the mutation applied
        violations = gate.check_all(_tree(mode=mode))
        self.assertTrue(
            any("hand-copied case spelling" in v for v in violations),
            violations,
        )

    def test_guard_naming_undefined_constant_fails(self) -> None:
        mode = MODE.replace('"$FIRST_ACTION_VOCABULARY"', '"$THIRD_ACTION_VOCABULARY"')
        violations = gate.check_all(_tree(mode=mode))
        self.assertTrue(
            any("does not define" in v for v in violations), violations
        )
        # The orphaned FIRST constant fails the census too, in the
        # other direction.
        self.assertTrue(
            any("no in_action_vocabulary guard" in v for v in violations),
            violations,
        )

    def test_orphaned_constant_fails(self) -> None:
        lib = LIB.replace(
            "SECOND_ACTION_VOCABULARY='none|issue|comment|skipped|unknown'\n",
            "SECOND_ACTION_VOCABULARY='none|issue|comment|skipped|unknown'\n"
            "THIRD_ACTION_VOCABULARY='none|issue|comment|unknown'\n",
        )
        violations = gate.check_all(_tree(lib=lib))
        self.assertTrue(
            any(
                "THIRD_ACTION_VOCABULARY constant has no" in v
                for v in violations
            ),
            violations,
        )

    def test_duplicated_guard_fails(self) -> None:
        mode = MODE + (
            'if ! in_action_vocabulary "$first_action" '
            '"$FIRST_ACTION_VOCABULARY"; then\n'
            "  exit 1\n"
            "fi\n"
        )
        violations = gate.check_all(_tree(mode=mode))
        self.assertTrue(
            any("2 in_action_vocabulary calls" in v for v in violations),
            violations,
        )

    def test_crossed_constant_fails(self) -> None:
        # A guard reading first_action against SECOND's constant: the
        # run-time refusal shape the prefix pin exists to catch before
        # a canary run hits it.
        mode = MODE.replace(
            'in_action_vocabulary "$first_action" "$FIRST_ACTION_VOCABULARY"',
            'in_action_vocabulary "$first_action" "$SECOND_ACTION_VOCABULARY"',
        )
        violations = gate.check_all(_tree(mode=mode))
        self.assertTrue(
            any("family prefix does not match" in v for v in violations),
            violations,
        )

    def test_helper_lost_whole_member_comparison_fails(self) -> None:
        lib = LIB.replace(
            'if [ "$member" = "$value" ]; then',
            "case $member in $value) ;; esac",
        )
        violations = gate.check_all(_tree(lib=lib))
        self.assertTrue(
            any("no longer" in v and "members whole" in v for v in violations),
            violations,
        )

    def test_absent_helper_fails(self) -> None:
        lib = "#!/usr/bin/env bash\nFIRST_ACTION_VOCABULARY='none|issue'\n"
        violations = gate.check_all(_tree(lib=lib))
        self.assertTrue(
            any("helper is absent" in v for v in violations), violations
        )

    def test_missing_files_report(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="vocab-gate-empty-"))
        violations = gate.check_all(root)
        self.assertTrue(
            any("missing" in v for v in violations), violations
        )

    def test_main_returns_one_and_prints_guidance(self) -> None:
        mode = MODE.replace(
            'in_action_vocabulary "$first_action" "$FIRST_ACTION_VOCABULARY"',
            'in_action_vocabulary "$first_action" "$MISSING_ACTION_VOCABULARY"',
        )
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gate.main(["--root", str(_tree(mode=mode))])
        self.assertEqual(code, 1)
        self.assertIn("action-vocabulary derivation gate: FAIL", err.getvalue())
        self.assertIn("in_action_vocabulary helper", err.getvalue())


if __name__ == "__main__":
    unittest.main()
