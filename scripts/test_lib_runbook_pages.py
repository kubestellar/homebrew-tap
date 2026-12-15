#!/usr/bin/env python3
r"""Unit tests for scripts/lib_runbook_pages.py, the split-runbook reader.

The Scheduled Workflow Failure runbook was split per section (issue
#1047): an index page plus one page per section under
``runbooks/scheduled-workflow-failure/``. ``RunbookPages`` gives every
doc-drift suite's ``RUNBOOK`` constant its old single-``Path`` view of
the concatenated pages, so a needle keeps matching wherever its section
now lives. This module covers the view's remaining surface in-process
so ``.coveragerc``'s 100% ratchet sees every method:

  1. ``is_file`` is True while every split page exists - the existence
     contract the doc-drift suites' ``test_runbook_exists`` cases lean
     on - and False when a page is missing (a renamed or deleted page
     must read as the runbook being gone, not as a half-runbook);
  2. ``name`` is the old single file's name, the name the suites'
     failure messages cite;
  3. ``runbook_pages`` returns the shared instance;
  4. ``read_text`` returns every page concatenated, each section's
     heading present, in the stable page order the module pins.
"""

import unittest

from lib_runbook_pages import (
    RUNBOOK_DIR,
    RunbookPages,
    runbook_pages,
)


class RunbookPagesTests(unittest.TestCase):
    def test_is_file_true_while_every_page_exists(self):
        # The doc's existence check every suite's RUNBOOK constant
        # backs: all pages present reads as the runbook existing.
        self.assertTrue(RunbookPages().is_file())

    def test_is_file_false_when_a_page_is_missing(self):
        pages = RunbookPages()
        # A missing page (rename, deletion) must read as the runbook
        # being gone, never as a present half-runbook.
        real = pages._pages[0]
        saved = real.read_text(encoding="utf-8")
        real.unlink()
        try:
            self.assertFalse(pages.is_file())
        finally:
            real.write_text(saved, encoding="utf-8")

    def test_name_is_the_old_single_file_name(self):
        # The suites' failure messages cite the old single file's name;
        # the view must keep returning it, not the directory's.
        self.assertEqual(RunbookPages().name, "scheduled-workflow-failure.md")

    def test_runbook_pages_returns_the_shared_instance(self):
        self.assertIsInstance(runbook_pages(), RunbookPages)

    def test_read_text_concatenates_every_page_in_order(self):
        # Every section's heading must survive the concatenation, so a
        # needle pinned to any section keeps matching the view.
        text = RunbookPages().read_text(encoding="utf-8")
        for heading in (
            "## Immediate Triage",
            "## Incident class:",
            "## Closing the Loop",
        ):
            self.assertIn(heading, text)
        # Stable order: the index page's own heading precedes the
        # first section's.
        self.assertLess(
            text.index("# Scheduled Workflow Failure Runbook"),
            text.index("## Immediate Triage"),
        )

    def test_pages_live_under_the_runbook_directory(self):
        # The view reads the split pages, not the old single file: the
        # pages it holds all live under the section directory.
        pages = RunbookPages()
        self.assertTrue(pages._pages)
        for page in pages._pages:
            self.assertEqual(page.parent, RUNBOOK_DIR)


if __name__ == "__main__":
    unittest.main()
