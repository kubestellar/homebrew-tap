#!/usr/bin/env python3
"""Drift tests deriving the postmortems index from the tree (issue #1089).

``docs/postmortems/README.md`` (landed as PR #1079, from the outreach
issue #1074) presents itself as the complete incident record for the
directory - "This directory contains the incident postmortems for
``kubestellar/homebrew-tap``" - and the repository's README links it as
"filed postmortems with date, severity, and one-line summaries". The
severity policy (``docs/severity-levels.md``) routes every P1/P2
incident, and every incident exceeding the 2-hour rollback budget, to a
postmortem, so the index is the surface a responder reads to find them.

Nothing compared the table to the directory: no test named the index
(``grep -rln "postmortems/README" scripts/`` returned nothing), and the
31 ``scripts/test_*doc_drift*.py`` suites pin individual postmortems'
claims (``test_nightly_channel_postmortem_drift.py``) without deriving
the index's rows. A postmortem that landed without its index row would
ship silently - the doc-lands-without-index-row class the console
repository caught after seven hand-caught recurrences
(console#25311's ``docs-index-drift`` suite), ruled on as accepted class
kubestellar-mcp#1400 option A (source-driven drift gates for
hand-maintained markdown inventories), whose cross-repo scope covers
this repository.

These tests derive the postmortem set from ``docs/postmortems/*.md``
(excluding ``README.md`` itself) and check the index against it in both
directions:

1. every postmortem file in the directory has a table row linking it
   (a new postmortem without a row fails, naming the file);
2. every row's link target resolves to a file in the directory (an
   index row for a deleted or renamed postmortem fails, naming the
   row);
3. a row whose link target is ``README.md`` itself never counts as
   coverage for another file (full-path matching against the resolved
   target, not basename - the console suite's collision rule), and a
   duplicate row for the same postmortem fails (a split or renamed
   row that leaves the old one behind);
4. the index's own completeness sentence ("All N existing postmortems
   are ``RESOLVED``") counts the table it summarizes and its
   all-resolved claim holds of every status cell, so a postmortem
   landing (or being removed, or moving off resolved) without
   rewriting the sentence fails;
5. the README's Operations link and the index row's per-file facts
   (date, severity) stay present: the one-hop rule - a responder who
   follows the repository README's link must land on an index that
   resolves, and a row must carry the severity the policy routes on.

Runs under plain ``unittest`` discovery from the repository's summary
wrapper; no third-party dependencies.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
POSTMORTEM_DIR = REPO_ROOT / "docs" / "postmortems"
INDEX = POSTMORTEM_DIR / "README.md"
REPO_README = REPO_ROOT / "README.md"

# A table row's first cell, the postmortem link:
# | [`label`](target) | ... (markdown link with backticked text).
# Captures the link text and the link target separately so a row whose
# label and target disagree with the file it points at is still matched
# by its target (full-path matching, not basename).
ROW_LINK_RE = re.compile(r"^\|\s*\[`([^`]+)`\]\(([^)]+)\)", re.MULTILINE)

# The index's own count sentence, carrying an explicit numeral: the
# sentence is the index's summary claim, so its count must be derived
# from the table (not a hardcoded hand count) and its all-RESOLVED
# claim must hold of every status cell in the table.
COUNT_SENTENCE_RE = re.compile(
    r"All\s+(\d+)\s+existing postmortems are\s+`RESOLVED`"
)


def postmortem_files() -> list[Path]:
    """The postmortem documents, sorted (README.md is the index, not one)."""
    return sorted(
        path
        for path in POSTMORTEM_DIR.glob("*.md")
        if path.name != "README.md"
    )


def index_rows(index_text: str) -> list[tuple[str, str]]:
    """The (label, target) pairs of the index's table rows."""
    return [
        (label, target)
        for label, target in ROW_LINK_RE.findall(index_text)
        if not target.startswith(("http://", "https://", "#"))
    ]


def resolve_target(target: str) -> Path:
    """Resolve a row's link target against the directory it must name."""
    return (POSTMORTEM_DIR / target).resolve()


class PostmortemsIndexDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index_text = INDEX.read_text(encoding="utf-8")
        cls.readme_text = REPO_README.read_text(encoding="utf-8")
        cls.rows = index_rows(cls.index_text)
        cls.files = postmortem_files()

    # ------------------------------------------------------------------
    # 1. Every postmortem in the directory is indexed.
    # ------------------------------------------------------------------
    def test_every_postmortem_has_a_row(self):
        indexed = {
            resolve_target(target) for _, target in self.rows
        }
        missing = [
            path.name
            for path in self.files
            if path.resolve() not in indexed
        ]
        self.assertEqual(
            missing,
            [],
            "postmortem(s) without an index row in "
            "docs/postmortems/README.md: "
            + ", ".join(missing)
            + " - the index presents itself as the complete incident "
            "record and the repository README links it as such; add the "
            "row (date, severity, summary, status) or the postmortem "
            "ships invisibly to anyone reading the index",
        )

    # ------------------------------------------------------------------
    # 2. Every index row resolves to a postmortem that exists.
    # ------------------------------------------------------------------
    def test_every_row_resolves(self):
        file_set = {path.resolve() for path in self.files}
        dangling = [
            f"[{label}]({target})"
            for label, target in self.rows
            if resolve_target(target) not in file_set
        ]
        self.assertEqual(
            dangling,
            [],
            "index row(s) whose link target is not a postmortem in "
            "docs/postmortems/: "
            + ", ".join(dangling)
            + " - a row for a deleted or renamed postmortem sends a "
            "responder to a dead link; remove the row or restore the "
            "file",
        )

    # ------------------------------------------------------------------
    # 3. Full-path matching: a row pointing at README.md itself never
    #    covers a postmortem, and no postmortem has two rows.
    # ------------------------------------------------------------------
    def test_rows_never_cover_via_the_index_itself(self):
        index_path = INDEX.resolve()
        self.assertNotIn(
            index_path,
            {resolve_target(target) for _, target in self.rows},
            "an index row links docs/postmortems/README.md itself - the "
            "index cannot cover a postmortem by linking itself; point "
            "the row at the postmortem file",
        )

    def test_no_duplicate_rows(self):
        targets = [resolve_target(target) for _, target in self.rows]
        duplicates = sorted(
            {
                path.name
                for path in targets
                if targets.count(path) > 1
            }
        )
        self.assertEqual(
            duplicates,
            [],
            "postmortem(s) with more than one index row: "
            + ", ".join(duplicates)
            + " - a split or renamed row that leaves the old one behind "
            "makes the index disagree with itself about the incident "
            "count",
        )

    # ------------------------------------------------------------------
    # 4. The index's count sentence matches the table it summarizes,
    #    in both directions: the numeral counts the rows, and the
    #    all-RESOLVED claim holds of every status cell.
    # ------------------------------------------------------------------
    def test_count_sentence_counts_the_table(self):
        self.assertEqual(
            len(self.rows),
            len(self.files),
            "the index's table has "
            f"{len(self.rows)} row(s) for {len(self.files)} postmortem(s) "
            "in docs/postmortems/ - the table and the directory disagree",
        )
        match = COUNT_SENTENCE_RE.search(self.index_text)
        self.assertIsNotNone(
            match,
            "the index's completeness sentence ('All N existing "
            "postmortems are `RESOLVED`') is missing or reworded - it "
            "is the index's summary claim and this suite holds its "
            "count to the table; reword it as 'All "
            f"{len(self.files)} existing postmortems are `RESOLVED`' "
            "(and only claim RESOLVED when every status cell is)",
        )
        self.assertEqual(
            int(match.group(1)),
            len(self.files),
            f"the index's completeness sentence claims "
            f"{match.group(1)} existing postmortem(s) but the table "
            f"carries {len(self.files)} - a postmortem landed (or was "
            "removed) without rewriting the sentence",
        )

    def test_resolved_claim_holds_of_every_status_cell(self):
        match = COUNT_SENTENCE_RE.search(self.index_text)
        if match is None:
            self.skipTest(
                "count sentence absent - test_count_sentence_counts_"
                "the_table already fails on it"
            )
        not_resolved = []
        for label, target in self.rows:
            row = re.search(
                r"^\|\s*\[`"
                + re.escape(label)
                + r"`\]\("
                + re.escape(target)
                + r"\)\s*\|(.*)$",
                self.index_text,
                re.MULTILINE,
            )
            cells = [cell.strip() for cell in row.group(1).split("|")]
            status = cells[-2] if len(cells) >= 2 else ""
            if status != "RESOLVED":
                not_resolved.append(f"{label} (status '{status}')")
        self.assertEqual(
            not_resolved,
            [],
            "the index claims all existing postmortems are RESOLVED "
            "but these row(s) carry another status: "
            + ", ".join(not_resolved)
            + " - reword the sentence (or update the stale status)",
        )

    # ------------------------------------------------------------------
    # 5. The one-hop rule: the surfaces that point at the index
    #    resolve, and each row carries the facts the policy routes on.
    # ------------------------------------------------------------------
    def test_repository_readme_links_the_index(self):
        self.assertIn(
            "docs/postmortems/README.md",
            self.readme_text,
            "README.md's Operations section no longer links the "
            "postmortems index - the index is unreachable from the "
            "repository's front page",
        )

    def test_index_links_the_policy_and_template(self):
        for link in ("severity-levels.md", "postmortem-template.md"):
            self.assertRegex(
                self.index_text,
                r"\]\([^)]*" + re.escape(link),
                f"the index no longer links {link} as a markdown link - "
                "the policy that routes incidents to postmortems and "
                "the template that shapes them must stay one hop (a "
                "clickable link, not bare text) from every row",
            )

    def test_every_row_carries_the_date_and_severity_columns(self):
        for label, target in self.rows:
            row = re.search(
                r"^\|\s*\[`"
                + re.escape(label)
                + r"`\]\("
                + re.escape(target)
                + r"\)\s*\|(.*)$",
                self.index_text,
                re.MULTILINE,
            )
            self.assertIsNotNone(
                row,
                f"the row for {label} is not re-findable by its label - "
                "the table's shape changed under the suite",
            )
            cells = [
                cell.strip() for cell in row.group(1).split("|")
            ]
            self.assertGreaterEqual(
                len(cells),
                4,
                f"the row for {label} carries "
                f"{len(cells)} fact column(s) after the link - the "
                "index promises date, severity, summary and status per "
                "row (README: 'filed postmortems with date, severity, "
                "and one-line summaries')",
            )
            date_cell, severity_cell = cells[0], cells[1]
            self.assertRegex(
                date_cell,
                r"^\d{4}-\d{2}-\d{2}$",
                f"the row for {label} carries '{date_cell}' in its date "
                "column - the date must be the YYYY-MM-DD the "
                "postmortem's filename and header carry",
            )
            self.assertRegex(
                severity_cell,
                r"^P[1-4]$",
                f"the row for {label} carries '{severity_cell}' in its "
                "severity column - the severity policy routes P1/P2 "
                "incidents here, so the column must stay a P1-P4 level",
            )


if __name__ == "__main__":
    unittest.main()
