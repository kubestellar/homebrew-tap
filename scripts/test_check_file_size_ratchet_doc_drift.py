#!/usr/bin/env python3
r"""Drift tests pinning the file-size ratchet gate's doc entries to
the gate's actual wiring state.

The file-size ratchet gate (``scripts/check_file_size_ratchet.sh`` +
``.github/file-size-ratchet.txt``, PR #1216's second deliverable
under issue #1213, the kubestellar-mcp #1800 port) is the hot-file
line-count ceiling: ``scripts/run_shell_tests.sh`` runs it in strict
mode after the shell suites, so a watched file past its manifest row
reddens the ``unit tests + drift check`` job of
``validate-formulae.yml`` - the same job the count-drift gate's
generation reddens, and the job the runbook's triage ladder serves.

The gate landed with none of the three responder surfaces that
generation established for every gate that can redden that check (the
#935/#936 push-concurrency omission class, closed for the count-drift
gate in #970/#997): no runbook triage entry, no ``docs/slo.md``
bullet, no drift suite. Within 12 hours the gate fired live on
``main`` as a seed race between two same-day landings (issue #1224:
#1216's rows seeded at ``bf2f607`` while #1223, merged 18 minutes
earlier, had already grown both watched files past them), and the
response was a from-scratch diagnosis - exactly the wasted triage the
Known Recurring Failure Signatures table and the triage ladder exist
to prevent.

These tests hold the three surfaces to the gate's actual state, in
both directions:

- the wiring act: a non-comment line of ``run_shell_tests.sh``
  invoking the gate script with ``--strict`` (a comment-only mention
  must not read as wiring);
- the triage entry: the runbook's "Immediate Triage" step 22 names
  the gate, the seed-race class, its verify command and the remedy,
  and the Known Recurring Failure Signatures table carries the
  2026-12-25 instance;
- the SLO record: ``docs/slo.md``'s Formula-drift-health bullet names
  the gate, its manifest, the race mode and the remedy.

Detection is anchored to the gate's own tokens (the script path, the
manifest path, the banner prefix) and the doc pins use the
whitespace-flexible ``reflow_safe`` helper shared by the doc-drift
suites, so a cosmetic re-wrap of either doc keeps the meaning and
must not fail these tests, while dropping or rewording the pinned
phrase still does.

Runs on the standard library alone; ``scripts/unittest_summary.sh``
discovers it in ``validate-formulae.yml``'s daily run.
"""

import re
import unittest
from pathlib import Path

import lib_wiring_doc_drift as lib

# The repository root, resolved once: the gate's data files (the
# manifest) live at the root while the suites live under scripts/.
_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parent
RUN_SHELL_TESTS = REPO_ROOT / "scripts" / "run_shell_tests.sh"
RATCHET_MANIFEST = REPO_ROOT / ".github" / "file-size-ratchet.txt"
GATE_SCRIPT = REPO_ROOT / "scripts" / "check_file_size_ratchet.sh"
GATE_TEST = _HERE / "test_check_file_size_ratchet.sh"

# The wiring act: a non-comment line of run_shell_tests.sh invoking
# the gate script (a comment-only mention would satisfy the naive
# regex). The invocation names the script; the strict-mode flag rides
# the continuation of the same command (the runner's invocation
# wraps, so the flag lands on the next physical line).
_SCRIPT_LINE_RE = re.compile(r"check_file_size_ratchet\.sh")

# The banner prefix both documents key on (the gate prints it as
# ``file-size-ratchet:`` followed by path-specific text).
GATE_BANNER = "file-size-ratchet:"

# The triage entry's race-class teaching: the signature a responder
# must recognize before touching anything (a merge of two green PRs
# where the manifest seeded from the loser's base).
TRIAGE_RACE_RE = lib.reflow_safe(
    "Distinguish the seed race from a genuine regrowth before "
    "touching anything"
)
TRIAGE_VERIFY_RE = lib.reflow_safe(
    "git show <row's-seed-commit>:<path> | wc -l"
)
TRIAGE_REMEDY_RE = lib.reflow_safe(
    "reseed the row to the landed `main` size in the same PR"
)
TRIAGE_LOCATION_RE = lib.reflow_safe(
    "run by `scripts/run_shell_tests.sh` after the suites, so the red "
    "lands in this workflow's `unit tests + drift check` job"
)

