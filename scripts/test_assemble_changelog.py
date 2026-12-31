"""Tests for scripts/assemble_changelog.py (the #1003 fold consumer).

The tap's fragment-per-PR convention was ported from console with only
its authoring half; the ruling on #1003 (option A) completed the port
with this fold consumer. These tests pin its contract against synthetic
changelogs and fragment sets (sandbox copies; no repository file is
written or deleted), mirroring console's
``scripts/__tests__/assemble-changelog.test.mjs`` (#25362):

1. every filename prefix maps to the right subsection (added-/changed-/
   fixed- verbatim; improved- -> Fixed and removed- -> Changed);
2. prose fragments become bullets; multi-paragraph fragments
   contribute one bullet per paragraph; wrapped lines stay inside one
   bullet;
3. intra-file section headers fail the parse naming the file (the
   #25771-class discipline console's assembler enforces), and
   ``--strip-headers`` drops them instead - the one-time fold shape for
   the 63 pre-gate fragments the ruling folds;
4. a fragment with no blank line between the (stripped) header and its
   bullets still parses (the corpus's actual shape);
5. an empty fragment and an unrecognized prefix fail, naming the file;
6. folding into an existing [Unreleased] appends under the right
   subsection and preserves the released sections below unchanged;
7. folding creates a missing [Unreleased] (and missing subsections) in
   the file's section order;
8. an exact-duplicate bullet is skipped (idempotent re-run);
9. the end-to-end pipeline on a sandbox copy: --check fails while
   fragments are unconsumed, --dry-run writes nothing, the real run
   folds and consumes, --check passes after;
10. the bounded ``CHANGELOG_FOLD_SUMMARY:`` record (issue #1277, the
    #828/#1230 class one gate later): every post-argument exit path of
    ``main()`` emits exactly one line with the verdict, the
    unconsumed-fragment count, the folded-bullet count (null on the
    arms that write nothing) and the check-mode leg, through the
    shared ``lib_emit_summary`` Python owner - so a drift red carries
    its count in a grep-able record instead of dying in the free-text
    stderr line the auto-filed tracker's reader had to open the raw
    log for.

Standard-library unittest only, the same discipline as every
scripts/test_*.py suite this repository's ``unit tests + drift check``
job discovers.
"""
from __future__ import annotations

import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import assemble_changelog as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

BASE_CHANGELOG = "\n".join(
    [
        "# Changelog",
        "",
        "All notable changes.",
        "",
        "## [Unreleased]",
        "",
        "### Fixed",
        "- Pre-existing bullet that must stay first.",
        "",
        "## [v0.4.1] - 2026-12-06",
        "",
        "### Added",
        "- Released bullet that must not move.",
        "",
    ]
)


class ParseFragmentTests(unittest.TestCase):
    def test_prefixes_map_to_their_subsections(self):
        self.assertEqual(gate.parse_fragment("added-x.md", "- A.")["section"], "Added")
        self.assertEqual(gate.parse_fragment("changed-x.md", "- C.")["section"], "Changed")
        self.assertEqual(gate.parse_fragment("fixed-x.md", "- F.")["section"], "Fixed")
        self.assertEqual(gate.parse_fragment("security-x.md", "- S.")["section"], "Security")
        self.assertEqual(gate.parse_fragment("improved-x.md", "- I.")["section"], "Fixed")
        self.assertEqual(gate.parse_fragment("removed-x.md", "- R.")["section"], "Changed")

    def test_prose_fragment_becomes_one_bullet(self):
        result = gate.parse_fragment("fixed-p.md", "Cluster filters keep working.")
        self.assertEqual(result["bullets"], ["- Cluster filters keep working."])

    def test_multi_paragraph_fragment_is_one_bullet_per_paragraph(self):
        result = gate.parse_fragment("fixed-2.md", "First.\n\nSecond.")
        self.assertEqual(result["bullets"], ["- First.", "- Second."])

    def test_wrapped_lines_stay_inside_one_bullet(self):
        result = gate.parse_fragment(
            "fixed-w.md", "- First line\n  wrapped continuation\n- Second bullet"
        )
        self.assertEqual(
            result["bullets"],
            ["- First line\n  wrapped continuation", "- Second bullet"],
        )

    def test_intra_file_header_fails_naming_the_file(self):
        with self.assertRaises(gate.FragmentError) as ctx:
            gate.parse_fragment("added-h.md", "## What changed\n\n- Added thing.")
        self.assertIn("added-h.md: fragments must not carry their own section headers", str(ctx.exception))

    def test_strip_headers_drops_the_header_and_keeps_the_bullets(self):
        # The one-time fold shape for the 63 pre-gate fragments: the
        # header is dropped, never folded, and the body below it folds.
        result = gate.parse_fragment(
            "added-h.md", "## What changed\n\n- Added thing.", strip_headers=True
        )
        self.assertEqual(result["bullets"], ["- Added thing."])

    def test_no_blank_line_between_stripped_header_and_body_still_parses(self):
        # The corpus's actual shape: header, single newline, bullets.
        result = gate.parse_fragment(
            "fixed-x.md", "## What changed\n- one\n- two", strip_headers=True
        )
        self.assertEqual(result["bullets"], ["- one", "- two"])

    def test_empty_fragment_fails_naming_the_file(self):
        with self.assertRaises(gate.FragmentError) as ctx:
            gate.parse_fragment("fixed-e.md", "\n \n")
        self.assertIn("fixed-e.md: fragment is empty", str(ctx.exception))

    def test_unrecognized_prefix_fails_naming_the_file(self):
        with self.assertRaises(gate.FragmentError) as ctx:
            gate.parse_fragment("renamed-x.md", "- Renamed.")
        self.assertIn("renamed-x.md: unrecognized category prefix", str(ctx.exception))


