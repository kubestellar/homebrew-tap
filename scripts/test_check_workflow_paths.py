"""Tests for scripts/check_workflow_paths.py (workflow path-filter gate)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_workflow_paths as gate

WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
    paths:
{push_paths}
  pull_request:
    paths:
{pr_paths}
jobs:
  demo:
    runs-on: ubuntu-latest
    steps:
      - uses: ./.github/actions/local-thing
      - run: bash scripts/run_it.sh
      # scripts/only_in_a_comment.sh must not count
      - run: python3 scripts/tool.py --config .toolrc requirements-dev.txt
"""


def _paths(*patterns: str) -> str:
    return "\n".join(f'      - "{p}"' for p in patterns)


class GlobTests(unittest.TestCase):
    def test_double_star_crosses_separators_single_star_does_not(self):
        self.assertTrue(gate.path_covered("scripts/a/b.sh", ["scripts/**"]))
        self.assertTrue(gate.path_covered("scripts/b.sh", ["scripts/**.sh"]))
        self.assertFalse(gate.path_covered("scripts/a/b.sh", ["scripts/*.sh"]))
        self.assertTrue(gate.path_covered("scripts/lib_x.sh", ["scripts/lib_*.sh"]))

    def test_question_mark_matches_single_non_separator_char(self):
        self.assertTrue(gate.path_covered("scripts/lib_x.sh", ["scripts/lib_?.sh"]))
        self.assertFalse(gate.path_covered("scripts/lib_xy.sh", ["scripts/lib_?.sh"]))
        self.assertFalse(gate.path_covered("scripts/lib_/.sh", ["scripts/lib_?.sh"]))

    def test_negation_removes_earlier_match(self):
        self.assertFalse(gate.path_covered("scripts/x.sh", ["scripts/**", "!scripts/x.sh"]))


class ParseTests(unittest.TestCase):
    def test_paths_blocks_are_attributed_to_their_trigger(self):
        text = WORKFLOW.format(push_paths=_paths("a/**"), pr_paths=_paths("b", "c"))
        self.assertEqual(gate.parse_path_filters(text), {"push": ["a/**"], "pull_request": ["b", "c"]})

    def test_workflow_without_filters_is_ignored(self):
        self.assertEqual(gate.parse_path_filters("on:\n  push:\n    branches: [main]\n"), {})

    def test_paths_block_under_non_gated_trigger_is_skipped(self):
        # `schedule:` has no `paths:` key in real workflows, but the parser
        # must still ignore one if present rather than treating it as push
        # or pull_request (covers the `trigger not in TRIGGERS` branch).
        text = "on:\n  schedule:\n    paths:\n      - 'a/**'\njobs: {}\n"
        self.assertEqual(gate.parse_path_filters(text), {})

    def test_paths_block_with_no_preceding_key_has_no_trigger(self):
        # A `paths:` line with nothing shallower before it (e.g. top of
        # file) never finds a trigger; the reversed-lines scan runs to
        # exhaustion without breaking.
        text = "    paths:\n      - 'a/**'\n"
        self.assertEqual(gate.parse_path_filters(text), {})

    def test_paths_items_run_to_end_of_file_without_break(self):
        # No line follows the last `paths:` item, so the item-collection
        # loop exhausts `lines[idx + 1:]` without hitting its `break`.
        text = "on:\n  push:\n    paths:\n      - 'a/**'\n      - 'b/**'"
        self.assertEqual(gate.parse_path_filters(text), {"push": ["a/**", "b/**"]})


class HelperTests(unittest.TestCase):
    def test_existing_ignores_candidates_that_are_neither_file_nor_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/real.sh").write_text("true\n")
            found = gate._existing(root, {"scripts/real.sh", "scripts/missing.sh"})
            self.assertEqual(found, {"scripts/real.sh"})

    def test_transitive_deps_ignores_non_shell_non_python_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/data.json").write_text('{"lib_helper.sh": true}\n')
            self.assertEqual(gate.transitive_deps(root, "scripts/data.json"), set())


