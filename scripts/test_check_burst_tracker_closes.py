"""Tests for scripts/check_burst_tracker_closes.py (burst-tracker close gate).

Red-first verified against issue #897's three 2026-12-07 instances: with
the classification logic removed, every compliance assertion below fails;
with it, all pass. The fixtures mirror the real timelines of #867 and
#890 (comment bodies paraphrased; the timestamps, close times and the
heading shape are the contract being tested).

The per-close-event arms (ClassifyTrackerClosesTests, OpenListingWalkTests,
CloseEventHistoryWalkTests) red-first verified the same way against the
closed-only original: with the open-state walk, the events read, or the
per-close classifier removed, every one of those assertions fails (the
pristine audit judged one verdict per finally-closed tracker from
closed_at, and a reopened tracker produced none at all).
"""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import check_burst_tracker_closes as gate

# The all-clear comment the patrol's clean-window-body mode renders
# (heading + the first detail rows; classify_close pins only the heading).
ALL_CLEAR_BODY = (
    "## Clean window: pull_request_target startup_failure burst\n\n"
    "The scheduled Actions-API patrol found **zero** `pull_request_target` "
    "workflow runs that concluded `startup_failure` in the last 26 hours.\n"
)

# The #890 shape: two comments (a classification and a claim), no
# all-clear, closed by a record PR's keyword at 11:23:15Z with 83
# in-class runs in the window.
NO_ALL_CLEAR_TIMELINE = [
    {"body": "Verified the burst signature and the sibling correlation...", "created_at": "2026-12-07T09:46:51Z"},
    {"body": "Hive agent scanner-2 started work on this issue...", "created_at": "2026-12-07T11:03:37Z"},
]

# The compliant shape: the patrol posted its all-clear, then a
# maintainer closed the issue with that comment as the evidence.
ALL_CLEAR_TIMELINE = [
    {"body": "classification comment", "created_at": "2026-12-08T08:30:00Z"},
    {"body": ALL_CLEAR_BODY, "created_at": "2026-12-09T08:24:00Z"},
]


class ClassifyCloseTests(unittest.TestCase):
    def test_close_without_all_clear_is_a_violation(self):
        # The #890 instance: closed by a keyword, no all-clear on the
        # timeline. The contract says the all-clear is the evidence; its
        # absence is the violation, whatever closed the issue.
        verdict = gate.classify_close(NO_ALL_CLEAR_TIMELINE, "2026-12-07T11:23:15Z")
        self.assertFalse(verdict["compliant"])
        self.assertIn("no clean-window all-clear", verdict["reason"])

    def test_close_with_all_clear_is_compliant(self):
        verdict = gate.classify_close(ALL_CLEAR_TIMELINE, "2026-12-09T09:00:00Z")
        self.assertTrue(verdict["compliant"])
        self.assertIn("all-clear present", verdict["reason"])

    def test_open_issue_is_not_judged(self):
        # An open tracker has no close to judge; the audit must not
        # count it either way.
        verdict = gate.classify_close(NO_ALL_CLEAR_TIMELINE, None, state="open")
        self.assertTrue(verdict["compliant"])
        self.assertIn("open", verdict["reason"])

    def test_all_clear_must_carry_the_patrol_heading_exactly(self):
        # A comment that merely discusses a clean window (the reopen
        # comment on #867 described the close condition in prose) is not
        # the patrol's all-clear; only the rendered clean-window-body
        # heading counts, so prose cannot satisfy the contract.
        prose_timeline = [
            {
                "body": "Re-opening: the close condition is still unmet. "
                "What closes it: the burst clears AND a patrol window "
                "reports a clean pass.",
                "created_at": "2026-12-07T06:06:40Z",
            }
        ]
        verdict = gate.classify_close(prose_timeline, "2026-12-07T06:11:38Z")
        self.assertFalse(verdict["compliant"])

    def test_all_clear_heading_after_leading_whitespace_still_counts(self):
        # A body whose heading is preceded by a blank line (a re-render
        # or a quote) still counts; only leading non-heading text would
        # not (covered by the prose test above).
        timeline = [{"body": "\n\n" + ALL_CLEAR_BODY, "created_at": "2026-12-09T08:24:00Z"}]
        verdict = gate.classify_close(timeline, "2026-12-09T09:00:00Z")
        self.assertTrue(verdict["compliant"])

    def test_unknown_close_time_still_reports_a_violation(self):
        # A close with no timestamp (a stripped API record) is still a
        # close without evidence; the reason must name that, not crash.
        verdict = gate.classify_close(NO_ALL_CLEAR_TIMELINE, None, state="closed")
        self.assertFalse(verdict["compliant"])
        self.assertIn("unknown time", verdict["reason"])

    def test_empty_comment_list_is_a_violation_when_closed(self):
        # A tracker closed with zero comments has no all-clear either;
        # the earliest closes in the class looked exactly like this.
        verdict = gate.classify_close([], "2026-12-07T02:07:14Z")
        self.assertFalse(verdict["compliant"])

    def test_tracker_title_is_the_stable_filing_key(self):
        # The audit's search and the patrol's filing share this title; if
        # either drifts, the audit stops finding the trackers the patrol
        # files. The filing site is the workflow's TITLE assignment (the
        # shell script is mode-driven and takes the title from it), so
        # pin the string where it is actually written.
        repo_root = Path(__file__).resolve().parent.parent
        patrol_workflow = (
            repo_root / ".github" / "workflows" / "startup-failure-patrol.yml"
        )
        self.assertIn(
            'TITLE="{}"'.format(gate.BURST_TRACKER_TITLE),
            patrol_workflow.read_text(encoding="utf-8"),
            "the patrol workflow no longer files under the title this "
            "gate audits; the audit and the filing key must move together",
        )