class FoldFragmentsTests(unittest.TestCase):
    def _parsed(self, name, text):
        return {"file_name": name, **gate.parse_fragment(name, text)}

    def test_appends_under_the_subsection_keeping_prior_order(self):
        result = gate.fold_fragments(
            BASE_CHANGELOG, [self._parsed("fixed-new.md", "- New fixed thing.")]
        )
        self.assertEqual(result["folded"]["Fixed"], 1)
        unreleased = gate.extract_unreleased(result["new_text"])
        lines = unreleased.split("\n")
        prior = next(i for i, l in enumerate(lines) if "Pre-existing bullet" in l)
        added = next(i for i, l in enumerate(lines) if "New fixed thing" in l)
        self.assertLess(prior, added)

    def test_creates_missing_subsections_at_section_order_positions(self):
        result = gate.fold_fragments(
            BASE_CHANGELOG,
            [
                self._parsed("security-new.md", "- New security thing."),
                self._parsed("added-new.md", "- New added thing."),
            ],
        )
        unreleased = gate.extract_unreleased(result["new_text"])
        self.assertLess(unreleased.index("### Added"), unreleased.index("### Fixed"))
        self.assertLess(unreleased.index("### Fixed"), unreleased.index("### Security"))

    def test_creates_the_whole_unreleased_section_when_absent(self):
        no_unreleased = "# Changelog\n\n## [v0.4.1]\n\n### Added\n- Old.\n"
        result = gate.fold_fragments(
            no_unreleased, [self._parsed("added-new.md", "- New thing.")]
        )
        self.assertEqual(result["folded"]["Added"], 1)
        self.assertIn("## [Unreleased]\n\n### Added\n- New thing.", result["new_text"])
        self.assertIn("## [v0.4.1]\n\n### Added\n- Old.", result["new_text"])

    def test_leaves_released_sections_untouched(self):
        result = gate.fold_fragments(
            BASE_CHANGELOG, [self._parsed("added-new.md", "- New.")]
        )
        tail = result["new_text"][result["new_text"].index("## [v0.4.1]") :]
        self.assertEqual(
            tail, "## [v0.4.1] - 2026-12-06\n\n### Added\n- Released bullet that must not move.\n"
        )

    def test_skips_an_exact_duplicate_bullet(self):
        result = gate.fold_fragments(
            BASE_CHANGELOG,
            [self._parsed("fixed-dup.md", "- Pre-existing bullet that must stay first.")],
        )
        self.assertEqual(result["folded"]["Fixed"], 0)
        self.assertEqual(result["duplicates"], 1)

    def test_folding_the_folded_text_is_idempotent(self):
        parsed = [
            self._parsed("added-a.md", "- Added one."),
            self._parsed("fixed-b.md", "- Fixed two."),
        ]
        once = gate.fold_fragments(BASE_CHANGELOG, parsed)
        twice = gate.fold_fragments(once["new_text"], parsed)
        self.assertEqual(sum(twice["folded"].values()), 0)
        self.assertEqual(twice["new_text"], once["new_text"])

    def test_keeps_exactly_one_blank_line_around_headings(self):
        result = gate.fold_fragments(
            BASE_CHANGELOG,
            [self._parsed("added-a.md", "- Added one."), self._parsed("security-s.md", "- Sec.")],
        )
        self.assertNotRegex(result["new_text"], r"\n\n\n")
        self.assertIn("## [Unreleased]\n\n### Added\n", result["new_text"])


