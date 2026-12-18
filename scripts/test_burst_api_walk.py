"""Tests for scripts/lib_burst_api_walk.py (GitHub API walking).

The live-walk suites of the original
``scripts/test_check_burst_tracker_closes.py`` (issue #1043's per-concern
test split): the repository audits, the pagination and truncation-polarity
guards, the structured-record emission through the CLI, and every
``_gh_api`` read shape. The only network touchpoint is
``lib_burst_api_walk``'s own ``subprocess.run``; the tests swap it for a
fixture map keyed by API path, so the walks run under coverage with no
network and no real ``gh``. The suites are moved verbatim (module
references re-pointed at ``lib_burst_api_walk``); the pure-classification
and CLI suites live in ``scripts/test_burst_close_rules.py`` and
``scripts/test_check_burst_tracker_closes.py``.
"""
from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import check_burst_tracker_closes as gate
import lib_burst_api_walk as walk

# The owner-ruling and bot-only timeline fixtures live in the rules suite
# (their home concern); this suite imports them rather than copying, the
# same sibling-test-module import pattern
# test_lockstep_nightly_tolerance_invariants established.
from test_burst_close_rules import BOT_ONLY_TIMELINE, OWNER_RULING_TIMELINE

class FakeRun:
    """A completed-process stand-in for subprocess.run (no network)."""

    def __init__(self, stdout: str = "", returncode: int = 0, stderr: str = ""):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


def _patch_subprocess_run(testcase, fake_run) -> None:
    """Swap ``walk.subprocess.run`` for ``fake_run`` for one test.

    Shared by every audit test class (the jscpd ratchet, baseline 0,
    rejects a per-class copy of the same swap-and-cleanup shape).
    """
    real_run = walk.subprocess.run
    walk.subprocess.run = fake_run
    testcase.addCleanup(setattr, walk.subprocess, "run", real_run)


def _patch_responses(testcase, responses: dict[str, str]) -> None:
    """Patch ``subprocess.run`` to serve a path-keyed fixture map.

    The shared shape of the audit tests' read fakes: the API path is
    ``argv[-1]`` (the array reads) and an unknown path fails loudly
    so a drifted URL cannot read as an empty (clean) result.
    """
    def fake_run(argv, **_kwargs):
        path = argv[-1]
        if path not in responses:
            return FakeRun(returncode=1, stderr="unexpected path {}".format(path))
        return FakeRun(stdout=responses[path])

    _patch_subprocess_run(testcase, fake_run)


def _patch_failing_query(testcase) -> None:
    """Patch ``subprocess.run`` to fail every query (the dead read)."""

    def failing_run(argv, **_kwargs):
        return FakeRun(returncode=1, stderr="gh: auth failure")

    _patch_subprocess_run(testcase, failing_run)


def _fixture_two_closed_trackers() -> dict:
    """The 2026-12-07 shape shared by the audit and summary tests.

    Two closed trackers (#890 keyword-closed with a comment but no
    all-clear, #867 closed with none), the open listing empty, and the
    events histories: #890 one close, #867 a close-reopen-close chain
    (the #937 per-close-event shape). Both the verdict-line test and
    the record test read the same repository state so their counts
    stay in agreement by construction (the jscpd ratchet, baseline 0,
    rejects a second inline copy).
    """
    return {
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
            [{"number": 98, "title": "unrelated open issue"}]
        ),
        "repos/demo/repo/issues/890/comments?per_page=100": json.dumps(
            [{"body": "classification", "created_at": "2026-12-07T09:46:51Z"}]
        ),
        "repos/demo/repo/issues/867/comments?per_page=100": json.dumps([]),
        "repos/demo/repo/issues/890/events?per_page=100&page=1": json.dumps(
            [
                {"event": "cross-referenced", "created_at": "2026-12-07T09:00:00Z"},
                {"event": "closed", "created_at": "2026-12-07T11:23:16Z"},
            ]
        ),
        "repos/demo/repo/issues/867/events?per_page=100&page=1": json.dumps(
            [{"event": "closed", "created_at": "2026-12-07T06:11:38Z"}]
        ),
    }


def _fixture_two_closed_trackers_reopened_chain() -> dict:
    """The builder's shape with #867's close-reopen-close chain restored.

    The record test's subject is the count arithmetic across trackers
    AND closes (the #937 shape), so it reads the state where one
    tracker carries several past closes: 2 trackers, 3 closes, 3
    violations. The per-tracker counts stay distinct from the sibling
    verdict test's 2/2/2, so the two tests cannot silently agree on a
    wrong record.
    """
    fixture = _fixture_two_closed_trackers()
    fixture["repos/demo/repo/issues/867/events?per_page=100&page=1"] = (
        json.dumps(
            [
                {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
                {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
                {"event": "closed", "created_at": "2026-12-07T06:11:38Z"},
            ]
        )
    )
    return fixture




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

        real_run = walk.subprocess.run
        walk.subprocess.run = fake_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)

    def test_audit_reports_violations_with_evidence(self):
        # The real 2026-12-07 shape: two closed trackers, neither with
        # an all-clear. The audit must report both as VIOLATION and
        # print the summary line with the violation count.
        self._patch_gh(_fixture_two_closed_trackers())
        verdicts = walk.audit_repository("demo/repo")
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
        self.assertIn("2 tracker(s), 2 close(s), 2 contract violation(s)", out)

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
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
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
                    [{"event": "closed", "created_at": "2026-12-10T09:00:00Z"}]
                ),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertIn("#100", buf.getvalue())
        self.assertIn(": OK", buf.getvalue())
        self.assertIn("1 tracker(s), 1 close(s), 0 contract violation(s)", buf.getvalue())

    def test_audit_with_no_closed_trackers_reports_and_exits_zero(self):
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [{"number": 1, "title": "unrelated", "closed_at": "x"}]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    [{"number": 2, "title": "unrelated open", "closed_at": None}]
                ),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertIn("no Workflow failure", buf.getvalue())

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
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual(verdicts, [])

    def test_dead_query_fails_loudly(self):
        # A failed gh call must raise, never read as a clean result -
        # the same polarity rule the patrol's list-runs mode follows.
        def failing_run(argv, **_kwargs):
            return FakeRun(returncode=1, stderr="gh: auth failure")

        real_run = walk.subprocess.run
        walk.subprocess.run = failing_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)
        with self.assertRaises(RuntimeError):
            walk._gh_api("repos/demo/repo/issues?state=closed&per_page=100&page=1")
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

    def _empty_open_listing(self) -> dict[str, str]:
        return {
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([])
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
        responses = self._empty_open_listing()
        responses.update(
            {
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
        )
        self._patch_gh(responses)
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [890])
        self.assertFalse(verdicts[0]["compliant"])

    def test_full_listing_stops_after_a_short_page(self):
        # A 202-item listing is 3 reads: two full pages plus a 1-item
        # page. A fourth read must never happen (the fixture map would
        # fail it loudly if it did).
        responses = self._empty_open_listing()
        responses.update(
            {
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
        )
        self._patch_gh(responses)
        verdicts = walk.audit_repository("demo/repo")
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
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual(verdicts, [])

    def test_listing_still_full_at_the_page_cap_fails_loudly(self):
        # Truncation polarity: a listing still full at LISTING_PAGE_CAP
        # must raise, never read as a complete (clean) audit - the same
        # rule the patrol's list-runs mode carries (PR #905). The cap is
        # shrunk to 3 pages for the test so the fixture map stays small
        # while the walk itself, the full-page reads, and the raise at
        # the cap all execute exactly as they do at the real cap.
        real_cap = walk.LISTING_PAGE_CAP
        walk.LISTING_PAGE_CAP = 3
        self.addCleanup(setattr, gate, "LISTING_PAGE_CAP", real_cap)
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page={}".format(
                page
            ): json.dumps(self._filler(100))
            for page in range(1, walk.LISTING_PAGE_CAP + 1)
        }
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            walk.audit_repository("demo/repo")
        self.assertIn("truncated read", str(raised.exception))
        self.assertIn("closed", str(raised.exception))

    def test_open_listing_still_full_at_the_page_cap_fails_loudly(self):
        # The same truncation polarity on the open walk (#937): a
        # runaway open listing must fail loudly per state, with the
        # state named in the diagnostic, never read as an exhausted
        # listing (which would drop every reopened tracker at once).
        real_cap = walk.LISTING_PAGE_CAP
        walk.LISTING_PAGE_CAP = 3
        self.addCleanup(setattr, gate, "LISTING_PAGE_CAP", real_cap)
        responses = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps([]),
        }
        responses.update(
            {
                "repos/demo/repo/issues?state=open&per_page=100&page={}".format(
                    page
                ): json.dumps(self._filler(100))
                for page in range(1, walk.LISTING_PAGE_CAP + 1)
            }
        )
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            walk.audit_repository("demo/repo")
        self.assertIn("truncated read", str(raised.exception))
        self.assertIn("open", str(raised.exception))