class CliTests(unittest.TestCase):
    def test_selftest_prints_the_fixture_verdict(self):
        # The selftest fixture is the #890 shape, so its verdict is a
        # violation: the selftest is the audit's own smoke test and
        # must say VIOLATION-shaped things, not OK-shaped ones.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("compliant=False", buf.getvalue())
        self.assertIn("no clean-window all-clear", buf.getvalue())

    def test_selftest_prints_the_reopened_tracker_closes(self):
        # The selftest's second fixture is the #867 shape the
        # closed-only walk hid: two past closes on a tracker now back
        # to state=open, both violations, the first reason carrying
        # the reopen note.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("reopened tracker closes=2 violations=2", buf.getvalue())
        self.assertIn("the tracker was reopened (state: open)", buf.getvalue())

    def test_bare_invocation_exits_zero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli([])
        self.assertEqual(code, 0)
        self.assertIn("--audit", buf.getvalue())


class FakeRun:
    """A completed-process stand-in for subprocess.run (no network)."""

    def __init__(self, stdout: str = "", returncode: int = 0, stderr: str = ""):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


class AuditRepositoryTests(unittest.TestCase):
    """In-process tests for the live mode's query-and-classify loop.

    ``_gh_api`` is the only network touchpoint; the tests swap
    ``subprocess.run`` for a fixture map keyed by the API path, so the
    loop's title filter, comment shaping, and verdict assembly run
    under coverage with no network and no real ``gh``.
    """

    def _patch_gh(self, responses: dict[str, str]):
        def fake_run(argv, **_kwargs):
            path = argv[-1]
            if path not in responses:
                return FakeRun(returncode=1, stderr="unexpected path {}".format(path))
            return FakeRun(stdout=responses[path])

        real_run = gate.subprocess.run
        gate.subprocess.run = fake_run
        self.addCleanup(setattr, gate.subprocess, "run", real_run)

    def test_audit_reports_violations_with_evidence(self):
        # The real 2026-12-07 shape: two closed trackers, neither with
        # an all-clear. The audit must report both as VIOLATION and
        # print the summary line with the violation count. Each
        # tracker's event history carries one close event, judged by
        # the per-close-event contract.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [
                        {"number": 99, "title": "unrelated issue"},
                        {
                            "number": 890,
                            "title": gate.BURST_TRACKER_TITLE,
                            "closed_at": "2026-12-07T11:23:15Z",
                            "state": "closed",
                        },
                        {
                            "number": 867,
                            "title": gate.BURST_TRACKER_TITLE,
                            "closed_at": "2026-12-07T06:11:38Z",
                            "state": "closed",
                        },
                    ]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    []
                ),
                "repos/demo/repo/issues/890/comments?per_page=100": json.dumps(
                    [{"body": "classification", "created_at": "2026-12-07T09:46:51Z"}]
                ),
                "repos/demo/repo/issues/867/comments?per_page=100": json.dumps([]),
                "repos/demo/repo/issues/890/events?per_page=100&page=1": json.dumps(
                    [{"event": "closed", "created_at": "2026-12-07T11:23:16Z"}]
                ),
                "repos/demo/repo/issues/867/events?per_page=100&page=1": json.dumps(
                    [{"event": "closed", "created_at": "2026-12-07T06:11:38Z"}]
                ),
            }
        )
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [890, 867])
        self.assertFalse(all(v["compliant"] for v in verdicts))
        # The CLI wrapper prints one line per close plus the summary.
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("#890 closed 2026-12-07T11:23:16Z: VIOLATION", out)
        self.assertIn("#867 closed 2026-12-07T06:11:38Z: VIOLATION", out)
        self.assertIn(
            "2 tracker(s), 2 close event(s) judged, 2 contract violation(s)", out
        )

    def test_audit_reports_clean_when_tracker_had_all_clear(self):
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [
                        {
                            "number": 100,
                            "title": gate.BURST_TRACKER_TITLE,
                            "closed_at": "2026-12-10T09:00:00Z",
                            "state": "closed",
                        }
                    ]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    []
                ),
                "repos/demo/repo/issues/100/comments?per_page=100": json.dumps(
                    [
                        {
                            "body": (
                                "## Clean window: pull_request_target "
                                "startup_failure burst\n"
                            ),
                            "created_at": "2026-12-10T08:24:00Z",
                        }
                    ]
                ),
                "repos/demo/repo/issues/100/events?per_page=100&page=1": json.dumps(
                    [{"event": "closed", "created_at": "2026-12-10T09:00:01Z"}]
                ),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertIn("#100", buf.getvalue())
        self.assertIn(": OK", buf.getvalue())
        self.assertIn(
            "1 tracker(s), 1 close event(s) judged, 0 contract violation(s)",
            buf.getvalue(),
        )

    def test_audit_with_no_closed_trackers_reports_and_exits_zero(self):
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [{"number": 1, "title": "unrelated", "closed_at": "x"}]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    []
                ),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertIn("no closed", buf.getvalue())

    def test_audit_empty_api_response_is_not_a_clean_read(self):
        # An empty stdout from gh parses as no issues; the audit then
        # reports none found (the dead-query case is the non-zero exit
        # below). This pins the empty-string branch in _gh_api.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": "",
                "repos/demo/repo/issues?state=open&per_page=100&page=1": "",
            }
        )
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual(verdicts, [])

    def test_dead_query_fails_loudly(self):
        # A failed gh call must raise, never read as a clean result -
        # the same polarity rule the patrol's list-runs mode follows.
        def failing_run(argv, **_kwargs):
            return FakeRun(returncode=1, stderr="gh: auth failure")

        real_run = gate.subprocess.run
        gate.subprocess.run = failing_run
        self.addCleanup(setattr, gate.subprocess, "run", real_run)
        with self.assertRaises(RuntimeError):
            gate._gh_api("repos/demo/repo/issues?state=closed&per_page=100&page=1")
        # Through the CLI, the RuntimeError becomes exit 1 with the
        # query-failed line on stderr.
        buf = io.StringIO()
        import contextlib

        with redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()) as err:
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 1)
        self.assertIn("query failed", err.getvalue())