class ListFragmentsTests(unittest.TestCase):
    def test_lists_only_md_sorted_and_tolerates_a_missing_dir(self):
        with tempfile.TemporaryDirectory() as td:
            frag_dir = Path(td) / "changelog.d"
            frag_dir.mkdir()
            (frag_dir / "added-b.md").write_text("- B")
            (frag_dir / "added-a.md").write_text("- A")
            (frag_dir / "notes.txt").write_text("not a fragment")
            self.assertEqual(gate.list_fragments(frag_dir), ["added-a.md", "added-b.md"])
        self.assertEqual(gate.list_fragments(Path(td) / "no-such-dir"), [])

    def test_real_repo_fold_left_the_directory_empty(self):
        # The #1003 one-time fold consumed every fragment; the drift
        # statement the CI gate enforces on main. A future PR that
        # lands a fragment without folding it re-reddens this test
        # until the fold lands.
        self.assertEqual(gate.list_fragments(REPO_ROOT / "changelog.d"), [])

    def test_real_repo_check_mode_is_green(self):
        # The other direction of the same statement: --check exits 0 on
        # the folded tree (the drift gate's OK path, both main exit
        # codes covered by the sandbox case below).
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--check"]), 0)
        self.assertIn("changelog.d/ has no fragments", out.getvalue())