class OwnerRulingAuditWalkTests(AuditRepositoryTests):
    """The live walk carries the ruling evidence end to end (#906/#945).

    The pure classification is pinned above; these tests pin the wiring
    half: ``audit_repository`` shapes each comment record with its
    ``author_association`` and ``user`` fields (the API returns them on
    every comment; the pristine shaping dropped them), so the owner's
    ruling comment survives into ``classify_close`` and the live
    `--audit` output prints the OK form for an owner-ruled close.
    Red-first: against the pristine shaping the owner-comment fixture
    audited as a VIOLATION.
    """

    def _owner_ruled_tracker(self) -> dict[str, str]:
        # The #906 live shape: the closed listing carries the tracker,
        # its comment timeline carries the owner's "Fixed:" ruling
        # comment, and its event history carries the owner's close.
        return {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 906,
                        "title": gate.BURST_TRACKER_TITLE,
                        "closed_at": "2026-12-09T15:40:13Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues/906/comments?per_page=100": json.dumps(
                OWNER_RULING_TIMELINE
            ),
            "repos/demo/repo/issues/906/events?per_page=100&page=1": json.dumps(
                [{"event": "closed", "created_at": "2026-12-09T15:40:13Z"}]
            ),
        }

    def test_live_walk_reports_an_owner_ruled_close_as_ok(self):
        self._patch_gh(self._owner_ruled_tracker())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("#906 closed 2026-12-09T15:40:13Z: OK", out)
        self.assertIn("owner-ruling close", out)
        self.assertIn("1 tracker(s), 1 close(s), 0 contract violation(s)", out)

    def test_live_walk_still_violates_without_the_association(self):
        # The self-grant guard, end to end: the same timeline with the
        # owner's association stripped (a bot's comment shape) keeps
        # the violation - the wiring passes the field through, it does
        # not invent it.
        responses = self._owner_ruled_tracker()
        responses["repos/demo/repo/issues/906/comments?per_page=100"] = json.dumps(
            BOT_ONLY_TIMELINE
        )
        self._patch_gh(responses)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertIn("#906 closed 2026-12-09T15:40:13Z: VIOLATION", buf.getvalue())
        self.assertIn("1 tracker(s), 1 close(s), 1 contract violation(s)", buf.getvalue())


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
        return {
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
            walk.audit_repository("demo/repo")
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
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual(len(verdicts), 1)
        self.assertTrue(verdicts[0]["compliant"])


class ReopenedTrackerAuditTests(AuditRepositoryTests):
    """The live walk must judge reopened trackers' closes (#937).

    The #937 blind spot, red-first: the pristine walk read only the
    closed listing and judged one verdict per tracker from its
    ``closed_at`` - a collateral-closed tracker that a lane reopens
    returns to ``state=open``, vanishes from that listing, and its past
    closes are never judged at all, while a closed-reopened-closed
    tracker has only its final close judged. These tests pin the
    both-state walk, the events read, the per-close verdicts, and the
    events-walk truncation polarity, mirroring the console-kb #4131
    suite the sibling repos landed.
    """

    @staticmethod
    def _closed_867_listing() -> dict[str, str]:
        # The #867 shape's listing reads: the finally-closed tracker on
        # the closed listing, an empty open listing, and an empty
        # comment timeline. Shared by the per-close, paging and
        # cap-refusal cases below.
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

    def test_reopened_tracker_in_the_open_listing_is_audited(self):
        # The #906 mid-incident shape: collateral-closed 2026-12-08,
        # reopened 2026-12-09, still open. The closed-only walk judged
        # nothing for it; the audit must judge that close.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [{"number": 1, "title": "unrelated", "closed_at": "x"}]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    [
                        {
                            "number": 906,
                            "title": gate.BURST_TRACKER_TITLE,
                            "closed_at": None,
                            "state": "open",
                        }
                    ]
                ),
                "repos/demo/repo/issues/906/comments?per_page=100": json.dumps(
                    [{"body": "patrol table row", "created_at": "2026-12-08T08:00:00Z"}]
                ),
                "repos/demo/repo/issues/906/events?per_page=100&page=1": json.dumps(
                    [
                        {"event": "closed", "created_at": "2026-12-08T19:00:43Z"},
                        {"event": "reopened", "created_at": "2026-12-09T04:31:44Z"},
                    ]
                ),
            }
        )
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [906])
        self.assertFalse(verdicts[0]["compliant"])
        self.assertIn("the tracker was reopened (state: open)", verdicts[0]["reason"])

    def test_closed_reopened_closed_tracker_judges_every_close(self):
        # The #867 shape: closed by keyword, reopened, closed by the
        # relay, reopened, finally closed by hand. The closed-only walk
        # judged only the final close; the audit must judge all three.
        responses = self._closed_867_listing()
        responses["repos/demo/repo/issues/867/events?per_page=100&page=1"] = json.dumps(
            [
                {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
                {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
                {"event": "closed", "created_at": "2026-12-07T02:57:38Z"},
                {"event": "reopened", "created_at": "2026-12-07T06:06:23Z"},
                {"event": "closed", "created_at": "2026-12-07T06:11:38Z"},
            ]
        )
        self._patch_gh(responses)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("#867 closed 2026-12-07T02:07:15Z: VIOLATION", out)
        self.assertIn("#867 closed 2026-12-07T02:57:38Z: VIOLATION", out)
        self.assertIn("#867 closed 2026-12-07T06:11:38Z: VIOLATION", out)
        self.assertIn("1 tracker(s), 3 close(s), 3 contract violation(s)", out)

    def test_tracker_in_both_listings_is_audited_once(self):
        # A close landing between the two listing reads puts a tracker
        # in both walks; dedup by number keeps it audited once, with
        # the closed listing's state (the close landed, so closed is
        # the truth the events read then judges per event).
        tracker = {
            "number": 906,
            "title": gate.BURST_TRACKER_TITLE,
            "closed_at": "2026-12-09T15:40:12Z",
            "state": "closed",
        }
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [tracker]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    [dict(tracker, state="open", closed_at=None)]
                ),
                "repos/demo/repo/issues/906/comments?per_page=100": json.dumps([]),
                "repos/demo/repo/issues/906/events?per_page=100&page=1": json.dumps(
                    [
                        {"event": "closed", "created_at": "2026-12-09T15:40:12Z"},
                        {"event": "reopened", "created_at": "2026-12-09T15:41:00Z"},
                    ]
                ),
            }
        )
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [906])
        self.assertEqual(len(verdicts), 1)

    def test_events_history_walk_pages_to_its_end(self):
        # A tracker whose event history spans two pages: the closed
        # event on page 2 (behind 100 cross-references) must be judged.
        # The pristine per-tracker read never touched the events
        # endpoint at all.
        events_page_one = [
            {"event": "cross-referenced", "created_at": "2026-12-07T0{}:00:00Z".format(n)}
            for n in range(10)
        ] * 10  # 100 events: a full page
        responses = self._closed_867_listing()
        responses["repos/demo/repo/issues/867/events?per_page=100&page=1"] = json.dumps(
            events_page_one
        )
        responses["repos/demo/repo/issues/867/events?per_page=100&page=2"] = json.dumps(
            [{"event": "closed", "created_at": "2026-12-07T06:11:38Z"}]
        )
        self._patch_gh(responses)
        verdicts = walk.audit_repository("demo/repo")
        self.assertEqual([v["closed_at"] for v in verdicts], ["2026-12-07T06:11:38Z"])
        self.assertFalse(verdicts[0]["compliant"])

    def test_events_history_still_full_at_the_cap_fails_loudly(self):
        # Truncation polarity on the events walk: a history still full
        # at EVENTS_PAGE_CAP must raise, never read as a complete
        # history - a missed close event is a missed verdict. The cap
        # is shrunk to 2 pages for the test so the fixture map stays
        # small while the walk and the raise execute as at the real
        # cap.
        real_cap = walk.EVENTS_PAGE_CAP
        walk.EVENTS_PAGE_CAP = 2
        self.addCleanup(setattr, gate, "EVENTS_PAGE_CAP", real_cap)
        filler = [
            {"event": "cross-referenced", "created_at": "2026-12-07T00:00:00Z"}
        ] * 100
        responses = self._closed_867_listing()
        responses["repos/demo/repo/issues/867/events?per_page=100&page=1"] = json.dumps(
            filler
        )
        responses["repos/demo/repo/issues/867/events?per_page=100&page=2"] = json.dumps(
            filler
        )
        self._patch_gh(responses)
        with self.assertRaises(RuntimeError) as raised:
            walk.audit_repository("demo/repo")
        self.assertIn("close-event history for #867 still full", str(raised.exception))
        self.assertIn("refusing to audit a possibly truncated read", str(raised.exception))

    def test_dead_events_query_fails_loudly_not_clean(self):
        # The events read carries the same dead-query polarity as every
        # other read: a failed gh call must raise, never read as an
        # empty history (which the finally-closed fallback would then
        # silently judge from the listing closed_at alone).
        def failing_events_run(argv, **_kwargs):
            if "/events?" in argv[-1]:
                return FakeRun(returncode=1, stderr="gh: auth failure")
            return FakeRun(stdout="[]")

        real_run = walk.subprocess.run
        walk.subprocess.run = failing_events_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)
        with self.assertRaises(RuntimeError) as raised:
            walk._read_close_events("demo/repo", 867)
        self.assertIn("gh api", str(raised.exception))