# The signatures table's instance row: the live 2026-12-25 firing and
# its two boundary runs, pinned so the record cannot silently regress
# to an unwritten class (the same reason the patrol's firing records
# pin their run ids).
SIGNATURE_ROW_RUNS = (
    "51741570990",
    "51749950985",
)
SIGNATURE_ROW_TRACKER = "issues/1224"

# The SLO bullet's race-mode and remedy pins.
SLO_RACE_RE = lib.reflow_safe(
    "seed race between two same-day landings"
)
SLO_REMEDY_RE = lib.reflow_safe(
    "row reseed to the landed `main` size"
)

# The gate's structured record (the jscpd #828 shape, one gate later):
# every post-argument exit path prints one bounded
# ``FILE_SIZE_RATCHET_SUMMARY:`` line via the shared bash emitter, and
# both responder surfaces must keep teaching it, because it is the
# only place a battery-red log carries the ratchet's verdict
# separately from the shell suites' pass/fail counts.
RECORD_PREFIX = "FILE_SIZE_RATCHET_SUMMARY:"
RECORD_EMITTER = "lib_emit_summary.sh"
SLO_RECORD_RE = lib.reflow_safe(
    "FILE_SIZE_RATCHET_SUMMARY:` line (status/rows/failures/strict"
)
# The trailing backtick rides the needle's first word: the doc writes
# the record name inside a code span (``FILE_SIZE_RATCHET_SUMMARY:``),
# so the span's closing backtick is the character between the record
# name and the word ``line`` - a wording change still fails the pin,
# while a re-wrap does not (reflow_safe joins the words with \s+).
TRIAGE_RECORD_RE = lib.reflow_safe(
    "grep it in the job log to read the row and failure counts"
)


class FileSizeRatchetGateDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slo_text = lib.SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = lib.RUNBOOK.read_text(encoding="utf-8")
        cls.runner_text = RUN_SHELL_TESTS.read_text(encoding="utf-8")
        cls.wired = bool(
            lib.invocation_lines(cls.runner_text, _SCRIPT_LINE_RE)
        )

    def test_no_comment_only_reference_hides_unwired_state(self):
        # The detector's self-check: run_shell_tests.sh mentioning the
        # gate script only inside comments would leave ``wired`` false
        # while the naive hit list is non-empty. A rename of the
        # script must trip here rather than silently flipping every
        # other case to the "wired" branch through a failed regex; a
        # script rename updates this file in the same PR.
        if self.wired:
            self.assertNotEqual(
                lib.invocation_lines(self.runner_text, _SCRIPT_LINE_RE),
                [],
                "wired is true but no non-comment line runs "
                "check_file_size_ratchet.sh; the regex in this module "
                "no longer matches the runner's wiring shape",
            )
        else:
            self.assertEqual(
                lib.invocation_lines(self.runner_text, _SCRIPT_LINE_RE),
                [],
                "run_shell_tests.sh names check_file_size_ratchet.sh "
                "only in comments; if the script was renamed, update "
                "the regex in scripts/test_check_file_size_ratchet_"
                "doc_drift.py in the same PR",
            )

    def test_gate_script_and_test_exist(self):
        # The docs name both files; neither may silently disappear.
        for path in (GATE_SCRIPT, GATE_TEST):
            with self.subTest(path=path.name):
                self.assertTrue(
                    path.is_file(),
                    f"{path.name} does not exist: the file-size ratchet "
                    "entries in docs/slo.md and the failure runbook "
                    "describe a gate that is gone; update them together "
                    "in the same PR",
                )

    def test_strict_walk_covers_docs_and_slo_pages_are_listed(self):
        # The walk's docs/ extension and the docs/slo.md row landed
        # together: slo.md was the repository's hottest doc (1550
        # lines, 48 drift-suite readers) while no size bound watched
        # docs/. Both halves must stay: dropping the find line
        # un-watches every doc again, and deleting the rows re-arms
        # the strict failure the rows exist to seed. The find line is
        # pinned by its own token (not a comment-only mention): the
        # same non-comment discipline the wiring act above uses. The
        # #1256 split retired the single docs/slo.md row the way the
        # manifest header's "successor files" clause describes: the
        # file is a stub now, and the row's duty moved to the split
        # pages' own rows.
        gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        self.assertRegex(
            gate_text,
            re.compile(
                r"^[^#\n]*find \"\$REPO_ROOT/docs\" -type f -name '\*\.md'",
                re.MULTILINE,
            ),
            "check_file_size_ratchet.sh's strict walk no longer scans "
            "docs/ for over-ceiling markdown files; every hot doc is "
            "un-watched again (the docs/slo pages' rows' reason for "
            "existing); restore the find line or remove the rows and "
            "this pin in the same PR",
        )
        manifest_rows = [
            line.split()[0]
            for line in RATCHET_MANIFEST.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        for page in (
            "docs/slo/README.md",
            "docs/slo/slo-core-targets.md",
            "docs/slo/slo-structured-records.md",
            "docs/slo/slo-patrol-canary-records.md",
            "docs/slo/slo-alert-layer-and-lint.md",
            "docs/slo/slo-coverage-gaps.md",
        ):
            with self.subTest(page=page):
                self.assertIn(
                    page,
                    manifest_rows,
                    ".github/file-size-ratchet.txt no longer carries a "
                    f"{page} row while the strict walk scans docs/: the "
                    "split pages' rows are what keep the SLO document "
                    "inside the gate after the #1256 split retired the "
                    "single-file row; restore the row or retire it with "
                    "a split in the same PR",
                )

    def test_strict_walk_covers_workflows_and_canary_row_is_listed(self):
        # The walk's .github/workflows extension and the alert-canary
        # row landed together (issue #1280, the fifth watched class):
        # the canary workflow was the repository's largest CI file
        # (1098 lines, 37% past the default ceiling after five
        # same-month detector-window landings) while no size bound
        # watched .github/. Both halves must stay: dropping the find
        # line un-watches every workflow file again, and deleting the
        # row re-arms the strict failure the row exists to seed. The
        # find line is pinned by its own token (not a comment-only
        # mention): the same non-comment discipline the wiring act
        # above uses. The .yml-only class is pinned too: the .yaml
        # suffix stays outside the walk the seed row names.
        gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        self.assertRegex(
            gate_text,
            re.compile(
                r"^[^#\n]*find \"\$REPO_ROOT/\.github/workflows\" "
                r"-type f -name '\*\.yml'",
                re.MULTILINE,
            ),
            "check_file_size_ratchet.sh's strict walk no longer scans "
            ".github/workflows for over-ceiling yml files; every hot "
            "workflow is un-watched again (the alert-canary row's "
            "reason for existing); restore the find line or remove "
            "the row and this pin in the same PR",
        )
        self.assertNotRegex(
            gate_text,
            re.compile(
                r"^[^#\n]*find \"\$REPO_ROOT/\.github/workflows\" "
                r"-type f -name '\*\.yaml'",
                re.MULTILINE,
            ),
            "the workflows find line widened past *.yml: the .yaml "
            "suffix joined the watched class, so re-check the seed "
            "row's class claim (and the .yaml fixture arm in "
            "test_check_file_size_ratchet.sh) in the same PR",
        )
        manifest_text = RATCHET_MANIFEST.read_text(encoding="utf-8")
        manifest_rows = [
            line.split()[0]
            for line in manifest_text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertIn(
            ".github/workflows/alert-canary.yml",
            manifest_rows,
            ".github/file-size-ratchet.txt no longer carries a "
            ".github/workflows/alert-canary.yml row while the strict "
            "walk scans .github/workflows/: the canary workflow - the "
            "repository's largest CI file - is un-watched again; "
            "restore the row or retire it with a workflow split in "
            "the same PR",
        )

    def test_manifest_exists_and_docs_name_it(self):
        # The manifest is the gate's data file; both documents name
        # its path so a responder reading either can find the rows the
        # banner names.
        self.assertTrue(
            RATCHET_MANIFEST.is_file(),
            ".github/file-size-ratchet.txt does not exist: the gate "
            "and both doc entries describe a manifest that is gone; "
            "update them together in the same PR",
        )
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    ".github/file-size-ratchet.txt",
                    text,
                    f"{name} no longer names .github/file-size-"
                    "ratchet.txt; a responder reading it cannot find "
                    "the rows the banner names",
                )

    def test_wiring_keeps_strict_mode(self):
        # The invocation must carry --strict: the over-ceiling arm
        # alone does not enforce the un-watch-by-deletion hole, so a
        # wiring edit that drops the flag loses half the gate while
        # every doc still describes it. The runner's invocation wraps
        # across two physical lines, so the pin reads the command's
        # continuation together: the flag must appear on the line
        # after the invocation line.
        invocation = lib.invocation_lines(self.runner_text, _SCRIPT_LINE_RE)
        self.assertTrue(
            invocation,
            "run_shell_tests.sh no longer invokes "
            "check_file_size_ratchet.sh; the file-size ratchet's docs "
            "describe wiring that is not there",
        )
        lines = self.runner_text.splitlines()
        for hit in invocation:
            idx = lines.index(hit)
            window = " ".join(lines[idx : idx + 2])
            self.assertIn(
                "--strict",
                window,
                "run_shell_tests.sh invokes "
                "check_file_size_ratchet.sh without --strict: the "
                "strict walk (the un-watch-by-deletion completeness "
                "arm) no longer runs; restore the flag or update "
                "docs/slo.md, the runbook triage entry and this suite "
                "in the same PR",
            )

    def test_gate_still_prints_the_banner(self):
        # Both documents key their triage on the banner prefix; the
        # gate script must keep printing it.
        gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        self.assertIn(
            GATE_BANNER,
            gate_text,
            "check_file_size_ratchet.sh no longer prints the "
            "file-size-ratchet: banner prefix the docs and the triage "
            "ladder key on; keep the script, docs/slo.md and the "
            "runbook entry in sync in the same PR",
        )

    def test_slo_doc_records_the_gate_and_its_race_mode(self):
        # The SLO bullet must exist: it names the gate, its wiring
        # and the one failure mode the gate itself introduced.
        self.assertRegex(
            self.slo_text,
            SLO_RACE_RE,
            "docs/slo.md no longer records the file-size ratchet's "
            "seed-race failure mode; a responder reading the SLO doc "
            "would not know a red main run can be a merge of two "
            "green PRs rather than a regrowth",
        )
        self.assertRegex(
            self.slo_text,
            SLO_REMEDY_RE,
            "docs/slo.md no longer names the race's remedy (the row "
            "reseed with a provenance note); the entry teaches the "
            "failure mode without the fix",
        )

    def test_runbook_triage_entry_teaches_the_race_class(self):
        # The triage entry must teach the race/regrowth distinction,
        # the verify command and the remedy - the ladder a responder
        # follows on the next firing.
        self.assertRegex(
            self.runbook_text,
            TRIAGE_RACE_RE,
            "the failure runbook's file-size ratchet triage entry no "
            "longer teaches the seed-race vs regrowth distinction; a "
            "responder would re-derive the race from the manifest "
            "header",
        )
        self.assertRegex(
            self.runbook_text,
            TRIAGE_VERIFY_RE,
            "the failure runbook's file-size ratchet triage entry no "
            "longer carries the git-show verify command; the race "
            "cannot be confirmed without it",
        )
        self.assertRegex(
            self.runbook_text,
            TRIAGE_REMEDY_RE,
            "the failure runbook's file-size ratchet triage entry no "
            "longer teaches the reseed remedy; a responder would not "
            "know what change clears the red",
        )
        self.assertRegex(
            self.runbook_text,
            TRIAGE_LOCATION_RE,
            "the failure runbook's file-size ratchet triage entry no "
            "longer states where the gate runs; a responder would "
            "hunt for it in actionlint's workflow-paths job where it "
            "does not live",
        )

    def test_signatures_table_records_the_live_instance(self):
        # The Known Recurring Failure Signatures table must carry the
        # 2026-12-25 instance: the table is the first place triage
        # step 2 sends a responder, and the race class is
        # confirmed-root-cause with a known outcome.
        for needle in SIGNATURE_ROW_RUNS + (SIGNATURE_ROW_TRACKER,):
            with self.subTest(needle=needle):
                self.assertIn(
                    needle,
                    self.runbook_text,
                    f"the Known Recurring Failure Signatures table no "
                    f"longer cites {needle!r} for the 2026-12-25 "
                    "file-size-ratchet seed race; without the run ids "
                    "and the tracker the instance is unverifiable "
                    "from the table a responder is sent to first",
                )

    def test_docs_name_the_banner(self):
        # Both documents must keep naming the gate's failure surface,
        # so a maintainer triaging the red can key on it. The runbook
        # keys on the banner prefix the gate prints
        # (``file-size-ratchet:``); the SLO bullet names the gate by
        # its subject (``hot-file size ratchet``), the naming every
        # sibling gate's SLO bullet uses, so each document is pinned
        # to the surface its own convention writes.
        self.assertIn(
            GATE_BANNER,
            self.runbook_text,
            "the failure runbook no longer names the file-size "
            "ratchet's banner prefix; the triage entry is keyed on it",
        )
        self.assertIn(
            "hot-file size ratchet",
            self.slo_text,
            "docs/slo.md no longer names the hot-file size ratchet "
            "as a Formula-drift-health gate; its bullet is the "
            "record of what reddens unit tests + drift check on a "
            "watched file's growth",
        )

    def test_gate_emits_the_structured_record(self):
        # The gate script must keep emitting the record: both doc
        # surfaces teach it as the grep-able verdict, so a gate edit
        # that drops the emission leaves the docs misstating the log.
        gate_text = GATE_SCRIPT.read_text(encoding="utf-8")
        self.assertIn(
            RECORD_PREFIX,
            gate_text,
            "check_file_size_ratchet.sh no longer emits the "
            "FILE_SIZE_RATCHET_SUMMARY: record the docs teach as the "
            "gate's grep-able verdict; restore the emission or update "
            "docs/slo.md, the runbook triage entry and this suite in "
            "the same PR",
        )
        self.assertIn(
            RECORD_EMITTER,
            gate_text,
            "check_file_size_ratchet.sh emits its record without "
            "sourcing lib_emit_summary.sh, the shared owner of the "
            "'<PREFIX>: {json}' contract; a hand-rolled printf here "
            "re-opens the drift class #577 closed",
        )

    def test_docs_teach_the_structured_record(self):
        # Both responder surfaces must keep teaching the record: the
        # SLO bullet records it as the gate's outcome record (the
        # sibling-gate enumeration it belongs to), and the runbook's
        # triage entry names the grep step a responder follows on the
        # next firing. In both directions: dropping the teaching
        # fails, and so does teaching a record the gate no longer
        # emits (the arm above).
        self.assertRegex(
            self.slo_text,
            SLO_RECORD_RE,
            "docs/slo.md no longer records the file-size ratchet's "
            "FILE_SIZE_RATCHET_SUMMARY record; the bullet teaches the "
            "race class without naming the record a responder greps "
            "for the verdict",
        )
        self.assertRegex(
            self.runbook_text,
            TRIAGE_RECORD_RE,
            "the failure runbook's file-size ratchet triage entry no "
            "longer teaches grepping the FILE_SIZE_RATCHET_SUMMARY "
            "record for the counts; a responder would open the raw "
            "::error:: lines first",
        )

    def test_triage_step_is_twenty_two(self):
        # The entry is the ladder's step 22 (after the action-
        # vocabulary step 21). A renumbering that moves the entry
        # must update the signatures row's pointer and this pin in
        # the same PR; the ordinals are load-bearing because the
        # alarm bodies and the split-runbook stub resolve pointers by
        # ordinal (the #1055 shape).
        self.assertRegex(
            self.runbook_text,
            re.compile(r"^22\. For `file-size-ratchet:`", re.MULTILINE),
            "the file-size ratchet triage entry is no longer the "
            "numbered step 22; if the ladder was renumbered, update "
            "the signatures row's pointer to Immediate Triage step 22 "
            "and this pin in the same PR",
        )


if __name__ == "__main__":
    unittest.main()
