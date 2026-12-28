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

# The split-document mechanics are shared with the SLO split's reader
# (#1256): one base class owns the Path-like concatenated-page view,
# so the jscpd ratchet (baseline 0) sees one implementation.
from lib_split_doc_pages import _SplitDocPages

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


class RunbookPages(_SplitDocPages):
    """A ``Path``-like view of the split runbook's concatenated text.

    The Path-like mechanics (the concatenated read, the stub name, the
    all-pages-exist check) are the base class's; only the directory,
    the page order and the stub name are this document's own.
    """

    _dir = RUNBOOK_DIR
    _page_names = _PAGE_NAMES
    _stub_name = _STUB_NAME


def runbook_pages() -> RunbookPages:
    """Return the shared ``RunbookPages`` instance."""
    return RunbookPages()