class CheckWorkflowTests(unittest.TestCase):
    def test_workflow_without_paths_filter_reports_no_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            workflow = root / ".github/workflows/unfiltered.yml"
            workflow.write_text("name: unfiltered\non:\n  push:\n    branches: [main]\njobs: {}\n")
            self.assertEqual(gate.check_workflow(root, ".github/workflows/unfiltered.yml"), [])
            self.assertEqual(gate.check_all(root), [])


class RepoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".github/workflows").mkdir(parents=True)
        (self.root / ".github/actions/local-thing").mkdir(parents=True)
        (self.root / ".github/actions/local-thing/action.yml").write_text("name: x\n")
        (self.root / "scripts").mkdir()
        (self.root / "scripts/run_it.sh").write_text('. "$ROOT/scripts/lib_helper.sh"\n')
        (self.root / "scripts/lib_helper.sh").write_text("true\n")
        (self.root / "scripts/tool.py").write_text("import helper_mod\nimport json\n")
        (self.root / "scripts/helper_mod.py").write_text("X = 1\n")
        (self.root / "scripts/only_in_a_comment.sh").write_text("true\n")
        (self.root / ".toolrc").write_text("")
        (self.root / "requirements-dev.txt").write_text("")

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, push: tuple[str, ...], pr: tuple[str, ...]) -> None:
        text = WORKFLOW.format(push_paths=_paths(*push), pr_paths=_paths(*pr))
        (self.root / ".github/workflows/demo.yml").write_text(text)

    def test_complete_filter_passes(self):
        full = ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt")
        self._write(full, full)
        self.assertEqual(gate.check_all(self.root), [])

    def test_missing_files_are_reported_per_trigger(self):
        self._write(("scripts/run_it.sh",), ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"))
        violations = gate.check_all(self.root)
        missing = {v.split("does not cover ")[1] for v in violations}
        self.assertEqual(
            missing,
            {
                ".github/workflows/demo.yml",
                ".github/actions/local-thing/",
                "scripts/lib_helper.sh",
                "scripts/tool.py",
                "scripts/helper_mod.py",
                ".toolrc",
                "requirements-dev.txt",
            },
        )
        self.assertTrue(all(v.startswith(".github/workflows/demo.yml: push.paths") for v in violations))
        self.assertNotIn("scripts/only_in_a_comment.sh", missing)

    def test_shell_script_shell_out_to_python_is_reported(self):
        # Regression test for #830, instance 1: a referenced .sh that
        # executes a scripts/*.py helper (the brew-ci.yml ->
        # verify_release_artifacts.sh -> formula_parser.py shape, spelled
        # `"$PYTHON" "$REPO_ROOT/scripts/formula_parser.py"` in the live
        # case, which REPO_PATH_RE's lookbehind cannot see). The gate must
        # treat the .py as a dependency of the workflow, so a filter that
        # lists only the .sh leaves the .py uncovered.
        (self.root / "scripts/run_it.sh").write_text(
            '. "$ROOT/scripts/lib_helper.sh"\n'
            '"$PYTHON" "$REPO_ROOT/scripts/tool2.py" --flag "$arg"\n'
        )
        (self.root / "scripts/tool2.py").write_text("X = 2\n")
        self._write(("scripts/run_it.sh",), ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"))
        violations = gate.check_all(self.root)
        missing = {v.split("does not cover ")[1] for v in violations}
        self.assertIn("scripts/tool2.py", missing)
        full = ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt")
        self._write(full, full)
        self.assertEqual(gate.check_all(self.root), [])

    def test_shell_script_py_mention_in_comment_is_ignored(self):
        # The comment-stripping half of the .sh -> .py edge: prose in a
        # stripped comment line must not fabricate a dependency (the same
        # rule the workflow-body scan enforces via COMMENT_RE).
        (self.root / "scripts/run_it.sh").write_text(
            '. "$ROOT/scripts/lib_helper.sh"\n'
            "# see scripts/tool2.py for the extraction this used to do\n"
            "true\n"
        )
        (self.root / "scripts/tool2.py").write_text("X = 2\n")
        self._write(("scripts/run_it.sh",), ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"))
        self.assertNotIn("scripts/tool2.py", {v.split("does not cover ")[1] for v in gate.check_all(self.root)})

    def test_shell_script_py_mention_of_missing_file_is_ignored(self):
        # The existence half of the .sh -> .py edge: a scripts/*.py token
        # naming a file that does not exist in the checkout must not count.
        (self.root / "scripts/run_it.sh").write_text(
            '. "$ROOT/scripts/lib_helper.sh"\n'
            '"$PYTHON" "$REPO_ROOT/scripts/no_such_tool.py" --flag\n'
        )
        self._write(("scripts/run_it.sh",), ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"))
        self.assertNotIn(
            "scripts/no_such_tool.py", {v.split("does not cover ")[1] for v in gate.check_all(self.root)}
        )

    def test_mjs_import_of_sibling_mjs_is_reported(self):
        # Regression test for #830, instance 2: a referenced .mjs that
        # imports a sibling scripts/*.mjs (the validate-formulae.yml ->
        # jscpd-ratchet.mjs -> lib_emit_summary.mjs shape). The gate must
        # treat the imported .mjs as a dependency, so a filter that lists
        # only the importer leaves the sibling uncovered. All three
        # specifier spellings the regex accepts (single-quoted, double-
        # quoted, require()) must resolve to the same sibling.
        (self.root / "scripts/ratchet.mjs").write_text(
            "import { spawnSync } from 'node:child_process';\n"
            "import { emitCiSummary } from './lib_emit_summary.mjs';\n"
            "import { other } from \"./lib_emit_summary.mjs\";\n"
            "const extra = require('./lib_emit_summary.mjs');\n"
        )
        (self.root / "scripts/lib_emit_summary.mjs").write_text("export function emitCiSummary() {}\n")
        (self.root / ".github/workflows/demo.yml").write_text(
            WORKFLOW.format(
                push_paths=_paths("scripts/ratchet.mjs"),
                pr_paths=_paths("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"),
            ).replace(
                "      - run: bash scripts/run_it.sh\n",
                "      - run: node scripts/ratchet.mjs\n",
            )
        )
        violations = gate.check_all(self.root)
        missing = {v.split("does not cover ")[1] for v in violations}
        self.assertIn("scripts/lib_emit_summary.mjs", missing)
        # And the same workflow passes once the filter covers the sibling
        # (scripts/** matches scripts/lib_emit_summary.mjs).
        full = ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt")
        (self.root / ".github/workflows/demo.yml").write_text(
            WORKFLOW.format(push_paths=_paths(*full), pr_paths=_paths(*full)).replace(
                "      - run: bash scripts/run_it.sh\n",
                "      - run: node scripts/ratchet.mjs\n",
            )
        )
        self.assertEqual(gate.check_all(self.root), [])

    def test_mjs_import_of_missing_sibling_mjs_is_ignored(self):
        # The existence half of the .mjs -> .mjs edge: an import of a
        # specifier that does not resolve to a file in the checkout must
        # not count (also covers the ../ escape guard in _mjs_import_deps:
        # a bare './missing.mjs' resolves to scripts/missing.mjs, which
        # does not exist, and a '../../outside.mjs' escapes the root).
        (self.root / "scripts/ratchet.mjs").write_text(
            "import { emitCiSummary } from './missing.mjs';\n"
            "import { other } from '../../outside.mjs';\n"
        )
        (self.root / ".github/workflows/demo.yml").write_text(
            WORKFLOW.format(
                push_paths=_paths("scripts/ratchet.mjs"),
                pr_paths=_paths("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"),
            ).replace(
                "      - run: bash scripts/run_it.sh\n",
                "      - run: node scripts/ratchet.mjs\n",
            )
        )
        missing = {v.split("does not cover ")[1] for v in gate.check_all(self.root)}
        self.assertNotIn("scripts/missing.mjs", missing)
        self.assertNotIn("outside.mjs", missing)

    def test_mjs_import_of_parent_dir_sibling_is_reported(self):
        # The ../ resolution half of _mjs_import_deps: an importer in a
        # subdirectory pulling a sibling from scripts/ itself must resolve
        # to that scripts/<name>.mjs path (not scripts/sub/…).
        (self.root / "scripts/sub").mkdir()
        (self.root / "scripts/sub/ratchet.mjs").write_text(
            "import { emitCiSummary } from '../lib_emit_summary.mjs';\n"
        )
        (self.root / "scripts/lib_emit_summary.mjs").write_text("export function emitCiSummary() {}\n")
        (self.root / ".github/workflows/demo.yml").write_text(
            WORKFLOW.format(
                push_paths=_paths("scripts/sub/ratchet.mjs"),
                pr_paths=_paths("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt"),
            ).replace(
                "      - run: bash scripts/run_it.sh\n",
                "      - run: node scripts/sub/ratchet.mjs\n",
            )
        )
        missing = {v.split("does not cover ")[1] for v in gate.check_all(self.root)}
        self.assertIn("scripts/lib_emit_summary.mjs", missing)

    def test_main_exit_codes(self):
        self._write(("nothing/**",), ("nothing/**",))
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--root", str(self.root)]), 1)
        self.assertIn("workflow path-filter gate: FAIL", err.getvalue())
        full = ("scripts/**", ".github/**", ".toolrc", "requirements-dev.txt")
        self._write(full, full)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(self.root)]), 0)
        self.assertIn("OK", out.getvalue())


# ---------------------------------------------------------------------------
# --pr-filter-parity: the dorny/paths-filter list must equal on.push.paths.
# ---------------------------------------------------------------------------

# A workflow in the exact brew-ci.yml/validate-formulae.yml shape: a
# push.paths filter and a detect-changes job calling dorny/paths-filter
# with an `any:` filter list (the PR-side gate whose output the main
# job's `if:` consumes).
PARITY_WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
    paths:
{push_paths}
  pull_request:
    branches: [main]
  schedule:
    - cron: '17 6 * * *'
jobs:
  detect-changes:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: dorny/paths-filter@ceb8a2b8f2d89434be7ff52d3de7ec3738c5cc9d
        with:
          filters: |
            any:
{dorny_paths}
  demo:
    needs: detect-changes
    if: always() && (github.event_name != 'pull_request' || needs.detect-changes.outputs.changed == 'true')
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
"""


class PrFilterParityTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".github/workflows").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, push: tuple[str, ...], dorny: tuple[str, ...]) -> None:
        text = PARITY_WORKFLOW.format(
            push_paths=_paths(*push),
            dorny_paths="\n".join(f"              - '{p}'" for p in dorny),
        )
        (self.root / ".github/workflows/demo.yml").write_text(text)

    def test_equal_lists_pass(self):
        self._write(("a/**", "scripts/x.sh"), ("scripts/x.sh", "a/**"))
        self.assertEqual(gate.check_pr_filter_parity(self.root), [])

    def test_push_only_entry_is_reported(self):
        # The #731 shape: push.paths gained an entry the dorny list
        # never got, so a PR touching only it skips the main job.
        self._write(("a/**", "scripts/x.sh"), ("a/**",))
        violations = gate.check_pr_filter_parity(self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn("on.push.paths lists scripts/x.sh", violations[0])
        self.assertIn("detect-changes paths-filter does not", violations[0])

    def test_dorny_only_entry_is_reported(self):
        # The reverse drift: the PR-side list grew an entry push.paths
        # never got (PRs gate files main pushes do not re-run for).
        self._write(("a/**",), ("a/**", "scripts/x.sh"))
        violations = gate.check_pr_filter_parity(self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn("detect-changes paths-filter lists scripts/x.sh", violations[0])
        self.assertIn("on.push.paths does not", violations[0])

    def test_order_and_duplicates_do_not_matter(self):
        # The comparison is set-based: reordering one list or repeating
        # an entry in it is not drift.
        self._write(("a/**", "b", "c"), ("c", "a/**", "b", "b"))
        self.assertEqual(gate.check_pr_filter_parity(self.root), [])

    def test_workflow_without_dorny_action_is_ignored(self):
        # Only workflows that call dorny/paths-filter are compared; a
        # push.paths-only workflow has no second copy to drift.
        self._write(("a/**",), ())
        (self.root / ".github/workflows/demo.yml").write_text(
            PARITY_WORKFLOW.format(
                push_paths=_paths("a/**"),
                dorny_paths="              - 'a/**'",
            ).replace(
                "      - uses: dorny/paths-filter@ceb8a2b8f2d89434be7ff52d3de7ec3738c5cc9d\n",
                "",
            )
        )
        self.assertEqual(gate.check_pr_filter_parity(self.root), [])

    def test_mixed_quoted_and_unquoted_dorny_entries_are_compared_whole(self):
        # Review finding 2 on PR #866: the dorny block is valid YAML with
        # either quoted or unquoted entries, and a list mixing the forms
        # must be read whole. The first parser silently compared only the
        # quoted prefix, so an unquoted-only extra entry (exactly a
        # one-sided drift) was invisible.
        self._write(("a/**",), ())
        (self.root / ".github/workflows/demo.yml").write_text(
            PARITY_WORKFLOW.format(
                push_paths=_paths("a/**"),
                dorny_paths=(
                    "              - 'a/**'\n"
                    "              - scripts/unquoted-extra.sh"
                ),
            )
        )
        violations = gate.check_pr_filter_parity(self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn(
            "detect-changes paths-filter lists scripts/unquoted-extra.sh",
            violations[0],
        )

    def test_unquoted_dorny_list_is_compared_not_skipped(self):
        # The other half of review finding 2: an all-unquoted list made
        # the first parser skip the workflow entirely, so no parity
        # comparison ran at all. It must be read and compared.
        self._write(("a/**", "scripts/push-only.sh"), ())
        (self.root / ".github/workflows/demo.yml").write_text(
            PARITY_WORKFLOW.format(
                push_paths=_paths("a/**", "scripts/push-only.sh"),
                dorny_paths="              - a/**",
            )
        )
        violations = gate.check_pr_filter_parity(self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn(
            "on.push.paths lists scripts/push-only.sh", violations[0]
        )

    def test_dorny_call_without_any_list_is_ignored(self):
        # A filters block with no `any:` list is not the PR-gating
        # shape (its own consumer would break first); the gate must not
        # crash or fabricate a comparison for it.
        self._write(("a/**",), ())
        (self.root / ".github/workflows/demo.yml").write_text(
            PARITY_WORKFLOW.format(
                push_paths=_paths("a/**"),
                dorny_paths="              - 'a/**'",
            ).replace("            any:\n", "            other:\n")
        )
        self.assertEqual(gate.check_pr_filter_parity(self.root), [])

    def test_violations_name_the_workflow_file(self):
        # Must produce a real disagreement (a two-sided drift): an empty
        # dorny list would make _dorny_filter_list return None and skip
        # the workflow entirely, leaving the assertion vacuously green.
        self._write(("a/**", "scripts/x.sh"), ("a/**", "scripts/other.sh"))
        violations = gate.check_pr_filter_parity(self.root)
        self.assertEqual(len(violations), 2)
        self.assertTrue(
            all(v.startswith(".github/workflows/demo.yml: ") for v in violations)
        )

    def test_main_pr_filter_parity_exit_codes(self):
        self._write(("a/**", "scripts/x.sh"), ("a/**",))
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(
                gate.main(["--root", str(self.root), "--pr-filter-parity"]), 1
            )
        self.assertIn("workflow PR-filter parity gate: FAIL", err.getvalue())
        self.assertIn(
            "Keep the detect-changes paths-filter and on.push.paths identical",
            err.getvalue(),
        )
        self._write(("a/**", "scripts/x.sh"), ("a/**", "scripts/x.sh"))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(
                gate.main(["--root", str(self.root), "--pr-filter-parity"]), 0
            )
        self.assertIn("workflow PR-filter parity gate: OK", out.getvalue())

    def test_repo_workflows_pass_parity_today(self):
        # The live repository's two dorny workflows (brew-ci.yml,
        # validate-formulae.yml) must stay in parity; this is the
        # red-first assertion for the drift class (#722/#731).
        repo_root = Path(__file__).resolve().parent.parent
        self.assertEqual(gate.check_pr_filter_parity(repo_root), [])


if __name__ == "__main__":
    unittest.main()