class AuditPaginationTests(AuditRepositoryTests):
    """The closed-issue listing must be read to its end (#913).

    The /repos/{repo}/issues?state=closed endpoint returns closed issues
    and closed PRs (907 items in this tap today), newest-created first.
    A page-1-only read goes blind as merges push closed trackers past
    page 1, and the blind spot is silent: the audit reports fewer
    verdicts, not an error. These tests pin the page walk - a tracker on
    page 2 must produce a verdict - and the truncation-polarity rule at
    the page cap. Fixtures reuse the AuditRepositoryTests _patch_gh
    fixture-map pattern (subclassing it rather than copying the block,
    so the jscpd ratchet stays clean), keyed by the exact paged path.
    """

    @staticmethod
    def _filler(count: int, start_number: int = 1) -> list[dict]:
        return [
            {"number": n, "title": "unrelated merged PR", "closed_at": "x"}
            for n in range(start_number, start_number + count)
        ]

    def _open_listing(self, items: list[dict] | None = None) -> dict[str, str]:
        """The open-state listing fixture: the walk beside the closed one."""
        return {
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                items or []
            )
        }

    def test_tracker_on_page_two_produces_a_verdict(self):
        # The #913 shape: page 1 is 100 unrelated closed items, the
        # closed tracker sits on page 2 behind them, and page 2 ends
        # short (fewer than 100 items) so the walk stops there. The
        # pristine page-1-only read returns no verdict for it (red-first
        # verified against the unpaged original); the paged walk must
        # see it.
        page_two = self._filler(98) + [
            {
                "number": 890,
                "title": gate.BURST_TRACKER_TITLE,
                "closed_at": "2026-12-07T11:23:15Z",
                "state": "closed",
            }
        ]
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                self._filler(100)
            ),
            "repos/demo/repo/issues?state=closed&per_page=100&page=2": json.dumps(
                page_two
            ),
            "repos/demo/repo/issues/890/comments?per_page=100": json.dumps([]),
            "repos/demo/repo/issues/890/events?per_page=100&page=1": json.dumps(
                [{"event": "closed", "created_at": "2026-12-07T11:23:16Z"}]
            ),
        }
        responses.update(self._open_listing())
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [890])
        self.assertFalse(verdicts[0]["compliant"])

    def test_full_listing_stops_after_a_short_page(self):
        # A 202-item listing is 3 reads: two full pages plus a 1-item
        # page. A fourth read must never happen (the fixture map would
        # fail it loudly if it did).
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                self._filler(100)
            ),
            "repos/demo/repo/issues?state=closed&per_page=100&page=2": json.dumps(
                self._filler(100, start_number=101)
            ),
            "repos/demo/repo/issues?state=closed&per_page=100&page=3": json.dumps(
                self._filler(1, start_number=201)
            ),
        }
        responses.update(self._open_listing())
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual(verdicts, [])  # no trackers, but the walk completed

    def test_empty_first_page_is_a_complete_read(self):
        # Zero closed items: one read, one empty page, walk ends. The
        # empty-stdout branch of _gh_api returns [] (short page), so the
        # audit reports no closed trackers rather than looping forever.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": "",
                "repos/demo/repo/issues?state=open&per_page=100&page=1": "",
            }
        )
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual(verdicts, [])

    def test_listing_still_full_at_the_page_cap_fails_loudly(self):
        # Truncation polarity: a listing still full at LISTING_PAGE_CAP
        # must raise, never read as a complete (clean) audit - the same
        # rule the patrol's list-runs mode carries (PR #905). The cap is
        # shrunk to 3 pages for the test so the fixture map stays small
        # while the walk itself, the full-page reads, and the raise at
        # the cap all execute exactly as they do at the real cap.
        real_cap = gate.LISTING_PAGE_CAP
        gate.LISTING_PAGE_CAP = 3
        self.addCleanup(setattr, gate, "LISTING_PAGE_CAP", real_cap)
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page={}".format(
                page
            ): json.dumps(self._filler(100))
            for page in range(1, gate.LISTING_PAGE_CAP + 1)
        }
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            gate.audit_repository("demo/repo")
        self.assertIn("truncated read", str(raised.exception))