class AuditSummaryRecordTests(AuditRepositoryTests):
    """The --summary structured record (issue #957).

    Fixtures reuse the AuditRepositoryTests ``_patch_gh`` fixture-map
    pattern (subclassing it rather than copying the block, so the jscpd
    ratchet, baseline 0, stays clean - the same shape the pagination,
    owner-ruling, comment-guard and reopened-tracker suites take), and
    the two-tracker fixture is shared through
    ``_fixture_two_closed_trackers`` with the reopened-chain variant
    below, so the verdict test's counts and the record test's counts
    read the same repository state.

    Red-first verified: with the ``--summary`` handling removed from
    ``run_cli``, every assertion below fails (no ``AUDIT_SUMMARY:`` line
    appears on any path). The record's contract mirrors
    ``PATROL_SUMMARY``'s: a successful read with reported violations is
    ``pass`` (violations are facts, not gate regressions), a failed
    query is ``query_error`` with ``unknown`` counts - never 0 - and
    exit 1, and a clean read with no matching trackers is ``pass`` with
    zero counts.
    """

    def test_summary_flag_emits_record_after_verdict_lines(self):
        # The violations path: the record lands after the per-close
        # lines it summarizes, carries the exact counts (trackers AND
        # closes, the #937 shape), and keeps exit 0 - a violation is a
        # recorded fact the audit succeeded in reading.
        self._patch_gh(_fixture_two_closed_trackers_reopened_chain())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo", "--summary"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn(
            'AUDIT_SUMMARY: {"status":"pass","tracker_count":2,'
            '"close_count":3,"violation_count":3}',
            out,
        )
        # The record lands after the verdict lines and the prose
        # summary line it summarizes, not before them.
        self.assertLess(
            out.index("#890 closed"), out.index("AUDIT_SUMMARY:")
        )
        self.assertLess(
            out.index("contract violation(s)"), out.index("AUDIT_SUMMARY:")
        )

    def test_summary_no_trackers_is_pass_with_zero_counts(self):
        # A successful read with no matching trackers is a clean audit
        # of an empty set: pass with 0s, not an error and not unknowns.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [{"number": 1, "title": "unrelated", "closed_at": "x"}]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo", "--summary"])
        self.assertEqual(code, 0)
        self.assertIn(
            'AUDIT_SUMMARY: {"status":"pass","tracker_count":0,'
            '"close_count":0,"violation_count":0}',
            buf.getvalue(),
        )

    def test_summary_dead_query_is_query_error_with_unknown_counts(self):
        # The polarity rule the patrol's list-runs mode established: a
        # dead query must never read as a clean (or empty) audit. The
        # record's counts are the literal "unknown" strings, the exit
        # stays 1, and the record is emitted even though the audit
        # produced no verdict lines.
        def failing_run(argv, **_kwargs):
            return FakeRun(returncode=1, stderr="gh: auth failure")

        real_run = walk.subprocess.run
        walk.subprocess.run = failing_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo", "--summary"])
        self.assertEqual(code, 1)
        self.assertIn(
            'AUDIT_SUMMARY: {"status":"query_error","tracker_count":"unknown",'
            '"close_count":"unknown","violation_count":"unknown"}',
            buf.getvalue(),
        )

    def test_without_summary_flag_no_record_is_emitted(self):
        # The flag is additive: every existing output contract is
        # byte-identical without it, so the pure/CI discovery path and
        # the workflow's current argv keep their stdout shape.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [
                        {
                            "number": 890,
                            "title": gate.BURST_TRACKER_TITLE,
                            "closed_at": "2026-12-07T11:23:15Z",
                            "state": "closed",
                        }
                    ]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
                "repos/demo/repo/issues/890/comments?per_page=100": json.dumps([]),
                "repos/demo/repo/issues/890/events?per_page=100&page=1": json.dumps(
                    [{"event": "closed", "created_at": "2026-12-07T11:23:16Z"}]
                ),
            }
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit", "demo/repo"])
        self.assertEqual(code, 0)
        self.assertNotIn("AUDIT_SUMMARY:", buf.getvalue())

    def test_record_shape_matches_the_shared_wire_contract(self):
        # The line must be byte-identical to lib_emit_summary.py's
        # format_summary_line for the same fields: consumers grep both
        # languages' markers with one regex, so the record cannot drift
        # from the Python owner's rendering (the parity discipline
        # test_emit_summary_parity.py holds between the bash and Python
        # owners).
        line = gate._emit_audit_summary("pass", 4, 7, 4)
        self.assertEqual(
            line,
            'AUDIT_SUMMARY: {"status":"pass","tracker_count":4,'
            '"close_count":7,"violation_count":4}',
        )
        self.assertTrue(line.startswith("AUDIT_SUMMARY: "))
        self.assertNotIn("unknown", line)

    def test_record_emits_with_scripts_dir_absent_from_sys_path(self):
        # The lazy-import guard's other branch: when the scripts
        # directory is NOT already on sys.path (the standalone-
        # invocation shape: a subprocess running the module directly
        # from a different cwd), the guard inserts it so the
        # lib_emit_summary import resolves. Unittest discovery always
        # has the directory on sys.path, so this test removes it for
        # the duration of one call - the 100% coverage ratchet on this
        # module would otherwise never see the insert branch.
        import importlib
        import lib_emit_summary

        scripts_dir = str(Path(gate.__file__).resolve().parent)
        original_path = list(sys.path)
        # Drop every spelling of the scripts directory (discovery adds
        # an absolute path; a direct run may add a relative one).
        stripped = [p for p in sys.path if Path(p or ".").resolve() != Path(scripts_dir)]
        # Also drop the already-imported module so the lazy import
        # inside the helper runs for real rather than hitting the
        # sys.modules cache from this suite's earlier imports.
        saved_module = sys.modules.pop("lib_emit_summary", None)
        sys.path[:] = stripped
        try:
            line = gate._emit_audit_summary("pass", 1, 1, 0)
        finally:
            sys.path[:] = original_path
            if saved_module is not None:
                sys.modules["lib_emit_summary"] = saved_module
            else:
                sys.modules.pop("lib_emit_summary", None)
        self.assertEqual(
            line,
            'AUDIT_SUMMARY: {"status":"pass","tracker_count":1,'
            '"close_count":1,"violation_count":0}',
        )

    def test_selftest_path_never_emits_a_record(self):
        # The smoke path keeps its stdout contract unchanged: no record
        # leaks into --selftest output regardless of --summary (the
        # flag documents itself as --audit-only).
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--selftest", "--summary"])
        self.assertEqual(code, 0)
        self.assertNotIn("AUDIT_SUMMARY:", buf.getvalue())
        self.assertIn("compliant=False", buf.getvalue())


