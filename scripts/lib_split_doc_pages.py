#!/usr/bin/env python3
r"""The shared Path-like mechanics for a split document read as one.

A split document (the #1047 runbook split, the #1256 SLO split) keeps
every heading anchor reachable by moving its sections into a directory
of pages, but the doc-drift suites and gates that read it treat it as
ONE text through a ``Path``-like object. The mechanics that view needs
- the concatenated read in a stable page order, the old single file's
name for the suites' messages, the all-pages-exist existence check -
are identical for every split document, so they live here once:
:class:`_SplitDocPages` carries them, and each document's reader
module subclasses it with only its own directory, page order and stub
name.

The class is deliberately private to this module's importers (the
leading underscore): the public surface is each document's own
``*_pages()`` accessor, the shape the suites' constants already use.
"""

from pathlib import Path


class _SplitDocPages:
    """A ``Path``-like view of a split document's concatenated text."""

    #: The split directory (a ``Path``), set by the subclass.
    _dir: Path

    #: The page filenames in stable reading order, set by the subclass.
    _page_names: tuple[str, ...]

    #: The old single file's name, as the suites' messages cite it.
    _stub_name: str

    def __init__(self) -> None:
        self._pages = [self._dir / name for name in self._page_names]

    def read_text(self, encoding: str = "utf-8") -> str:
        """Return every split page's text, concatenated in order."""
        return "\n\n".join(
            page.read_text(encoding=encoding) for page in self._pages
        )

    @property
    def name(self) -> str:
        """The old single file's name, as the suites' messages cite it."""
        return self._stub_name

    def is_file(self) -> bool:
        """True while every split page exists (the doc's existence)."""
        return all(page.is_file() for page in self._pages)