class CommentPageGuardTests(AuditRepositoryTests):
    """The per-tracker comment read must refuse a full page (#921).

    console-kb found this exact gap in its audit (its #4118, fixed as
    its #4119): the comment timeline is read once at per_page=100, and
    a page that comes back exactly full can hold the all-clear past
    page 1 - the all-clear classify_close keys on is the LAST comment
    chronologically on a correctly-closed tracker, the one most likely
    past page 1. Judging a possibly-truncated timeline reports a
    compliant close as a VIOLATION (or the reverse); the audit must
    refuse instead, the same truncation-polarity rule the listing
    walk's cap carries.
    """

    @staticmethod
    def _comment_page(count: int, all_clear_last: bool = False) -> list[dict]:
        rows = [
            {"body": "patrol table row {}".format(n), "created_at": "2026-12-07T08:00:00Z"}
            for n in range(count)
        ]
        if all_clear_last:
            rows[-1] = {
                "body": "## Clean window: pull_request_target startup_failure burst",
                "created_at": "2026-12-08T08:24:00Z",
            }
        return rows

    def _tracker_listing(self) -> dict[str, str]:
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 897,
                        "title": gate.BURST_TRACKER_TITLE,
                        "closed_at": "2026-12-08T13:07:16Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues/897/events?per_page=100&page=1": json.dumps(
                [{"event": "closed", "created_at": "2026-12-08T13:07:16Z"}]
            ),
        }
        return responses

    def test_exactly_full_comment_page_is_refused_not_judged(self):
        # Red-first for #921: with no guard this fixture audits as a
        # VIOLATION on a read that cannot see a page-2 all-clear; the
        # refusal must raise before any verdict is produced.
        responses = self._tracker_listing()
        responses["repos/demo/repo/issues/897/comments?per_page=100"] = json.dumps(
            self._comment_page(100)
        )
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            gate.audit_repository("demo/repo")
        self.assertIn("comment timeline for #897 possibly truncated", str(raised.exception))
        self.assertIn("the page returned exactly 100 comments", str(raised.exception))

    def test_comment_page_just_below_the_cap_audits_normally(self):
        # The boundary: 99 comments with the all-clear among them is a
        # complete read and must audit as OK, not raise.
        responses = self._tracker_listing()
        responses["repos/demo/repo/issues/897/comments?per_page=100"] = json.dumps(
            self._comment_page(99, all_clear_last=True)
        )
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual(len(verdicts), 1)
        self.assertTrue(verdicts[0]["compliant"])