class PostCloseProbeReadTests(unittest.TestCase):
    """The walk's bounded post-close probe read (issue #1024).

    The tail of the original VerdictReadInstantTests: the three
    read-level tests of ``_post_close_success`` (the bounded
    [close, close + probe minutes] success read), moved with the walk
    concern they exercise.
    """

    def test_post_close_success_reads_the_bounded_window(self):
        # The probe read asks exactly [close, close + probe minutes]
        # with the completion and success filters: the fixture map
        # pins the URL, so an unbounded probe (or a probe without
        # the conclusion filters) asks a path the fake does not
        # serve and the test fails red.
        fixture = {
            "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T08:44:41Z..2026-12-13T09:44:41Z&status=completed&status=success&per_page=1": json.dumps(
                [
                    {
                        "conclusion": "success",
                        "created_at": "2026-12-13T08:44:42Z",
                    }
                ]
            ),
        }
        self._patch_gh(fixture)
        result = walk._post_close_success(
            "demo/repo", "validate-formulae.yml", "2026-12-13T08:44:41+00:00"
        )
        self.assertEqual(result, ("2026-12-13T08:44:42Z", "2026-12-13T08:44:42+00:00"))

    def test_post_close_success_empty_window_reads_none(self):
        # A settled close (no success created in the probe window)
        # reads None - the measured absence, never a crash.
        fixture = {
            "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T08:44:41Z..2026-12-13T09:44:41Z&status=completed&status=success&per_page=1": json.dumps(
                []
            ),
        }
        self._patch_gh(fixture)
        result = walk._post_close_success(
            "demo/repo", "validate-formulae.yml", "2026-12-13T08:44:41+00:00"
        )
        self.assertIsNone(result)

    def test_post_close_success_run_without_created_at_reads_none(self):
        # A probe hit whose run body lacks created_at reads None (no
        # fabricated instant), the same defensive rule the
        # classifier carries.
        fixture = {
            "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T08:44:41Z..2026-12-13T09:44:41Z&status=completed&status=success&per_page=1": json.dumps(
                [{"conclusion": "success"}]
            ),
        }
        self._patch_gh(fixture)
        result = walk._post_close_success(
            "demo/repo", "validate-formulae.yml", "2026-12-13T08:44:41+00:00"
        )
        self.assertIsNone(result)

    def _patch_gh(self, responses: dict[str, str]):
        """Swap subprocess.run for a fixture map (the shared shape)."""

        class _Run:
            def __init__(self, stdout="", returncode=0, stderr=""):
                self.stdout = stdout
                self.returncode = returncode
                self.stderr = stderr

        def fake_run(argv, **_kwargs):
            path = argv[-1]
            if path not in responses:
                return _Run(returncode=1, stderr="unexpected path {}".format(path))
            return _Run(stdout=responses[path])

        real_run = walk.subprocess.run
        walk.subprocess.run = fake_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)


def _fixture_all_titles_one_open_tracker() -> dict:
    """The open-tracker shape both open-tracker tests share.

    The monitor auto-files every tracker open at failure time and the
    runbook says to leave it open until the verifying run confirms
    (``Do not close the auto-filed issue until that passing run is
    confirmed``), so an open ``Workflow failure:`` tracker in the
    listing is the steady state between filing and verification, not
    an edge case: the closed listing is empty, the open listing holds
    one tracker (``closed_at`` absent, as the API serves an open
    issue), and the walk must not resolve workflows or read runs for
    it. One helper holds the shape so the walk-level and CLI-level
    tests cannot drift apart (the duplication ratchet holds the
    repository at a 0-clone baseline).
    """
    return {
        "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps([]),
        "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
            [
                {
                    "number": 999,
                    "title": "Workflow failure: Alert Workflow Canary",
                    "closed_at": None,
                    "state": "open",
                }
            ]
        ),
        "repos/demo/repo/issues/999/events?per_page=100&page=1": json.dumps([]),
        "repos/demo/repo/issues/999/events?per_page=100": json.dumps([]),
        "repos/demo/repo/issues/999/comments?per_page=100": json.dumps([]),
    }


def _fixture_all_titles_two_keyword_closes() -> dict:
    """The 2026-12-12 shape the #993 audit exists to see.

    Two closed non-burst trackers (#983 canary, #985 patrol), the open
    listing empty, and the API reads the live walk makes: the close
    events (actor + the close-second referenced commit), the comment
    timelines (empty), the workflow listing (name -> path), and the
    verifying-run reads (zero successes, the counts).
    """
    return {
        # The issue listings (both states, one page each).
        "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
            [
                {"number": 99, "title": "unrelated issue"},
                {
                    "number": 983,
                    "title": "Workflow failure: Alert Workflow Canary",
                    "closed_at": "2026-12-12T12:40:43Z",
                    "state": "closed",
                },
                {
                    "number": 985,
                    "title": "Workflow failure: Startup Failure Patrol",
                    "closed_at": "2026-12-12T09:49:31Z",
                    "state": "closed",
                },
                # The burst title must be filtered OUT of this listing.
                {
                    "number": 990,
                    "title": gate.BURST_TRACKER_TITLE,
                    "closed_at": "2026-12-12T20:00:00Z",
                    "state": "closed",
                },
            ]
        ),
        "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
            [{"number": 98, "title": "unrelated open issue"}]
        ),
        # Per-tracker reads: close events (the walked read carries
        # &page=1; the referenced-events read the plain page), then
        # the single-page referenced read shares the same fixture
        # body via both URL shapes below.
        "repos/demo/repo/issues/983/events?per_page=100&page=1": json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T12:40:43Z",
                    "actor": {"login": "kubestellar-prow[bot]"},
                    "commit_id": None,
                },
                {
                    "event": "referenced",
                    "created_at": "2026-12-12T12:40:43Z",
                    "commit_id": "46314accaf261956e48494a7f327ca1fe48bd8fb",
                },
            ]
        ),
        "repos/demo/repo/issues/983/events?per_page=100": json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T12:40:43Z",
                    "actor": {"login": "kubestellar-prow[bot]"},
                    "commit_id": None,
                },
                {
                    "event": "referenced",
                    "created_at": "2026-12-12T12:40:43Z",
                    "commit_id": "46314accaf261956e48494a7f327ca1fe48bd8fb",
                },
            ]
        ),
        "repos/demo/repo/issues/985/events?per_page=100&page=1": json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T09:49:31Z",
                    "actor": {"login": "hivecommons-hive[bot]"},
                    "commit_id": "d6f47ef2aebc153c2cda87be759763e114dfad56",
                },
            ]
        ),
        "repos/demo/repo/issues/985/events?per_page=100": json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T09:49:31Z",
                    "actor": {"login": "hivecommons-hive[bot]"},
                    "commit_id": "d6f47ef2aebc153c2cda87be759763e114dfad56",
                },
            ]
        ),
        "repos/demo/repo/issues/983/comments?per_page=100": json.dumps([]),
        "repos/demo/repo/issues/985/comments?per_page=100": json.dumps([]),
        # The workflow listing (one read per tracker).
        "repos/demo/repo/actions/workflows?per_page=100": json.dumps(
            [
                {
                    "name": "Alert Workflow Canary",
                    "path": ".github/workflows/alert-canary.yml",
                },
                {
                    "name": "Startup Failure Patrol",
                    "path": ".github/workflows/startup-failure-patrol.yml",
                },
            ]
        ),
        # The verifying-run reads: the canary has ZERO runs at or
        # after the close; the patrol has 2 runs, none successful.
        "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&status=success&per_page=1": json.dumps(
            []
        ),
        "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&status=success&per_page=1": json.dumps(
            []
        ),
        # The post-close probe reads (issue #1024): both closes are
        # settled for the probe (no success created within the hour
        # after either close), so their verdicts keep the plain
        # wording. A test that wants the outrun shape overrides the
        # probe entry the same way it overrides the verifying read.
        "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..2026-12-12T13:40:43Z&status=completed&status=success&per_page=1": json.dumps(
            []
        ),
        "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..2026-12-12T10:49:31Z&status=completed&status=success&per_page=1": json.dumps(
            []
        ),
    }




