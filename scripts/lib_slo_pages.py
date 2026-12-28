#!/usr/bin/env python3
r"""The split SLO document, read as one document.

``docs/slo.md`` was a single 1550-line file sitting at its
file-size-ratchet ceiling with zero headroom (its SLOs section alone
1418 lines with no subsections), so issue #1256 split it into a
directory: an index page (``docs/slo/README.md`` carrying the title,
the user-facing-service section, the SLIs table and the
Recommendations section) plus one page per concern group of the SLOs
section. The split kept every heading anchor reachable, so the ~50
doc-drift suites' needles (phrases from any section) still hold - but
each suite reads the document as ONE text, and the sections now live
in six files.

This module restores that single-document view without undoing the
split: :class:`SloPages` quacks like the ``Path`` the suites'
``SLO_DOC`` constants used to be (``read_text``, ``name``,
``is_file``), and its ``read_text`` returns the index page and every
concern page concatenated in a stable order (index, core targets,
structured records, patrol and canary, alert layer and lint,
coverage gaps and currency). The old single file remains as a
redirect stub pointing humans at the split pages; the suites read
the pages, not the stub, so a needle that moves between sections
keeps passing wherever it lands.

The order mirrors the reading order the index links the pages in, so
the concatenated text is the same reading a person scrolling the
split pages top to bottom gets - the property the census gate's
prose-integer anchors and every drift suite's whole-document regex
depend on.
"""

from pathlib import Path

# The split-document mechanics are shared with the runbook split's
# reader: one base class owns the Path-like concatenated-page view,
# so the jscpd ratchet (baseline 0) sees one implementation.
from lib_split_doc_pages import _SplitDocPages

REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DIR = REPO_ROOT / "docs" / "slo"

# Stable page order: the index first (the title, the user-facing
# service section, the SLIs table and the Recommendations section live
# there), then the concern pages in the order the index links them in.
_PAGE_NAMES = (
    "README.md",
    "slo-core-targets.md",
    "slo-structured-records.md",
    "slo-patrol-canary-records.md",
    "slo-alert-layer-and-lint.md",
    "slo-coverage-gaps.md",
)

_STUB_NAME = "slo.md"


class SloPages(_SplitDocPages):
    """A ``Path``-like view of the split SLO doc's concatenated text.

    The Path-like mechanics (the concatenated read, the stub name, the
    all-pages-exist check) are the base class's; only the directory,
    the page order and the stub name are this document's own.
    """

    _dir = SLO_DIR
    _page_names = _PAGE_NAMES
    _stub_name = _STUB_NAME


def slo_pages() -> SloPages:
    """Return the shared ``SloPages`` instance."""
    return SloPages()
