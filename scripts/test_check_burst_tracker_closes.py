"""Tests for scripts/check_burst_tracker_closes.py (entry point, CLI).

The CLI suites of the original single-file test module (issue #1043's
per-concern test split): the ``--selftest`` smoke path, the bare
invocation, and the argv contracts. The classification and walk suites
moved to ``scripts/test_burst_close_rules.py`` and
``scripts/test_burst_api_walk.py``; the entry module re-exports both
sides' names, so the historical ``gate.<name>`` references keep
resolving. This file also pins the re-export surface itself (issue
#1043's both-directions guard: a name the split modules drop from the
entry surface fails here, because the sibling suites and any external
caller reach those names through ``check_burst_tracker_closes``).
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout

import check_burst_tracker_closes as gate

class CliTests(unittest.TestCase):
    def test_selftest_prints_the_fixture_verdict(self):
        # The selftest's first fixture is the #890 shape, so its verdict
        # is a violation: the selftest is the audit's own smoke test and
        # must say VIOLATION-shaped things, not OK-shaped ones.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("compliant=False", buf.getvalue())
        self.assertIn("no clean-window all-clear", buf.getvalue())

    def test_selftest_prints_the_reopened_fixture_verdict(self):
        # The selftest's second fixture is the #937 shape: a reopened
        # tracker's two past closes both judged, so the smoke test
        # exercises the per-close-event contract with no network too.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("reopened tracker closes=2 violations=2", buf.getvalue())
        self.assertIn("the tracker was reopened (state: open)", buf.getvalue())

    def test_selftest_prints_the_owner_ruling_fixture_verdict(self):
        # The selftest's third fixture is the #906/#945 shape: the
        # owner's ruling comment on the timeline makes the close
        # compliant, so the smoke test exercises the owner-ruling
        # recognition with no network too.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("owner-ruling close compliant=True", buf.getvalue())
        self.assertIn("clubanderson at 2026-12-09T15:40:09Z", buf.getvalue())

    def test_bare_invocation_exits_zero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli([])
        self.assertEqual(code, 0)
        self.assertIn("--audit", buf.getvalue())




class ReExportSurfaceTests(unittest.TestCase):
    """The split's import surface, pinned (issue #1043).

    The original monolith exposed every classification and walk name on
    one module; the split moves them to ``lib_burst_close_rules`` and
    ``lib_burst_api_walk`` but the entry module imports them back, so
    every historical ``gate.<name>`` reference (the sibling suites, and
    any caller outside this repository's tests) keeps resolving. This
    pins that surface: a name dropped from the re-export fails here
    instead of failing wherever a suite references it.
    """

    def test_classification_rules_are_re_exported(self):
        for name in (
            "classify_close",
            "select_ruling_evidence",
            "select_close_events",
            "classify_tracker_closes",
            "workflow_name_from_title",
            "classify_tracker_close",
            "_parse_iso_instant",
            "_render_gap",
            "_probe_window_end",
            "BURST_TRACKER_TITLE",
            "CLEAN_WINDOW_HEADING",
            "RULING_EVIDENCE_ASSOCIATIONS",
            "WORKFLOW_FAILURE_TITLE_PREFIX",
            "KEYWORD_CLOSE_ACTOR_SUFFIX",
            "POST_CLOSE_PROBE_MINUTES",
        ):
            with self.subTest(name=name):
                self.assertTrue(
                    hasattr(gate, name),
                    "check_burst_tracker_closes no longer re-exports "
                    "{}; the split moved it to lib_burst_close_rules "
                    "but the entry surface must keep it importable "
                    "(issue #1043)".format(name),
                )

    def test_walk_reads_are_re_exported(self):
        for name in (
            "_gh_api",
            "_read_events_page",
            "_post_close_success",
            "_walk_issue_listing",
            "_read_close_events",
            "list_trackers",
            "audit_repository",
            "list_failure_trackers",
            "_resolve_workflow_file",
            "_verifying_runs",
            "_runs_at_or_after_count",
            "audit_failure_tracker_closes",
            "VERIFYING_RUNS_PAGE_SIZE",
            "WORKFLOW_LISTING_PAGE_SIZE",
            "LISTING_PAGE_SIZE",
            "LISTING_PAGE_CAP",
            "COMMENTS_PAGE_SIZE",
            "EVENTS_PAGE_SIZE",
            "EVENTS_PAGE_CAP",
        ):
            with self.subTest(name=name):
                self.assertTrue(
                    hasattr(gate, name),
                    "check_burst_tracker_closes no longer re-exports "
                    "{}; the split moved it to lib_burst_api_walk but "
                    "the entry surface must keep it importable "
                    "(issue #1043)".format(name),
                )


if __name__ == "__main__":
    unittest.main()