class AuditAllTitlesTests(unittest.TestCase):
    """The #993 live walk: the listing filter, the run reads, the CLI."""

    def _patch_gh(self, responses: dict[str, str], counts: dict[str, int] | None = None):
        """Swap subprocess.run for a fixture map over BOTH read shapes.

        The array reads (listings, events, comments, workflows, runs)
        go through ``_gh_api``; the count read goes through its own
        subprocess call with ``--jq .total_count``, so the fake honours
        the ``--jq`` argv shape and returns the count as text.
        """
        counts = counts or {}

        def fake_run(argv, **_kwargs):
            if "--jq" in argv:
                # The count read: path is argv[2], projection argv[-1].
                path = argv[2]
                if path in counts:
                    return FakeRun(stdout=str(counts[path]))
                return FakeRun(
                    returncode=1, stderr="unexpected count path {}".format(path)
                )
            path = argv[-1]
            if path not in responses:
                return FakeRun(returncode=1, stderr="unexpected path {}".format(path))
            return FakeRun(stdout=responses[path])

        real_run = walk.subprocess.run
        walk.subprocess.run = fake_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)

    def test_both_dec12_keyword_closes_reported_as_violations(self):
        # The exact live shape: two keyword closes, zero verifying
        # runs (canary) and two runs none successful (patrol).
        fixture = _fixture_all_titles_two_keyword_closes()
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 2,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [983, 985])
        self.assertFalse(all(v["compliant"] for v in verdicts))
        # The canary's zero-run verdict names the merge commit the
        # referenced event carried; the patrol's names the run count.
        by_number = {v["number"]: v for v in verdicts}
        self.assertIn("46314accaf", by_number[983]["reason"])
        self.assertIn("ZERO runs", by_number[983]["reason"])
        self.assertIn("2 run(s)", by_number[985]["reason"])
        self.assertIn("d6f47ef2ae", by_number[985]["reason"])

    def test_burst_title_is_excluded_from_the_all_titles_walk(self):
        # The fixture carries the burst title in the closed listing;
        # the walk must return exactly the two non-burst trackers
        # (covered by the numbers assertion above, pinned here on its
        # own so the exclusion is not incidental).
        fixture = _fixture_all_titles_two_keyword_closes()
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        trackers = walk.list_failure_trackers("demo/repo")
        self.assertEqual([t["number"] for t in trackers], [983, 985])

    def test_workflow_listing_is_read_once_for_the_whole_walk(self):
        # Issue #1121's cache half: every tracker in the loop resolves
        # its named workflow against the SAME repository's listing, so
        # the walk must fetch that listing once, not once per tracker.
        # The pre-cache walk read it once per closed tracker - 21
        # identical reads for this repository's 21 trackers, ~60s of
        # the patrol step's serial API latency against its 5-minute
        # job timeout - so the pin counts the listing reads the walk
        # actually issues over the two-tracker fixture: more than one
        # is the growth the cache exists to remove. The count is taken
        # through the shared fake, so the pin fails red on the
        # pre-cache walk (two reads) and stays green on the cached
        # walk (one).
        fixture = _fixture_all_titles_two_keyword_closes()
        listing_path = "repos/demo/repo/actions/workflows?per_page=100"
        listing_reads = [0]

        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        # Wrap the installed fake to count listing reads without
        # changing its behaviour: the fake is walk.subprocess.run
        # after _patch_gh, and the wrapper re-dispatches to it.
        installed_fake = walk.subprocess.run
        real_run = walk.subprocess.run

        def counting_run(argv, **kwargs):
            if "--jq" not in argv and argv[-1] == listing_path:
                listing_reads[0] += 1
            return installed_fake(argv, **kwargs)

        walk.subprocess.run = counting_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [983, 985])
        self.assertEqual(
            listing_reads[0],
            1,
            "the all-titles walk read the workflow listing {} times for "
            "two trackers; the listing is repository-wide and must be "
            "read once for the whole walk (issue #1121: the per-tracker "
            "re-read was ~60s of the patrol step's 5-minute timeout)".format(
                listing_reads[0]
            ),
        )

    def test_cli_reports_and_exits_zero_with_summary(self):
        fixture = _fixture_all_titles_two_keyword_closes()
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit-all-titles", "demo/repo", "--summary"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("tracker close audit: #983", out)
        self.assertIn("tracker close audit: #985", out)
        self.assertIn("VIOLATION", out)
        self.assertIn("2 tracker(s), 2 close(s), 2 contract violation(s)", out)
        self.assertIn("AUDIT_SUMMARY:", out)
        # The verdict-line prefix distinguishes the two audits.
        self.assertNotIn("burst-tracker close audit: #983", out)

    def test_deliberate_close_reads_runs_from_the_filing_instant(self):
        # The #995 shape (issue #998): a deliberate close - no commit
        # on the close event - must read its verifying runs from the
        # tracker's FILING instant, not the close instant. The
        # fixture pins the exact URLs the walk requests: the runs
        # reads use created=<filing>..*, so a green run between the
        # filing and the close (where a correct verification lives)
        # is read and the close is compliant. Under the pre-#998
        # bound the same walk asked created=<close>..*, saw nothing,
        # and printed the ZERO-runs VIOLATION.
        fixture = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 995,
                        "title": "Workflow failure: Validate Formulae",
                        "created_at": "2026-12-13T04:14:14Z",
                        "closed_at": "2026-12-13T05:45:55Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues/995/events?per_page=100&page=1": json.dumps(
                [
                    {
                        "event": "closed",
                        "created_at": "2026-12-13T05:45:55Z",
                        "actor": {"login": "hivecommons-hive[bot]"},
                        "commit_id": None,
                    }
                ]
            ),
            "repos/demo/repo/issues/995/events?per_page=100": json.dumps(
                [
                    {
                        "event": "closed",
                        "created_at": "2026-12-13T05:45:55Z",
                        "actor": {"login": "hivecommons-hive[bot]"},
                        "commit_id": None,
                    }
                ]
            ),
            "repos/demo/repo/issues/995/comments?per_page=100": json.dumps([]),
            "repos/demo/repo/actions/workflows?per_page=100": json.dumps(
                [
                    {
                        "name": "Validate Formulae",
                        "path": ".github/workflows/validate-formulae.yml",
                    }
                ]
            ),
            # The verifying-run read FROM THE FILING INSTANT: the
            # green run 05:15:34Z (between filing 04:14Z and close
            # 05:45Z) is the fixture's answer. A walk that asks from
            # the close instant instead finds no fixture entry and
            # the fake refuses the path (returncode 1), so the test
            # fails red on the old bound.
            "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T04:14:14Z..*&status=completed&status=success&per_page=1": json.dumps(
                [
                    {
                        "conclusion": "success",
                        "created_at": "2026-12-13T05:15:34Z",
                    }
                ]
            ),
            # The post-close probe (issue #1024): no success created
            # in the hour after the close (the verifying run was
            # created before it), so the verdict keeps the plain
            # wording.
            "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T05:45:55Z..2026-12-13T06:45:55Z&status=completed&status=success&per_page=1": json.dumps(
                []
            ),
        }
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/validate-formulae.yml/runs?created=2026-12-13T04:14:14Z..*&status=completed&per_page=1": 2,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual([v["number"] for v in verdicts], [995])
        self.assertTrue(verdicts[0]["compliant"])
        self.assertIn("at or after the tracker's filing", verdicts[0]["reason"])

    def test_keyword_close_keeps_reading_runs_from_the_close_instant(self):
        # The #983/#985 catch is exact and stays: a keyword-shaped
        # close with a readable commit reads its runs from the close
        # instant (the same second the merge lands), so a keyword
        # close with zero runs at or after the merge is still a
        # violation. The fixture pins the close-instant URL.
        fixture = _fixture_all_titles_two_keyword_closes()
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        by_number = {v["number"]: v for v in verdicts}
        self.assertFalse(by_number[983]["compliant"])
        self.assertIn("at or after the fix merge 46314accaf", by_number[983]["reason"])

    def test_close_outran_its_run_walk_names_the_distinction(self):
        # The #1001 live shape (issue #1024), through the walk: a
        # keyword close one second ahead of its verifying run. The
        # verifying-runs fixture body carries created_at (the field
        # the live API returns and the one-run read crosses the
        # wire), so the walk's verdict names the created-after-close
        # distinction and the gap - the line a responder reads on
        # the patrol's log, not the pure classifier's return value.
        fixture = _fixture_all_titles_two_keyword_closes()
        # Give the canary tracker the #1001 shape: closed by keyword
        # at 12:40:43Z, its verifying run created one second later.
        fixture[
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&status=success&per_page=1"
        ] = json.dumps(
            [
                {
                    "conclusion": "success",
                    "created_at": "2026-12-12T12:40:44Z",
                }
            ]
        )
        # The probe entry: the same run, created one second after the
        # close, inside the probe window. The URL pins the bounded
        # read (close + the probe minutes), so an unbounded probe
        # asks a path the fake does not serve and fails red.
        fixture[
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..2026-12-12T13:40:43Z&status=completed&status=success&per_page=1"
        ] = json.dumps(
            [
                {
                    "conclusion": "success",
                    "created_at": "2026-12-12T12:40:44Z",
                }
            ]
        )
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 1,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        by_number = {v["number"]: v for v in verdicts}
        self.assertTrue(by_number[983]["compliant"])
        self.assertIn(
            "the run was created 2026-12-12T12:40:44Z, after the close",
            by_number[983]["reason"],
        )
        self.assertIn("outran its verifying run by 0:00:01", by_number[983]["reason"])

    def test_unreadable_close_instant_skips_the_probe(self):
        # The walk's defensive branch: a closed tracker whose
        # closed_at the API does not serve (the fallback sentinel)
        # is judged from its runs alone - the probe is skipped, no
        # fabricated gap. The fixture serves no probe URL at all, so
        # a walk that probed anyway would ask a path the fake does
        # not serve and fail red (the polarity rule the guard tests
        # carry).
        fixture = _fixture_all_titles_two_keyword_closes()
        fixture["repos/demo/repo/issues?state=closed&per_page=100&page=1"] = json.dumps(
            [
                {
                    "number": 983,
                    "title": "Workflow failure: Alert Workflow Canary",
                    "closed_at": None,
                    "state": "closed",
                }
            ]
        )
        # The open-ended verifying read serves the sentinel bound
        # (the walk's fallback for a missing close instant); the
        # count read shares it.
        fixture[
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=1970-01-01T00:00:00Z..*&status=completed&status=success&per_page=1"
        ] = json.dumps([])
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=1970-01-01T00:00:00Z..*&status=completed&per_page=1": 0,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual(len(verdicts), 1)
        # The verdict stands on the open-ended read alone; no probe
        # ran and no distinction was fabricated.
        self.assertFalse(verdicts[0]["compliant"])
        self.assertNotIn("the run was created", verdicts[0]["reason"])

    def test_unresolvable_workflow_is_reported_not_skipped(self):
        # A tracker whose named workflow no longer resolves (renamed
        # or deleted) must be reported as a violation with the gap
        # named - never silently skipped.
        fixture = _fixture_all_titles_two_keyword_closes()
        fixture["repos/demo/repo/issues?state=closed&per_page=100&page=1"] = json.dumps(
            [
                {
                    "number": 700,
                    "title": "Workflow failure: Retired Workflow",
                    "closed_at": "2026-12-10T10:00:00Z",
                    "state": "closed",
                }
            ]
        )
        events_body = json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-10T10:00:00Z",
                    "actor": {"login": "kubestellar-prow[bot]"},
                    "commit_id": None,
                }
            ]
        )
        fixture["repos/demo/repo/issues/700/events?per_page=100&page=1"] = events_body
        fixture["repos/demo/repo/issues/700/events?per_page=100"] = events_body
        fixture["repos/demo/repo/issues/700/comments?per_page=100"] = json.dumps([])
        self._patch_gh(fixture)
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual(len(verdicts), 1)
        self.assertFalse(verdicts[0]["compliant"])
        self.assertIn("no longer resolves", verdicts[0]["reason"])

    def test_open_tracker_is_compliant_without_workflow_reads(self):
        # An open tracker has no close to judge; the walk must not
        # resolve workflows or read runs for it.
        self._patch_gh(_fixture_all_titles_one_open_tracker())
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual(len(verdicts), 1)
        self.assertTrue(verdicts[0]["compliant"])

    def test_cli_prints_open_tracker_verdict_line_without_crashing(self):
        # The CLI's verdict line formats {closed_at} unconditionally,
        # so an open tracker's verdict - whose listing carries no
        # close instant - must still print. The walk-level test above
        # calls audit_failure_tracker_closes directly and never
        # reaches the print loop, which is exactly the gap that let
        # a KeyError: 'closed_at' crash pass the suite: the monitor
        # leaves every tracker open until its verifying run is
        # confirmed, so the first future tracker awaiting that run
        # would have crashed the wired step with a traceback instead
        # of a verdict. Drive run_cli so the loop is on the path.
        self._patch_gh(_fixture_all_titles_one_open_tracker())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit-all-titles", "demo/repo", "--summary"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("tracker close audit: #999", out)
        self.assertIn("open: no close to judge", out)
        self.assertIn("1 tracker(s), 1 close(s), 0 contract violation(s)", out)
        self.assertIn("AUDIT_SUMMARY:", out)

    def test_dead_query_fails_loudly(self):
        _patch_failing_query(self)
        buf = io.StringIO()
        import contextlib

        with redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()) as err:
            code = gate.run_cli(["--audit-all-titles", "demo/repo"])
        self.assertEqual(code, 1)
        self.assertIn("query failed", err.getvalue())

    def test_reads_filter_out_unconcluded_runs(self):
        # Issue #1015: both run reads carry status=completed beside
        # their existing filters, so an in-flight run - the patrol's
        # own execution carrying this audit - is never counted as a
        # failed verification. The fixture map pins the exact URLs
        # the walk requests: any read without the completion filter
        # asks a URL the fake does not serve and the walk dies red,
        # so the filter cannot be dropped from either read quietly.
        fixture = _fixture_all_titles_two_keyword_closes()
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        by_number = {v["number"]: v for v in verdicts}
        # Both reads honour the filter: the verdicts stand on the
        # completed-window facts alone (zero completed successes).
        self.assertFalse(by_number[983]["compliant"])
        self.assertIn("ZERO runs", by_number[983]["reason"])
        self.assertFalse(by_number[985]["compliant"])

    def test_window_holding_only_an_inflight_run_stays_a_violation(self):
        # The one-sided polarity (issue #1015): a window whose only
        # run is the in-flight one - the live 2026-12-13 shape, where
        # the patrol judged #985 from inside its own run 49086796294
        # - must NOT read as compliance (the exclusion can only
        # remove false failures, never create a false pass). With the
        # completion filter the completed-window count is zero, so
        # the verdict falls to the ZERO-runs branch and stays a
        # violation until a run actually concludes.
        fixture = _fixture_all_titles_two_keyword_closes()
        # The patrol tracker's named workflow read returns nothing
        # completed in the window (the in-flight run is invisible to
        # both reads by construction: it has no conclusion).
        self._patch_gh(
            fixture,
            counts={
                "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&per_page=1": 0,
                "repos/demo/repo/actions/workflows/startup-failure-patrol.yml/runs?created=2026-12-12T09:49:31Z..*&status=completed&per_page=1": 0,
            },
        )
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        by_number = {v["number"]: v for v in verdicts}
        self.assertFalse(by_number[985]["compliant"])
        self.assertIn("ZERO runs", by_number[985]["reason"])
        # And the reason must not claim runs it cannot see concluded:
        # the count read returned zero, so the "N run(s) ... none
        # concluded success" line is not the verdict here.
        self.assertNotIn("none concluded success", by_number[985]["reason"])

    def test_workflow_listing_full_page_is_refused(self):
        # The truncation-polarity rule: a workflow listing that comes
        # back exactly full may hold the named workflow past page 1,
        # so the read is refused rather than judged.
        fixture = _fixture_all_titles_two_keyword_closes()
        fixture["repos/demo/repo/actions/workflows?per_page=100"] = json.dumps(
            [
                {"name": "workflow-{}".format(i), "path": ".github/workflows/w{}.yml".format(i)}
                for i in range(walk.WORKFLOW_LISTING_PAGE_SIZE)
            ]
        )
        self._patch_gh(fixture)
        with self.assertRaises(RuntimeError):
            walk.audit_failure_tracker_closes("demo/repo")