class ClassifyTrackerClosesTests(unittest.TestCase):
    """One verdict per close event on a tracker's history.

    Red-first verified against the closed-only original: with the
    per-close-event classifier removed, every test below fails (the
    pristine code judges one verdict per finally-closed tracker from
    closed_at). Fixtures mirror the real #867 and #906 timelines (the
    timestamps are the contract; comment bodies paraphrased).
    """

    # The #867 shape: two collateral closes, each followed by a reopen,
    # on a tracker that is back to state=open. The listing's closed_at
    # is None (an open issue carries none) - the events history is the
    # only read that carries these closes.
    REOPENED_EVENTS = [
        {"event": "labeled", "created_at": "2026-12-07T01:00:00Z"},
        {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
        {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
        {"event": "closed", "created_at": "2026-12-07T02:57:38Z"},
        {"event": "reopened", "created_at": "2026-12-07T06:06:23Z"},
        {"event": "closed", "created_at": "2026-12-07T06:11:38Z"},
    ]

    NO_ALL_CLEAR_TIMELINE_LOCAL = [
        {"body": "classification comment", "created_at": "2026-12-07T01:46:51Z"},
        {"body": "claim comment", "created_at": "2026-12-07T01:55:12Z"},
    ]

    def test_reopened_tracker_yields_one_verdict_per_close_event(self):
        # The #867 shape: three recorded closes, so three verdicts -
        # the closed-only audit reported only the final one.
        verdicts = gate.classify_tracker_closes(
            self.NO_ALL_CLEAR_TIMELINE_LOCAL, self.REOPENED_EVENTS, "open", None
        )
        self.assertEqual(len(verdicts), 3)
        self.assertEqual(
            [v["closed_at"] for v in verdicts],
            [
                "2026-12-07T02:07:15Z",
                "2026-12-07T02:57:38Z",
                "2026-12-07T06:11:38Z",
            ],
        )

    def test_reopened_tracker_violation_notes_the_reopen(self):
        verdicts = gate.classify_tracker_closes(
            self.NO_ALL_CLEAR_TIMELINE_LOCAL, self.REOPENED_EVENTS, "open", None
        )
        self.assertFalse(all(v["compliant"] for v in verdicts))
        for verdict in verdicts:
            self.assertIn("the tracker was reopened (state: open)", verdict["reason"])

    def test_all_clear_on_timeline_covers_every_close_event(self):
        # The all-clear is present-or-absent on the timeline, not
        # time-ordered against each close: every close of a tracker
        # whose timeline carries the all-clear is compliant.
        timeline = list(self.NO_ALL_CLEAR_TIMELINE_LOCAL) + [
            {"body": ALL_CLEAR_BODY, "created_at": "2026-12-08T08:24:00Z"}
        ]
        verdicts = gate.classify_tracker_closes(
            timeline, self.REOPENED_EVENTS, "open", None
        )
        self.assertEqual(len(verdicts), 3)
        self.assertTrue(all(v["compliant"] for v in verdicts))

    def test_finally_closed_tracker_falls_back_to_closed_at(self):
        # The events endpoint can lag or page oddly: a finally-closed
        # tracker with no readable close events is still judged once,
        # on the listing's closed_at, so the finally-closed verdicts
        # cannot silently disappear.
        verdicts = gate.classify_tracker_closes(
            self.NO_ALL_CLEAR_TIMELINE_LOCAL, [], "closed", "2026-12-07T11:23:15Z"
        )
        self.assertEqual(len(verdicts), 1)
        self.assertEqual(verdicts[0]["closed_at"], "2026-12-07T11:23:15Z")
        self.assertFalse(verdicts[0]["compliant"])

    def test_open_tracker_with_no_close_events_is_not_judged(self):
        verdicts = gate.classify_tracker_closes(
            self.NO_ALL_CLEAR_TIMELINE_LOCAL, [], "open", None
        )
        self.assertEqual(verdicts, [])

    def test_non_close_events_are_not_verdicts(self):
        # Only `closed` events are verdicts; `reopened` is the
        # remediation, and label churn is noise.
        verdicts = gate.classify_tracker_closes(
            self.NO_ALL_CLEAR_TIMELINE_LOCAL,
            [
                {"event": "labeled", "created_at": "2026-12-07T01:00:00Z"},
                {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
            ],
            "open",
            None,
        )
        self.assertEqual(verdicts, [])


class OpenListingWalkTests(AuditRepositoryTests):
    """The open-state listing walk beside the closed one (#932's folded
    console-kb #4131 contract).

    A collateral-closed tracker that a lane reopens returns to
    state=open and vanishes from the closed-only walk, taking its past
    closes with it. The audit must read both states - deduped by
    number, closed walk first - and judge the reopened tracker's past
    closes from its event history.
    """

    def test_reopened_tracker_in_open_listing_is_audited(self):
        # Red-first against the closed-only original: the reopened
        # #906 shape sits ONLY in the open listing (the closed listing
        # does not carry it), with two close events in its history.
        # The pristine audit returns no verdict for it.
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [{"number": 1, "title": "unrelated", "closed_at": "x"}]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 906,
                        "title": gate.BURST_TRACKER_TITLE,
                        "state": "open",
                        "closed_at": None,
                    }
                ]
            ),
            "repos/demo/repo/issues/906/comments?per_page=100": json.dumps([]),
            "repos/demo/repo/issues/906/events?per_page=100&page=1": json.dumps(
                [
                    {"event": "closed", "created_at": "2026-12-08T19:00:43Z"},
                    {"event": "reopened", "created_at": "2026-12-09T04:31:44Z"},
                ]
            ),
        }
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [906])
        self.assertEqual(
            [v["closed_at"] for v in verdicts], ["2026-12-08T19:00:43Z"]
        )
        self.assertFalse(verdicts[0]["compliant"])
        self.assertIn("the tracker was reopened (state: open)", verdicts[0]["reason"])

    def test_tracker_in_both_listings_is_judged_once(self):
        # A close landing between the two reads surfaces the tracker in
        # both listings; the dedupe (closed walk first) keeps one read.
        tracker = {
            "number": 906,
            "title": gate.BURST_TRACKER_TITLE,
            "closed_at": "2026-12-09T15:40:12Z",
            "state": "closed",
        }
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [tracker]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                [dict(tracker, state="open", closed_at=None)]
            ),
            "repos/demo/repo/issues/906/comments?per_page=100": json.dumps([]),
            "repos/demo/repo/issues/906/events?per_page=100&page=1": json.dumps(
                [{"event": "closed", "created_at": "2026-12-09T15:40:13Z"}]
            ),
        }
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [906])
        self.assertEqual(len(verdicts), 1)

    def test_open_listing_still_full_at_its_cap_fails_loudly(self):
        # Truncation polarity holds for the open walk too: an open
        # listing still full at its cap must raise, never read as a
        # complete audit that silently missed a reopened tracker.
        real_cap = gate.OPEN_LISTING_PAGE_CAP
        gate.OPEN_LISTING_PAGE_CAP = 2
        self.addCleanup(setattr, gate, "OPEN_LISTING_PAGE_CAP", real_cap)
        filler = [
            {"number": n, "title": "unrelated open issue"} for n in range(100)
        ]
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps([]),
        }
        for page in range(1, gate.OPEN_LISTING_PAGE_CAP + 1):
            responses[
                "repos/demo/repo/issues?state=open&per_page=100&page={}".format(page)
            ] = json.dumps(filler)
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            gate.audit_repository("demo/repo")
        self.assertIn("open issue listing", str(raised.exception))
        self.assertIn("truncated read", str(raised.exception))