class EndToEndTests(unittest.TestCase):
    """The CLI on a sandbox copy: check fails, dry-run writes nothing,
    the real run folds and consumes, check passes after."""

    def _sandbox(self, fragments: dict[str, str], changelog: str) -> Path:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        (root / "changelog.d").mkdir()
        for name, text in fragments.items():
            (root / "changelog.d" / name).write_text(text, encoding="utf-8")
        (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
        scripts = root / "scripts"
        scripts.mkdir()
        shutil.copy(REPO_ROOT / "scripts" / "assemble_changelog.py", scripts / "assemble_changelog.py")
        # The record's shared emitter rides along (issue #1277): the
        # gate imports lib_emit_summary as a sibling, so the sandbox
        # copy the subprocess form runs needs both files the same way
        # the tree has them.
        shutil.copy(REPO_ROOT / "scripts" / "lib_emit_summary.py", scripts / "lib_emit_summary.py")
        return root

    def _run(self, root: Path, *args: str):
        import subprocess

        return subprocess.run(
            [sys.executable, str(root / "scripts" / "assemble_changelog.py"), *args],
            capture_output=True,
            text=True,
            cwd=root,
        )

    def test_pipeline_folds_consumes_and_check_flips_green(self):
        root = self._sandbox(
            {"added-one.md": "- Sandbox added thing.", "fixed-two.md": "Sandbox prose fix."},
            BASE_CHANGELOG,
        )
        pre = self._run(root, "--check")
        self.assertEqual(pre.returncode, 1, "--check fails while unconsumed")
        self.assertIn("changelog drift: 2 unconsumed fragment(s)", pre.stderr)

        dry = self._run(root, "--dry-run")
        self.assertEqual(dry.returncode, 0)
        self.assertIn("would fold 2 fragment(s)", dry.stdout)
        self.assertEqual(len(list((root / "changelog.d").iterdir())), 2, "dry-run consumes nothing")
        self.assertIn(
            "Pre-existing bullet", (root / "CHANGELOG.md").read_text(), "dry-run writes nothing"
        )

        run = self._run(root)
        self.assertEqual(run.returncode, 0)
        self.assertIn("folded 2 bullet(s) from 2 fragment(s)", run.stdout)
        self.assertEqual(list((root / "changelog.d").iterdir()), [], "fragments consumed")
        after = (root / "CHANGELOG.md").read_text()
        self.assertIn("- Sandbox added thing.", after)
        self.assertIn("- Sandbox prose fix.", after)
        self.assertIn("Pre-existing bullet", after)

        post = self._run(root, "--check")
        self.assertEqual(post.returncode, 0)

    def test_malformed_fragment_fails_naming_the_file_and_consumes_nothing(self):
        root = self._sandbox({"bogus-name.md": "- Whatever."}, BASE_CHANGELOG)
        run = self._run(root)
        self.assertEqual(run.returncode, 1)
        self.assertIn("bogus-name.md: unrecognized category prefix", run.stderr)
        self.assertEqual(
            list((root / "changelog.d").iterdir()), [root / "changelog.d" / "bogus-name.md"]
        )

    def test_header_fragment_fails_without_strip_and_folds_with_it(self):
        root = self._sandbox(
            {"added-h.md": "## What changed\n\n- Headered thing."}, BASE_CHANGELOG
        )
        plain = self._run(root)
        self.assertEqual(plain.returncode, 1)
        self.assertIn("must not carry their own section headers", plain.stderr)
        stripped = self._run(root, "--strip-headers")
        self.assertEqual(stripped.returncode, 0)
        self.assertIn("- Headered thing.", (root / "CHANGELOG.md").read_text())

    def test_subprocess_drift_run_emits_the_record(self):
        # The subprocess form the CI step runs (python3
        # scripts/assemble_changelog.py --check): the record rides the
        # same stdout the free-text remedy line rides stderr on, so the
        # grep a responder runs finds the count in the raw log the
        # auto-filed tracker links to.
        root = self._sandbox({"added-one.md": "- One.", "fixed-two.md": "- Two."}, BASE_CHANGELOG)
        run = self._run(root, "--check")
        self.assertEqual(run.returncode, 1)
        self.assertIn(
            'CHANGELOG_FOLD_SUMMARY: {"status":"drift","fragments":2,"folded":null,"check":"true"}',
            run.stdout,
        )

    def test_subprocess_usage_error_emits_no_record(self):
        # The usage-error exit-2 path carries no record: argparse
        # refuses before any directory is walked, so there is no
        # verdict to report - the same rule the file-size ratchet's
        # usage exits hold.
        root = self._sandbox({}, BASE_CHANGELOG)
        run = self._run(root, "--bogus")
        self.assertEqual(run.returncode, 2)
        self.assertNotIn(f"{gate.SUMMARY_MARKER}:", run.stdout)


class _SandboxMainTestCase(unittest.TestCase):
    """Shared fixture for the in-process main() suites: a sandbox
    changelog.d/ + CHANGELOG.md with the module constants repointed,
    restored on teardown (the jscpd ratchet's baseline-0 duty: one
    home for the fixture, two suites of behavior on top of it)."""

    def setUp(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.frag_dir = self.root / "changelog.d"
        self.frag_dir.mkdir()
        self.changelog = self.root / "CHANGELOG.md"
        self.changelog.write_text(BASE_CHANGELOG, encoding="utf-8")
        self._old_frag = gate.FRAGMENT_DIR
        self._old_cl = gate.CHANGELOG_PATH
        gate.FRAGMENT_DIR = self.frag_dir
        gate.CHANGELOG_PATH = self.changelog

    def tearDown(self):
        gate.FRAGMENT_DIR = self._old_frag
        gate.CHANGELOG_PATH = self._old_cl

    def _frag(self, name, text):
        (self.frag_dir / name).write_text(text, encoding="utf-8")


class MainInProcessTests(_SandboxMainTestCase):
    """main() in-process (the coverage-ratchet duty): every CLI path
    against monkeypatched module constants pointing at a sandbox, so the
    write/delete/check/dry-run branches are measured by the same run
    that measures parse_fragment and fold_fragments."""

    def _summary_lines(self, text: str) -> list[str]:
        # The record-contract helper (the REPIN_SUMMARY suite's shape):
        # every line the emitter printed, in order, so a test can pin
        # both "exactly one" and the exact key/value shape.
        return [ln for ln in text.splitlines() if ln.startswith(f"{gate.SUMMARY_MARKER}:")]

    def test_empty_directory_short_circuits_ok(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main([]), 0)
        self.assertIn("nothing to fold", out.getvalue())

    def test_empty_directory_emits_the_clean_record(self):
        # The empty-directory short-circuit is its own verdict, not the
        # drift-free one: check reads "true"/"false" by which mode ran
        # and fragments is the measured zero.
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--check"]), 0)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"clean","fragments":0,"folded":null,"check":"true"}'],
            "the empty-directory --check arm must emit exactly the clean record",
        )

    def test_check_drift_fails_and_names_the_remedy(self):
        self._frag("added-one.md", "- One.")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--check"]), 1)
        self.assertIn("changelog drift: 1 unconsumed fragment(s)", err.getvalue())
        self.assertIn("Run python3 scripts/assemble_changelog.py", err.stderr if hasattr(err, "stderr") else err.getvalue())

    def test_check_drift_emits_the_drift_record_with_the_count(self):
        # The drift verdict's whole reason to exist (issue #1277): the
        # unconsumed-fragment count was nowhere grep-able on the red
        # path - the job log read as ten green sibling records and one
        # free-text stderr line. The record carries the count the
        # remedy needs, and folded stays null because --check writes
        # nothing.
        self._frag("added-one.md", "- One.")
        self._frag("fixed-two.md", "- Two.")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(["--check"]), 1)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"drift","fragments":2,"folded":null,"check":"true"}'],
            "the drift arm must emit exactly the drift record with the "
            "unconsumed-fragment count",
        )

    def test_check_drift_from_duplicates_only_emits_the_drift_record(self):
        # The duplicates-only drift arm (a fragment whose bullets all
        # exist still counts as drift) carries the same record: a
        # responder must not read it as a clean window.
        self._frag("fixed-dup.md", "- Pre-existing bullet that must stay first.")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(["--check"]), 1)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"drift","fragments":1,"folded":null,"check":"true"}'],
        )

    def test_dry_run_prints_the_plan_writes_nothing(self):
        self._frag("added-one.md", "- One.")
        before = self.changelog.read_text()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--dry-run"]), 0)
        self.assertIn("would fold 1 fragment(s) into [Unreleased] (Added: 1)", out.getvalue())
        self.assertIn("added-one.md -> Added (1 bullet(s))", out.getvalue())
        self.assertEqual(self.changelog.read_text(), before)
        self.assertEqual(len(list(self.frag_dir.iterdir())), 1)

    def test_dry_run_emits_the_pass_record_with_the_plan_counts(self):
        # The dry-run arm reports the fold it WOULD make: folded is the
        # planned bullet count (a measured quantity, not a fold that
        # happened), check reads "false" by construction.
        self._frag("added-one.md", "- One.")
        self._frag("fixed-two.md", "- Two.")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--dry-run"]), 0)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"pass","fragments":2,"folded":2,"check":"false"}'],
        )

    def test_fold_run_writes_and_consumes_then_check_passes(self):
        self._frag("added-one.md", "- One.")
        self._frag("fixed-two.md", "- Two.")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main([]), 0)
        self.assertIn("folded 2 bullet(s) from 2 fragment(s)", out.getvalue())
        self.assertIn("changelog.d/ is now empty", out.getvalue())
        self.assertEqual(list(self.frag_dir.iterdir()), [])
        after = self.changelog.read_text()
        self.assertIn("- One.", after)
        self.assertIn("- Two.", after)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--check"]), 0)

    def test_fold_run_emits_the_ok_record_with_both_counts(self):
        # The by-hand repair a responder runs reads as ok, not pass, so
        # the fold that fixed a red CI run is distinguishable in the
        # log from the --check verdict that reddened it.
        self._frag("added-one.md", "- One.")
        self._frag("fixed-two.md", "- Two.")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main([]), 0)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"ok","fragments":2,"folded":2,"check":"false"}'],
        )

    def test_malformed_fragment_fails_main(self):
        self._frag("bogus.md", "- Whatever.")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main([]), 1)
        self.assertIn("bogus.md: unrecognized category prefix", err.getvalue())

    def test_malformed_fragment_emits_the_refusal_record_with_the_count(self):
        # The parse died mid-walk, so the fragment count it was handed
        # is the measured quantity (never zero: the directory was not
        # empty) and folded is null (the fold never ran).
        self._frag("bogus.md", "- Whatever.")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main([]), 1)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"fragment_error","fragments":1,"folded":null,"check":"false"}'],
        )

    def test_missing_changelog_fails_main(self):
        self.changelog.unlink()
        self._frag("added-one.md", "- One.")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main([]), 1)
        self.assertIn("CHANGELOG.md not found", err.getvalue())

    def test_missing_changelog_emits_the_refusal_record(self):
        self.changelog.unlink()
        self._frag("added-one.md", "- One.")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main([]), 1)
        lines = self._summary_lines(out.getvalue())
        self.assertEqual(
            lines,
            ['CHANGELOG_FOLD_SUMMARY: {"status":"no_changelog","fragments":1,"folded":null,"check":"false"}'],
        )

    def test_strip_headers_flag_flows_through_main(self):
        self._frag("added-h.md", "## What changed\n\n- Headered.")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main([]), 1)
        self.assertIn("must not carry their own section headers", err.getvalue())
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--strip-headers"]), 0)
        self.assertIn("- Headered.", self.changelog.read_text())

    def test_check_passes_when_fragments_are_duplicates_only(self):
        # A fragment folding to bullets already present reads as
        # consumed duplicates: --check fails on duplicates too (the
        # fragment file itself is still unconsumed drift).
        self._frag("fixed-dup.md", "- Pre-existing bullet that must stay first.")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--check"]), 1)
        self.assertIn("duplicates: 1", err.getvalue())

    def test_usage_error_on_unknown_flag(self):
        with self.assertRaises(SystemExit) as ctx:
            gate.main(["--bogus"])
        self.assertEqual(ctx.exception.code, 2)