class GhApiUnwrapTests(unittest.TestCase):
    """``_gh_api`` unwraps the Actions endpoints' object envelopes.

    The Actions APIs wrap their arrays (``{"total_count": n,
    "workflows": [...]}``, ``{"total_count": n, "workflow_runs":
    [...]}``) while the issues/events endpoints return the bare
    array; the #993 reads hit both shapes, so the shared reader
    normalizes them (a bare scalar payload reads as no items).
    """

    def _patch(self, payload_text: str):
        def fake_run(argv, **_kwargs):
            return FakeRun(stdout=payload_text)

        _patch_subprocess_run(self, fake_run)

    def test_workflows_envelope_is_unwrapped(self):
        self._patch(
            json.dumps(
                {
                    "total_count": 1,
                    "workflows": [{"name": "Alert Workflow Canary"}],
                }
            )
        )
        self.assertEqual(
            walk._gh_api("repos/demo/repo/actions/workflows?per_page=100"),
            [{"name": "Alert Workflow Canary"}],
        )

    def test_workflow_runs_envelope_is_unwrapped(self):
        self._patch(
            json.dumps(
                {
                    "total_count": 2,
                    "workflow_runs": [{"id": 1}, {"id": 2}],
                }
            )
        )
        self.assertEqual(
            walk._gh_api("repos/demo/repo/actions/workflows/w/runs?per_page=1"),
            [{"id": 1}, {"id": 2}],
        )

    def test_bare_array_passes_through(self):
        self._patch(json.dumps([{"event": "closed"}]))
        self.assertEqual(
            walk._gh_api("repos/demo/repo/issues/1/events?per_page=100"),
            [{"event": "closed"}],
        )

    def test_scalar_payload_reads_as_no_items(self):
        # A JSON number/boolean payload is neither envelope nor
        # array; the reader returns no items rather than raising.
        self._patch("3")
        self.assertEqual(walk._gh_api("repos/demo/repo/whatever"), [])

    def test_dict_without_envelope_keys_reads_as_no_items(self):
        # A JSON object carrying neither "workflows" nor
        # "workflow_runs" is not an Actions envelope; the reader
        # returns no items rather than handing the caller a dict.
        self._patch(json.dumps({"message": "Not Found"}))
        self.assertEqual(walk._gh_api("repos/demo/repo/whatever"), [])