class CloseEventHistoryWalkTests(AuditRepositoryTests):
    """The per-tracker close-event history read (#932's folded contract).

    The events endpoint is the only read that carries a tracker's PAST
    closes; a missed close event is a missed verdict, so the history is
    walked to its end and refuses a read it cannot see the end of - the
    same truncation polarity the listing walk and the comment-page
    guard carry.
    """

    def _closed_tracker_listing(self) -> dict[str, str]:
        return {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 867,
                        "title": gate.BURST_TRACKER_TITLE,
                        "closed_at": "2026-12-07T06:11:38Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues/867/comments?per_page=100": json.dumps([]),
        }

    def test_close_events_beyond_page_one_are_read(self):
        # The walk pages until a short page: page 1 full of label churn
        # (a busy tracker's history), the close events on page 2, page
        # 2 ends short. A page-1-only read misses the closes entirely.
        events_page_one = [
            {"event": "labeled", "created_at": "2026-12-07T0{}:00:00Z".format(n)}
            for n in range(100)
        ]
        responses = self._closed_tracker_listing()
        responses["repos/demo/repo/issues/867/events?per_page=100&page=1"] = (
            json.dumps(events_page_one)
        )
        responses["repos/demo/repo/issues/867/events?per_page=100&page=2"] = (
            json.dumps([{"event": "closed", "created_at": "2026-12-07T06:11:38Z"}])
        )
        self._patch_gh(responses)
        verdicts = gate.audit_repository("demo/repo")
        self.assertEqual([v["closed_at"] for v in verdicts], ["2026-12-07T06:11:38Z"])

    def test_events_history_still_full_at_its_cap_fails_loudly(self):
        # Truncation polarity: an events history still full at
        # EVENTS_PAGE_CAP must raise, never judge the closes it can see
        # while missing ones past the cap. The cap is shrunk to 2 pages
        # for the test so the fixture map stays small.
        real_cap = gate.EVENTS_PAGE_CAP
        gate.EVENTS_PAGE_CAP = 2
        self.addCleanup(setattr, gate, "EVENTS_PAGE_CAP", real_cap)
        filler = [
            {"event": "labeled", "created_at": "2026-12-07T00:00:00Z"}
            for _ in range(100)
        ]
        responses = self._closed_tracker_listing()
        for page in range(1, gate.EVENTS_PAGE_CAP + 1):
            responses[
                "repos/demo/repo/issues/867/events?per_page=100&page={}".format(page)
            ] = json.dumps(filler)
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            gate.audit_repository("demo/repo")
        self.assertIn("close-event history for #867", str(raised.exception))
        self.assertIn("truncated read", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