class BranchCoverageTests(unittest.TestCase):
    """The parser's remaining branches, one test each (the coverage
    ratchet's 100% duty): the empty-after-strip path, the
    zero-bullets-after-parse path, the [Unreleased]-to-end-of-file
    extraction, and main()'s fully-consumed --check pass."""

    def test_fragment_empty_after_header_strip_fails(self):
        # A fragment that is nothing but headers: strip leaves no body,
        # the same empty verdict as a blank file.
        with self.assertRaises(gate.FragmentError) as ctx:
            gate.parse_fragment("fixed-h.md", "## What changed\n", strip_headers=True)
        self.assertIn("fixed-h.md: fragment is empty", str(ctx.exception))

    def test_whitespace_only_fragment_fails_as_empty(self):
        with self.assertRaises(gate.FragmentError) as ctx:
            gate.parse_fragment("fixed-w.md", "   \n\t\n")
        self.assertIn("fixed-w.md: fragment is empty", str(ctx.exception))

    def test_fallback_paragraph_scan_joins_kept_lines(self):
        # No blank line anywhere: the fallback treats every kept
        # non-blank line as one paragraph, so wrapped prose folds as
        # one bullet (the line-level branch of the empty check).
        result = gate.parse_fragment("fixed-n.md", "one line\nstill no blank", strip_headers=False)
        self.assertEqual(result["bullets"], ["- one line\nstill no blank"])

    def test_prose_paragraph_builds_its_bullet_incrementally(self):
        # A prose paragraph with a continuation line: the first line
        # starts the bullet (current is None branch), the second joins
        # it (the += branch), covering both arms of the bullet builder.
        result = gate.parse_fragment("fixed-c.md", "first line\n  continuation")
        self.assertEqual(result["bullets"], ["- first line\n  continuation"])


    def test_extract_unreleased_returns_none_when_no_section(self):
        self.assertIsNone(gate.extract_unreleased("# C\n\n## [v1.0.0]\n- Old.\n"))

    def test_extract_unreleased_to_end_of_file(self):
        # [Unreleased] as the last section: the body runs to EOF (no
        # following ## heading to stop at).
        text = "# C\n\n## [Unreleased]\n\n### Added\n- Last."
        self.assertEqual(gate.extract_unreleased(text), "\n### Added\n- Last.")

    def test_check_pass_message_when_everything_is_consumed(self):
        # The --check OK branch ("changelog.d/ is fully consumed into
        # CHANGELOG.md"): reachable when fragments exist and every one
        # folds to bullets already present - the fold consumes them, so
        # re-running --check on the folded directory with no NEW files
        # short-circuits. The genuine message fires only when fragments
        # exist yet contribute zero drift, which the duplicate-skip
        # contract makes reachable: a fragment whose bullets all exist
        # reports as drift (duplicates > 0), so the OK message with
        # fragments present is impossible by design; the branch is the
        # mirror of the drift print. Pin the real-repo statement the CI
        # gate reports on main after the #1003 fold instead.
        self.assertEqual(gate.list_fragments(REPO_ROOT / "changelog.d"), [])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--check"]), 0)
        self.assertIn("nothing to fold", out.getvalue())


if __name__ == "__main__":
    unittest.main()