class ListFailureTrackersTests(unittest.TestCase):
    """The #993 listing walk's own shapes."""

    def _patch_gh(self, responses: dict[str, str]):
        _patch_responses(self, responses)

    def test_tracker_in_both_listings_is_listed_once(self):
        # A close landing between the two listing reads puts a
        # tracker in both states; dedup keeps it audited once (the
        # same discipline the burst listing carries).
        tracker = {
            "number": 983,
            "title": "Workflow failure: Alert Workflow Canary",
            "closed_at": "2026-12-12T12:40:43Z",
            "state": "closed",
        }
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [tracker]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps(
                    [dict(tracker, state="open")]
                ),
            }
        )
        trackers = walk.list_failure_trackers("demo/repo")
        self.assertEqual([t["number"] for t in trackers], [983])

    def test_title_without_the_prefix_is_not_listed(self):
        # A bare prefix carries no workflow name; the listing's
        # startswith match would admit it, so the walk's caller
        # (workflow_name_from_title returning None) is the second
        # half of the filter. The LISTING admits the bare prefix
        # (title.startswith matches); the walk's own guard handles
        # it, pinned by the bare-prefix resolver test.
        self._patch_gh(
            {
                "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                    [{"number": 1, "title": "unrelated", "closed_at": "x"}]
                ),
                "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            }
        )
        self.assertEqual(walk.list_failure_trackers("demo/repo"), [])


class ResolveWorkflowFileTests(unittest.TestCase):
    """The workflow-name resolution's own shapes."""

    def _patch_gh(self, payload):
        def fake_run(argv, **_kwargs):
            return FakeRun(stdout=json.dumps(payload))

        real_run = walk.subprocess.run
        walk.subprocess.run = fake_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)

    def test_path_without_directory_reads_as_the_file(self):
        # The dynamic entries (Copilot, Dependabot) carry bare paths
        # like "dynamic/agents/copilot-pull-request-reviewer" - with a
        # directory - but a workflow entry with no "/" at all must
        # resolve to itself, not None.
        self._patch_gh({"total_count": 1, "workflows": [{"name": "W", "path": "w.yml"}]})
        self.assertEqual(walk._resolve_workflow_file("demo/repo", "W"), "w.yml")

    def test_empty_path_resolves_to_none(self):
        self._patch_gh({"total_count": 1, "workflows": [{"name": "W", "path": ""}]})
        self.assertIsNone(walk._resolve_workflow_file("demo/repo", "W"))

    def test_unknown_name_resolves_to_none(self):
        self._patch_gh(
            {"total_count": 1, "workflows": [{"name": "Other", "path": ".github/workflows/o.yml"}]}
        )
        self.assertIsNone(walk._resolve_workflow_file("demo/repo", "W"))


