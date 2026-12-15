#!/usr/bin/env python3
r"""The split Scheduled Workflow Failure runbook, read as one document.

``runbooks/scheduled-workflow-failure.md`` was a single 1515-line file
that 18 PRs touched in one week (9 concurrent pairs), so issue #1047
split it into a directory: an index page
(``runbooks/scheduled-workflow-failure/README.md``) plus one page per
top-level section. The split kept every heading anchor reachable, so
the doc-drift suites' needles (phrases from any section) still hold -
but each suite reads the runbook as ONE text, and the sections now
live in four files.

This module restores that single-document view without undoing the
split: :class:`RunbookPages` quacks like the ``Path`` the suites'
``RUNBOOK`` constants used to be (``read_text``, ``name``, ``is_file``),
and its ``read_text`` returns the index page and every section page
concatenated in a stable order (index, immediate triage, incident
class, closing the loop). The old single file remains as a redirect
stub pointing humans at the split pages; the suites read the pages,
not the stub, so a needle that moves between sections keeps passing
wherever it lands.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_DIR = REPO_ROOT / "runbooks" / "scheduled-workflow-failure"

# Stable page order: the index first (the "When to Use", "Known
# Recurring Failure Signatures" and "Notes" sections live there), then
# the remaining sections in the reading order the index links them in.
_PAGE_NAMES = (
    "README.md",
    "immediate_triage.md",
    "incident_class_correlated.md",
    "closing_the_loop.md",
)

_STUB_NAME = "scheduled-workflow-failure.md"


class RunbookPages:
    """A ``Path``-like view of the split runbook's concatenated text."""

    def __init__(self) -> None:
        self._pages = [RUNBOOK_DIR / name for name in _PAGE_NAMES]

    def read_text(self, encoding: str = "utf-8") -> str:
        """Return every split page's text, concatenated in order."""
        return "\n\n".join(
            page.read_text(encoding=encoding) for page in self._pages
        )

    @property
    def name(self) -> str:
        """The old single file's name, as the suites' messages cite it."""
        return _STUB_NAME

    def is_file(self) -> bool:
        """True while every split page exists (the doc's existence)."""
        return all(page.is_file() for page in self._pages)


def runbook_pages() -> RunbookPages:
    """Return the shared ``RunbookPages`` instance."""
    return RunbookPages()
