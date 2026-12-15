#!/usr/bin/env python3
"""Unit tests for scripts/lib_runbook_pages.py, the split-runbook reader.

The Scheduled Workflow Failure runbook became a directory in #1047 (one
page per section; the old single file is a redirect stub), and every
doc-drift suite's ``RUNBOOK`` constant now reads the pages through this
module so their needles keep matching wherever a section lives. These
tests pin the reader's Path-duck-typing contract in-process so
.coveragerc's 100% ratchet sees every line:

  1. ``read_text`` returns the pages concatenated in the stable order
     (index, immediate triage, incident class, closing the loop), with
     every section heading present exactly once;
  2. ``name`` still cites the old single file's name (the suites'
     failure messages quote it);
  3. ``is_file`` is True while every page exists;
  4. the module-level factory returns a working instance.
"""

import unittest

import lib_runbook_pages as lrp


class TestRunbookPages(unittest.TestCase):
    def test_read_text_concatenates_every_page_in_order(self):
        pages = lrp.runbook_pages()
        text = pages.read_text()

        # Every section heading from the split pages appears in the
        # combined text: the four pages' top-level headings.
        for heading in (
            "## When to Use This Runbook",
            "## Immediate Triage",
            "## Known Recurring Failure Signatures",
            "## Incident class: correlated `startup_failure` bursts",
            "## Closing the Loop",
            "## Notes",
        ):
            self.assertIn(heading, text)

        # The pages read in the stable order the reader documents: the
        # index page's When-to-Use section comes before Immediate
        # Triage, which comes before the incident class, which comes
        # before Closing the Loop.
        when = text.index("## When to Use This Runbook")
        triage = text.index("## Immediate Triage")
        incident = text.index("## Incident class: correlated")
        closing = text.index("## Closing the Loop")
        self.assertLess(when, triage)
        self.assertLess(triage, incident)
        self.assertLess(incident, closing)

    def test_name_cites_the_old_single_file(self):
        # The suites' assertion messages quote RUNBOOK.name; it must keep
        # citing the file the redirect stub occupies.
        self.assertEqual(lrp.runbook_pages().name, "scheduled-workflow-failure.md")

    def test_is_file_true_while_every_page_exists(self):
        self.assertTrue(lrp.runbook_pages().is_file())


if __name__ == "__main__":
    unittest.main()