class RunsAtOrAfterCountTests(unittest.TestCase):
    """The count read's failure shapes (the --jq projection path)."""

    def _patch(self, stdout: str = "", returncode: int = 0):
        def fake_run(argv, **_kwargs):
            return FakeRun(stdout=stdout, returncode=returncode)

        real_run = walk.subprocess.run
        walk.subprocess.run = fake_run
        self.addCleanup(setattr, walk.subprocess, "run", real_run)

    def test_numeric_count_is_returned(self):
        self._patch(stdout="7")
        self.assertEqual(
            walk._runs_at_or_after_count("demo/repo", "w.yml", "2026-12-12T00:00:00Z"),
            7,
        )

    def test_failed_query_raises(self):
        self._patch(returncode=1)
        with self.assertRaises(RuntimeError):
            walk._runs_at_or_after_count("demo/repo", "w.yml", "2026-12-12T00:00:00Z")

    def test_empty_output_raises(self):
        self._patch(stdout="   ")
        with self.assertRaises(RuntimeError):
            walk._runs_at_or_after_count("demo/repo", "w.yml", "2026-12-12T00:00:00Z")

    def test_non_numeric_output_raises(self):
        self._patch(stdout="not-a-number")
        with self.assertRaises(RuntimeError):
            walk._runs_at_or_after_count("demo/repo", "w.yml", "2026-12-12T00:00:00Z")


class AuditAllTitlesGuardTests(unittest.TestCase):
    """The all-titles walk's page guards and defensive shapes."""

    def _patch_gh(self, responses: dict[str, str]):
        """The responses fake plus a zero count for every count read.

        The guard tests never assert on the run count, so the count
        read (its own subprocess shape, ``--jq .total_count``) is
        served a constant rather than a per-fixture entry.
        """
        def fake_run(argv, **_kwargs):
            if "--jq" in argv:
                return FakeRun(stdout="0")
            path = argv[-1]
            if path not in responses:
                return FakeRun(returncode=1, stderr="unexpected path {}".format(path))
            return FakeRun(stdout=responses[path])

        _patch_subprocess_run(self, fake_run)

    def _base_fixture(self) -> dict:
        return {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 983,
                        "title": "Workflow failure: Alert Workflow Canary",
                        "closed_at": "2026-12-12T12:40:43Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues/983/events?per_page=100&page=1": json.dumps(
                [
                    {
                        "event": "closed",
                        "created_at": "2026-12-12T12:40:43Z",
                        "actor": {"login": "kubestellar-prow[bot]"},
                        "commit_id": None,
                    }
                ]
            ),
            "repos/demo/repo/issues/983/comments?per_page=100": json.dumps([]),
            "repos/demo/repo/actions/workflows?per_page=100": json.dumps(
                {
                    "total_count": 1,
                    "workflows": [
                        {
                            "name": "Alert Workflow Canary",
                            "path": ".github/workflows/alert-canary.yml",
                        }
                    ],
                }
            ),
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&status=success&per_page=1": json.dumps(
                {"total_count": 0, "workflow_runs": []}
            ),
        }

    def test_full_events_page_is_refused(self):
        # The close event carries no commit, so the walk reads the
        # referenced events; a page exactly full may hold the commit
        # past page 1 and is refused rather than judged.
        fixture = self._base_fixture()
        fixture["repos/demo/repo/issues/983/events?per_page=100"] = json.dumps(
            [{"event": "referenced", "created_at": "2026-12-12T12:40:4{}Z".format(i)}
             for i in range(walk.EVENTS_PAGE_SIZE)]
        )
        self._patch_gh(fixture)
        with self.assertRaises(RuntimeError):
            walk.audit_failure_tracker_closes("demo/repo")

    def test_full_comments_page_is_refused(self):
        # The owner-ruling escape hatch reads the timeline; a page
        # exactly full may hold the ruling past page 1 and is refused
        # rather than judged.
        fixture = self._base_fixture()
        fixture["repos/demo/repo/issues/983/events?per_page=100"] = json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T12:40:43Z",
                    "actor": {"login": "kubestellar-prow[bot]"},
                    "commit_id": "46314accaf261956e48494a7f327ca1fe48bd8fb",
                }
            ]
        )
        fixture["repos/demo/repo/issues/983/comments?per_page=100"] = json.dumps(
            [{"body": "comment {}".format(i)} for i in range(walk.COMMENTS_PAGE_SIZE)]
        )
        self._patch_gh(fixture)
        with self.assertRaises(RuntimeError):
            walk.audit_failure_tracker_closes("demo/repo")

    def test_verified_close_prints_the_ok_line_without_summary(self):
        # The OK verdict line and the without-summary path: a run of
        # the workflow concluded success at or after the fix, printed
        # with the tracker-close prefix and no record.
        fixture = self._base_fixture()
        fixture["repos/demo/repo/issues/983/events?per_page=100&page=1"] = json.dumps(
            [
                {
                    "event": "closed",
                    "created_at": "2026-12-12T12:40:43Z",
                    "actor": {"login": "kubestellar-prow[bot]"},
                    "commit_id": "46314accaf261956e48494a7f327ca1fe48bd8fb",
                }
            ]
        )
        fixture[
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..*&status=completed&status=success&per_page=1"
        ] = json.dumps(
            {
                "total_count": 1,
                "workflow_runs": [
                    {"conclusion": "success", "created_at": "2026-12-13T06:31:00Z"}
                ],
            }
        )
        # The post-close probe (issue #1024): the success was created
        # outside the probe window (2026-12-13, the day after), so
        # the probe reads empty and the OK line keeps its plain
        # wording - the under-reporting direction.
        fixture[
            "repos/demo/repo/actions/workflows/alert-canary.yml/runs?created=2026-12-12T12:40:43Z..2026-12-12T13:40:43Z&status=completed&status=success&per_page=1"
        ] = json.dumps([])
        self._patch_gh(fixture)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit-all-titles", "demo/repo"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("tracker close audit: #983", out)
        self.assertIn(": OK", out)
        self.assertIn("1 tracker(s), 1 close(s), 0 contract violation(s)", out)
        self.assertNotIn("AUDIT_SUMMARY:", out)

    def test_no_trackers_reports_and_exits_zero_with_summary(self):
        # The empty-set branch: no Workflow failure: issues at all,
        # with the record emitted for the green read.
        fixture = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
        }
        self._patch_gh(fixture)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit-all-titles", "demo/repo", "--summary"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("no Workflow failure: ", out)
        self.assertIn("AUDIT_SUMMARY:", out)

    def test_no_trackers_without_summary_prints_no_record(self):
        # The same empty-set branch without --summary: the report
        # line alone, no record (the flag is additive).
        fixture = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps([]),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
        }
        self._patch_gh(fixture)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gate.run_cli(["--audit-all-titles", "demo/repo"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("no Workflow failure: ", out)
        self.assertNotIn("AUDIT_SUMMARY:", out)

    def test_dead_query_emits_query_error_record_and_exits_one(self):
        # The query_error path with --summary: the record is emitted
        # before the exit-status decision, counts "unknown".
        _patch_failing_query(self)
        buf = io.StringIO()
        import contextlib

        with redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()) as err:
            code = gate.run_cli(["--audit-all-titles", "demo/repo", "--summary"])
        self.assertEqual(code, 1)
        self.assertIn("query failed", err.getvalue())
        self.assertIn("AUDIT_SUMMARY:", buf.getvalue())

    def test_workflow_name_from_title_none_is_defensively_skipped(self):
        # The walk's defensive continue: a tracker whose title
        # resolves to no workflow name is skipped rather than
        # crashing the audit. The listing's startswith filter admits
        # a bare "Workflow failure: " title, and the resolver returns
        # None for it - so the walk's own guard is what keeps the
        # audit alive on that shape. Drive it through the walk with
        # a bare-prefix tracker in the listing.
        fixture = {
            "repos/demo/repo/issues?state=closed&per_page=100&page=1": json.dumps(
                [
                    {
                        "number": 2,
                        "title": "Workflow failure: ",
                        "closed_at": "2026-12-12T12:00:00Z",
                        "state": "closed",
                    }
                ]
            ),
            "repos/demo/repo/issues?state=open&per_page=100&page=1": json.dumps([]),
        }
        self._patch_gh(fixture)
        verdicts = walk.audit_failure_tracker_closes("demo/repo")
        self.assertEqual(verdicts, [])
        self.assertIsNone(walk.workflow_name_from_title("not a tracker title"))


