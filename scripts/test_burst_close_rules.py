"""Tests for scripts/lib_burst_close_rules.py (close classification).

The pure-classification suites of the original
``scripts/test_check_burst_tracker_closes.py`` (issue #1043's per-concern
test split): the burst close rule, the owner-ruling escape hatch, the
per-close-event shape, the non-burst verifying-run rule and its window
bounds, and the instant/gap rendering helpers. No network, no
``subprocess`` - the fixtures supply the timelines, event histories and
run reads as plain data, exactly the shape the entry script's ``pure``
mode documents. The suites are moved verbatim (module references
re-pointed at ``lib_burst_close_rules``); the walk and CLI suites live
in ``scripts/test_burst_api_walk.py`` and
``scripts/test_check_burst_tracker_closes.py``.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import lib_burst_close_rules as rules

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

# The #906/#945 shape: the repository owner left a ruling comment on
# the tracker's timeline (the API's author_association field carries
# "OWNER" for the owner; #906's evidence was the owner's 15:40:09Z
# "Fixed:" comment, #945's the 14:34:59Z closing comment one second
# before the close). The shapes the audit's fixtures read.
def _owner_comment(body: str, created_at: str, login: str = "clubanderson") -> dict:
    return {
        "body": body,
        "created_at": created_at,
        "author_association": "OWNER",
        "user": {"login": login, "type": "User"},
    }


OWNER_RULING_TIMELINE = [
    {
        "body": "Verification pass on the fourth firing ...",
        "created_at": "2026-12-09T09:22:15Z",
        "author_association": "CONTRIBUTOR",
        "user": {"login": "hivecommons-hive[bot]", "type": "Bot"},
    },
    _owner_comment(
        "## Fixed: repository Actions policy now allows "
        "`pull_request_target` for these workflows\n",
        "2026-12-09T15:40:09Z",
    ),
]

# The bot-only timeline: every comment authored by a bot or outside
# contributor (association CONTRIBUTOR/NONE) - the shape every
# premature close in the class took, and the guard that an agent lane
# cannot self-grant the ruling.
BOT_ONLY_TIMELINE = [
    {
        "body": "Hive agent scanner-2 started work on this issue...",
        "created_at": "2026-12-08T09:58:19Z",
        "author_association": "CONTRIBUTOR",
        "user": {"login": "hivecommons-hive[bot]", "type": "Bot"},
    },
    {
        "body": "github-actions patrol table row",
        "created_at": "2026-12-09T08:25:51Z",
        "author_association": "NONE",
        "user": {"login": "github-actions[bot]", "type": "Bot"},
    },
]




class ClassifyCloseTests(unittest.TestCase):
    def test_close_without_all_clear_is_a_violation(self):
        # The #890 instance: closed by a keyword, no all-clear on the
        # timeline. The contract says the all-clear is the evidence; its
        # absence is the violation, whatever closed the issue.
        verdict = rules.classify_close(NO_ALL_CLEAR_TIMELINE, "2026-12-07T11:23:15Z")
        self.assertFalse(verdict["compliant"])
        self.assertIn("no clean-window all-clear", verdict["reason"])

    def test_close_with_all_clear_is_compliant(self):
        verdict = rules.classify_close(ALL_CLEAR_TIMELINE, "2026-12-09T09:00:00Z")
        self.assertTrue(verdict["compliant"])
        self.assertIn("all-clear present", verdict["reason"])

    def test_open_issue_is_not_judged(self):
        # An open tracker has no close to judge; the audit must not
        # count it either way.
        verdict = rules.classify_close(NO_ALL_CLEAR_TIMELINE, None, state="open")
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
        verdict = rules.classify_close(prose_timeline, "2026-12-07T06:11:38Z")
        self.assertFalse(verdict["compliant"])

    def test_all_clear_heading_after_leading_whitespace_still_counts(self):
        # A body whose heading is preceded by a blank line (a re-render
        # or a quote) still counts; only leading non-heading text would
        # not (covered by the prose test above).
        timeline = [{"body": "\n\n" + ALL_CLEAR_BODY, "created_at": "2026-12-09T08:24:00Z"}]
        verdict = rules.classify_close(timeline, "2026-12-09T09:00:00Z")
        self.assertTrue(verdict["compliant"])

    def test_unknown_close_time_still_reports_a_violation(self):
        # A close with no timestamp (a stripped API record) is still a
        # close without evidence; the reason must name that, not crash.
        verdict = rules.classify_close(NO_ALL_CLEAR_TIMELINE, None, state="closed")
        self.assertFalse(verdict["compliant"])
        self.assertIn("unknown time", verdict["reason"])

    def test_empty_comment_list_is_a_violation_when_closed(self):
        # A tracker closed with zero comments has no all-clear either;
        # the earliest closes in the class looked exactly like this.
        verdict = rules.classify_close([], "2026-12-07T02:07:14Z")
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
            'TITLE="{}"'.format(rules.BURST_TRACKER_TITLE),
            patrol_workflow.read_text(encoding="utf-8"),
            "the patrol workflow no longer files under the title this "
            "gate audits; the audit and the filing key must move together",
        )


class OwnerRulingCloseTests(unittest.TestCase):
    """The #906/#945 contract: an owner-ruling close reads as compliant.

    The runbook's dated records rule two closes in the tracker line as
    deliberate, evidence-backed non-standard closes whose audit
    VIOLATION lines are "expected" (#906's root-cause close on
    2026-12-09T15:40:13Z, #945's detector-replay close on
    2026-12-10T14:35:01Z), both taken by the repository owner with a
    ruling comment on the tracker's own timeline as the evidence.
    Requiring a runbook reader to reinterpret those VIOLATION lines by
    hand is the gap this closes: the audit reads the ruling from the
    evidence itself (the API's author_association field on the comment
    read it already performs) and reports the close as compliant with
    the ruling named. Red-first: against the pristine script every
    assertion below failed (a violation was returned for the owner
    timeline).
    """

    def test_owner_ruling_close_is_compliant(self):
        # The #906 shape: the owner's "Fixed:" comment is on the
        # timeline, the close is deliberate and evidence-backed, and the
        # audit must say OK with the ruling named - not VIOLATION.
        verdict = rules.classify_close(OWNER_RULING_TIMELINE, "2026-12-09T15:40:13Z")
        self.assertTrue(verdict["compliant"])
        self.assertIn("owner-ruling close", verdict["reason"])
        self.assertIn("clubanderson", verdict["reason"])
        self.assertIn("2026-12-09T15:40:09Z", verdict["reason"])

    def test_bot_only_timeline_cannot_self_grant_the_ruling(self):
        # The self-grant guard: bot and outside-contributor comments
        # (the shape every premature close in the class took, and the
        # agents that comment on these trackers daily) never carry the
        # ruling association, so their closes stay violations.
        verdict = rules.classify_close(BOT_ONLY_TIMELINE, "2026-12-07T11:23:16Z")
        self.assertFalse(verdict["compliant"])
        self.assertIn("no clean-window all-clear", verdict["reason"])

    def test_all_clear_still_wins_without_an_owner_comment(self):
        # Precedence unchanged: the patrol's all-clear heading is the
        # primary evidence; the ruling recognition only adds a second
        # compliant shape, it does not replace the first.
        timeline = list(OWNER_RULING_TIMELINE) + [
            {"body": ALL_CLEAR_BODY, "created_at": "2026-12-10T08:24:00Z"}
        ]
        verdict = rules.classify_close(timeline, "2026-12-10T09:00:00Z")
        self.assertTrue(verdict["compliant"])
        self.assertIn("clean-window all-clear", verdict["reason"])

    def test_select_ruling_evidence_finds_the_owner_comment(self):
        # The pure half: the first OWNER/MEMBER comment is returned
        # with its author and timestamp, and a timeline without one
        # returns None (a bot-only timeline is not owner-ruled).
        found = rules.select_ruling_evidence(OWNER_RULING_TIMELINE)
        self.assertEqual(found, ("clubanderson", "2026-12-09T15:40:09Z"))
        self.assertIsNone(rules.select_ruling_evidence(BOT_ONLY_TIMELINE))
        self.assertIsNone(rules.select_ruling_evidence([]))

    def test_member_association_counts_as_owner_ruling(self):
        # MEMBER is accepted beside OWNER (an org maintainer's ruling
        # comment is the same evidence shape); FIRST_TIME_CONTRIBUTOR
        # and NONE are not.
        timeline = [
            {
                "body": "ruling from an org member",
                "created_at": "2026-12-11T10:00:00Z",
                "author_association": "MEMBER",
                "user": {"login": "maintainer", "type": "User"},
            }
        ]
        verdict = rules.classify_close(timeline, "2026-12-11T10:05:00Z")
        self.assertTrue(verdict["compliant"])
        self.assertIn("owner-ruling close", verdict["reason"])

    def test_ruling_applies_to_every_close_on_a_reopened_tracker(self):
        # The per-close-event interaction: the ruling evidence is read
        # from the shared timeline every close is judged against, so
        # #906's collateral Dec-8 close (pre-reopen, by the bot) also
        # reads as owner-ruled - the ruling's record names it on each
        # verdict rather than silently flipping one line.
        verdicts = rules.classify_tracker_closes(
            OWNER_RULING_TIMELINE,
            [
                {"event": "closed", "created_at": "2026-12-08T19:00:43Z"},
                {"event": "reopened", "created_at": "2026-12-09T04:31:44Z"},
                {"event": "closed", "created_at": "2026-12-09T15:40:13Z"},
            ],
            "closed",
            "2026-12-09T15:40:13Z",
        )
        self.assertEqual(len(verdicts), 2)
        self.assertTrue(all(v["compliant"] for v in verdicts))
        for verdict in verdicts:
            self.assertIn("owner-ruling close", verdict["reason"])
            self.assertIn("ruling applies to every close", verdict["reason"])


class ClassifyTrackerClosesTests(unittest.TestCase):
    """The per-close-event contract (#937, the console-kb #4131 port).

    ``classify_tracker_closes`` judges one verdict per ``closed`` event
    on a tracker's event history, so a collateral close that a lane
    later reopens keeps its violation instead of vanishing from the
    audit's read when the tracker returns to ``state=open``. Red-first:
    against the pristine script this class did not exist, and the live
    audit judged one verdict per finally-closed tracker from the
    listing's ``closed_at`` only.
    """

    # The #867 shape scaled to the live tap: three closes, two
    # followed by reopens, the tracker finally closed.
    REOPENED_HISTORY = [
        {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
        {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
        {"event": "closed", "created_at": "2026-12-07T02:57:38Z"},
        {"event": "reopened", "created_at": "2026-12-07T06:06:23Z"},
        {"event": "closed", "created_at": "2026-12-07T06:11:38Z"},
    ]

    def test_one_verdict_per_close_event(self):
        # Three closed events on the history: three verdicts, in event
        # order, each carrying its own close timestamp.
        verdicts = rules.classify_tracker_closes(
            NO_ALL_CLEAR_TIMELINE, self.REOPENED_HISTORY, "closed", "2026-12-07T06:11:38Z"
        )
        self.assertEqual(
            [v["closed_at"] for v in verdicts],
            ["2026-12-07T02:07:15Z", "2026-12-07T02:57:38Z", "2026-12-07T06:11:38Z"],
        )
        self.assertEqual(len(verdicts), 3)
        self.assertFalse(any(v["compliant"] for v in verdicts))

    def test_reopened_tracker_keeps_its_past_closes(self):
        # The #937 blind spot: a collateral-closed tracker that a lane
        # reopens returns to state=open and vanishes from a closed-only
        # listing walk. The events read must keep judging its closes.
        verdicts = rules.classify_tracker_closes(
            NO_ALL_CLEAR_TIMELINE,
            [
                {"event": "closed", "created_at": "2026-12-08T19:00:43Z"},
                {"event": "reopened", "created_at": "2026-12-09T04:31:44Z"},
            ],
            "open",
            None,
        )
        self.assertEqual(len(verdicts), 1)
        self.assertFalse(verdicts[0]["compliant"])
        self.assertIn("the tracker was reopened (state: open)", verdicts[0]["reason"])

    def test_compliant_close_on_a_reopened_tracker_notes_nothing(self):
        # An all-clear on the timeline satisfies every close judged
        # against it (the timeline is shared); the reopen note is for
        # violations only, so a compliant verdict reads as such.
        verdicts = rules.classify_tracker_closes(
            ALL_CLEAR_TIMELINE,
            [{"event": "closed", "created_at": "2026-12-08T19:00:43Z"}],
            "open",
            None,
        )
        self.assertEqual(len(verdicts), 1)
        self.assertTrue(verdicts[0]["compliant"])
        self.assertNotIn("reopened", verdicts[0]["reason"])

    def test_finally_closed_fallback_judges_the_listing_closed_at(self):
        # No close events readable from the events endpoint: a
        # finally-closed tracker falls back to the listing's closed_at
        # (the audit keeps a verdict even on a history the endpoint
        # cannot serve), and an open tracker has nothing to judge.
        closed = rules.classify_tracker_closes(
            NO_ALL_CLEAR_TIMELINE, [], "closed", "2026-12-07T11:23:15Z"
        )
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["closed_at"], "2026-12-07T11:23:15Z")
        self.assertFalse(closed[0]["compliant"])
        reopened = rules.classify_tracker_closes(NO_ALL_CLEAR_TIMELINE, [], "open", None)
        self.assertEqual(reopened, [])

    def test_select_close_events_filters_and_preserves_order(self):
        # Only closed events judge; reopens, labels and cross
        # references pass through unjudged, and the closed events keep
        # their history order.
        mixed = [
            {"event": "cross-referenced", "created_at": "2026-12-07T01:00:00Z"},
            {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
            {"event": "labeled", "created_at": "2026-12-07T02:30:00Z"},
            {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
            {"event": "closed", "created_at": "2026-12-07T02:57:38Z"},
        ]
        self.assertEqual(
            [e["created_at"] for e in rules.select_close_events(mixed)],
            ["2026-12-07T02:07:15Z", "2026-12-07T02:57:38Z"],
        )
        self.assertEqual(rules.select_close_events("not-a-list"), [])




class WorkflowNameFromTitleTests(unittest.TestCase):
    """The #993 listing key: the prefix every auto-filed tracker carries."""

    def test_prefix_title_resolves_to_the_workflow_name(self):
        self.assertEqual(
            rules.workflow_name_from_title("Workflow failure: Alert Workflow Canary"),
            "Alert Workflow Canary",
        )

    def test_burst_title_is_outside_the_non_burst_scope(self):
        # The burst audit owns the burst title; the non-burst listing
        # must not double-judge it.
        self.assertEqual(
            rules.workflow_name_from_title(rules.BURST_TRACKER_TITLE),
            "pull_request_target startup_failure burst",
        )
        # ... and the LISTING filters it out (list_failure_trackers
        # skips it), pinned by the fixture-walk tests below.

    def test_non_matching_title_resolves_to_none(self):
        self.assertIsNone(
            rules.workflow_name_from_title("Some other issue title")
        )

    def test_bare_prefix_resolves_to_none(self):
        # "Workflow failure: " with nothing after it names no workflow.
        self.assertIsNone(
            rules.workflow_name_from_title(rules.WORKFLOW_FAILURE_TITLE_PREFIX)
        )


class ClassifyTrackerCloseTests(unittest.TestCase):
    """The #993 verifying-run rule, pure classification.

    The fixtures mirror the real 2026-12-12 timelines: #983 closed by
    kubestellar-prow[bot] at 12:40:43Z on merge 46314accaf (PR #984's
    squash commit), #985 closed by hivecommons-hive[bot] at 09:49:31Z
    on merge d6f47ef2ae (PR #986's squash commit), with zero runs of
    either workflow at or after the fix SHA.
    """

    def test_keyword_close_with_zero_runs_is_a_violation(self):
        # The #983 shape, verbatim from the live close.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            "46314accaf261956e48494a7f327ca1fe48bd8fb",
            [],
            0,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("ZERO runs", verdict["reason"])
        self.assertIn("46314accaf", verdict["reason"])

    def test_runs_exist_but_none_succeeded_is_a_violation(self):
        # The close that outran a still-unverified window: 5 runs at
        # or after the fix, zero successes.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T09:49:31Z",
            "closed",
            "hivecommons-hive[bot]",
            "d6f47ef2aebc153c2cda87be759763e114dfad56",
            [],
            5,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("5 run(s)", verdict["reason"])
        self.assertIn("none concluded success", verdict["reason"])

    def test_successful_run_at_or_after_the_fix_is_compliant(self):
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            "46314accaf261956e48494a7f327ca1fe48bd8fb",
            [{"conclusion": "success", "created_at": "2026-12-13T06:31:00Z"}],
            1,
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("concluded success", verdict["reason"])

    def test_open_tracker_is_not_judged(self):
        verdict = rules.classify_tracker_close(
            [], None, "open", None, None, [], None
        )
        self.assertTrue(verdict["compliant"])

    def test_owner_ruling_close_is_compliant_without_runs(self):
        # The same #906/#945 escape hatch the burst audit accepts: the
        # owner's evidence comment on the timeline rules the close.
        verdict = rules.classify_tracker_close(
            OWNER_RULING_TIMELINE,
            "2026-12-09T15:40:13Z",
            "closed",
            "clubanderson",
            None,
            [],
            0,
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("owner-ruling close", verdict["reason"])

    def test_human_close_without_runs_is_still_a_violation(self):
        # The runbook's bullet 2 binds whoever closes: a person closing
        # at a keyboard with zero verifying runs is the same unverified
        # close; the reason names the close instant, not a fix merge.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T10:00:00Z",
            "closed",
            "some-human",
            None,
            [],
            0,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("the close at 2026-12-12T10:00:00Z", verdict["reason"])

    def test_keyword_close_without_readable_commit_names_the_gap(self):
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            None,
            [],
            0,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("commit not readable", verdict["reason"])

    def test_unknown_run_total_falls_back_to_the_measured_fact(self):
        # runs_at_or_after=None (the count read unavailable) must not
        # read as "zero runs at all": the reason names an unknown
        # number of runs while the verifying-runs fact stays.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            "46314accaf261956e48494a7f327ca1fe48bd8fb",
            [],
            None,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("unknown number of", verdict["reason"])


class DeliberateCloseWindowTests(unittest.TestCase):
    """The #998 window-bound rule for closes with no readable commit.

    A deliberate close (an agent or person closing AFTER verifying)
    carries no commit on the close event, so its verification window
    opens at the tracker's filing instant - the earliest bound the API
    carries for the fix. The fixtures mirror the real #995 timeline:
    filed 04:14Z when the workflow reddened, the fix merged 05:13Z,
    the workflow passed on main 05:15Z (run 49070714499), the tracker
    closed 05:45Z with that run cited in its closing comment. Under
    the pre-#998 bound (the close instant), the verifying run sat
    BEFORE the window and the compliant close read as a ZERO-runs
    VIOLATION.
    """

    def test_verified_then_closed_tracker_is_compliant(self):
        # The #995 shape, verbatim: the green run sits inside the
        # window the filing bound opens (after the filing, before the
        # close). window_started_at_filing=True is the caller's
        # declaration of that bound.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T05:45:55Z",
            "closed",
            "hivecommons-hive[bot]",
            None,
            [{"conclusion": "success", "created_at": "2026-12-13T05:15:34Z"}],
            2,
            window_started_at_filing=True,
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("at or after the tracker's filing", verdict["reason"])
        self.assertIn("1 successful run(s) read", verdict["reason"])

    def test_zero_runs_in_filing_window_is_still_a_violation(self):
        # A deliberate close with no green run anywhere in the filing
        # window is the same unverified close as before; the reason
        # names the window actually used, not the keyword shape's
        # fix-merge line.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T05:45:55Z",
            "closed",
            "hivecommons-hive[bot]",
            None,
            [],
            0,
            window_started_at_filing=True,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("ZERO runs", verdict["reason"])
        self.assertIn("at or after the tracker's filing", verdict["reason"])
        self.assertNotIn("the fix merge", verdict["reason"])

    def test_filing_window_reason_on_runs_none_succeeded(self):
        # The runs-exist-but-none-succeeded arm names the filing bound
        # too, so a responder reading the line knows which window the
        # count describes.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T05:45:55Z",
            "closed",
            "hivecommons-hive[bot]",
            None,
            [],
            3,
            window_started_at_filing=True,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("3 run(s)", verdict["reason"])
        self.assertIn("at or after the tracker's filing", verdict["reason"])

    def test_default_window_keeps_the_keyword_reason_lines(self):
        # Backwards-compat pin: without the new flag the reason lines
        # keep the #993 keyword-shape wording, so existing callers
        # (and the keyword path itself) are unchanged.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-12T09:49:31Z",
            "closed",
            "hivecommons-hive[bot]",
            "d6f47ef2aebc153c2cda87be759763e114dfad56",
            [],
            0,
        )
        self.assertFalse(verdict["compliant"])
        self.assertIn("at or after the fix merge d6f47ef2ae", verdict["reason"])
        self.assertNotIn("tracker's filing", verdict["reason"])


class VerdictReadInstantTests(unittest.TestCase):
    """The #1024 verdict-semantics rule: which moment the verdict reads.

    The Actions API retains no conclusion-at-instant history, so the
    all-titles audit cannot ask what had concluded at the close
    instant; what it CAN do - and until #1024 did not - is read a
    BOUNDED post-close probe (successes created in
    ``[close, close + PROBE_MINUTES]``) and name the distinction in
    the compliant reason line. The fixtures mirror the two live
    shapes:

    - **#1001** (the under-reported class): keyword-closed
      2026-12-13T08:44:41Z on merge ``ab1f069`` with the verifying
      run created 08:44:42Z - one second AFTER the close - and only
      concluding success at 08:47:43Z. At the close instant zero runs
      had concluded anything: the #983/#985 mechanical shape the
      #993 keyword ban exists to catch. The historical read pairs
      ``created_at`` with the CURRENT conclusion, so #1001 read
      ``OK ... 1 successful run(s) read`` forever with nothing in the
      line saying the run was created after the close.
    - **the settled shape**: a verifying run created BEFORE the close
      (verified-then-closed, the only ordering a deliberate close
      can take and the compliant ordering for a keyword close whose
      run landed before the keyword applied) keeps the plain reason.

    The verdict itself does not flip (issue #1024 takes the folded
    finding's documentation-first recommendation): the run DID
    conclude success at or after the fix, and #1015's one-sided
    polarity rule stays intact. What changes is what the line SAYS:
    a responder reading one line can now tell a settled verification
    from an outrun one without re-deriving the timeline by hand.

    The distinction reads from a BOUNDED probe, not the one-run
    open-ended read: the walk asks the named workflow for successes
    created in ``[close, close + PROBE_MINUTES]`` (one page, one run
    body). The open-ended read cannot answer the question because
    the API returns runs NEWEST-FIRST and retains no
    conclusion-at-instant history: the one run it crosses the wire
    with is today's newest success, which postdates every historical
    close and would stamp the distinction on all of them (the
    pre-probe draft read every one of the tap's 21 compliant closes
    as "outran", including #483 from 2026-09-17). The probe is
    one-sided like the #1015 filter: a settled close whose verifying
    run was created before the close reads zero post-close successes
    in the probe window and keeps its plain reason, while a close
    that outran its run - #1001, the run created one second after -
    reads the probe hit and the gap. A run created later than the
    probe window bounds (a slow fix whose first green run took more
    than the probe minutes) also keeps the plain reason: the probe
    under-reports the outrun shape on long gaps, the conservative
    direction (the alternative - reading the whole open-ended window
    - would over-report it on every settled close, as above). The
    keyword-close enforcement gap itself stays the keyword ban's to
    carry (rule 1); the probe only names the shape when the evidence
    is a minute away, which is the platform's keyword-apply
    semantics: the close fires the same second the merge lands, so a
    verifying run created within the probe window is the
    merge-triggered run, not a coincidence.
    """

    # The #1001 probe hit: the run created one second after the
    # close, as the walk's _post_close_success read returns it.
    PROBE_1001 = ("2026-12-13T08:44:42Z", "2026-12-13T08:44:42+00:00")

    def test_close_that_outran_its_run_names_the_fact_and_gap(self):
        # The #1001 shape verbatim: closed 08:44:41Z, the probe read
        # a success created 08:44:42Z. The reason must name the
        # created-vs-close distinction and the measured gap (one
        # second on #1001), so the line no longer reads as a settled
        # verification and a responder can tell how far the close ran
        # ahead without re-deriving the timestamps.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T08:44:41Z",
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [
                {"conclusion": "success", "created_at": "2026-12-13T08:44:42Z"},
            ],
            1,
            post_close_success=self.PROBE_1001,
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("the run was created", verdict["reason"])
        self.assertIn("after the close", verdict["reason"])
        self.assertIn("the close outran its verifying run", verdict["reason"])
        self.assertIn("by 0:00:01", verdict["reason"])

    def test_run_created_before_the_close_keeps_the_plain_reason(self):
        # The settled shape: the probe read found no post-close
        # success (the verifying run was created before the close),
        # so the compliant reason keeps its plain wording - the
        # distinction sentence appears only on a probe hit.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T05:45:55Z",
            "closed",
            "hivecommons-hive[bot]",
            "d6f47ef2aebc153c2cda87be759763e114dfad56",
            [
                {"conclusion": "success", "created_at": "2026-12-13T05:15:34Z"},
            ],
            2,
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("concluded success", verdict["reason"])
        self.assertNotIn("the run was created", verdict["reason"])
        self.assertNotIn("outran", verdict["reason"])

    def test_probe_hit_at_window_bound_still_names_the_gap(self):
        # A probe hit exactly at the window's far bound (the run
        # created PROBE_MINUTES after the close) still names the
        # distinction: the bound is inclusive, so the shape cannot
        # silently lose its sentence at the edge.
        close = "2026-12-13T08:44:41Z"
        bound = "2026-12-13T09:44:41Z"
        verdict = rules.classify_tracker_close(
            [],
            close,
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [{"conclusion": "success", "created_at": bound}],
            1,
            post_close_success=(bound, "2026-12-13T09:44:41+00:00"),
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("the run was created 2026-12-13T09:44:41Z", verdict["reason"])
        self.assertIn("by 1:00:00", verdict["reason"])

    def test_probe_result_created_before_the_close_is_ignored(self):
        # Defensive: a probe result whose created_at does NOT
        # postdate the close (a caller bug or an inclusive-second
        # coincidence) must not fabricate a gap - the classifier
        # re-checks the comparison itself, so the plain reason stands.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T08:44:41Z",
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [{"conclusion": "success", "created_at": "2026-12-13T08:44:40Z"}],
            1,
            post_close_success=("2026-12-13T08:44:40Z", "2026-12-13T08:44:40+00:00"),
        )
        self.assertTrue(verdict["compliant"])
        self.assertNotIn("the run was created", verdict["reason"])
        self.assertNotIn("outran", verdict["reason"])

    def test_run_without_created_at_keeps_the_plain_reason(self):
        # A run body without created_at (a defensive shape: the API
        # always carries it today, but the classifier must not crash
        # or fabricate a distinction when it is absent) keeps the
        # plain compliant reason.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T08:44:41Z",
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [{"conclusion": "success"}],
            1,
        )
        self.assertTrue(verdict["compliant"])
        self.assertNotIn("the run was created", verdict["reason"])

    def test_close_without_instant_keeps_the_plain_reason(self):
        # A closed tracker whose close instant is unreadable (the
        # walk's defensive shape) cannot be probed; the reason keeps
        # its plain wording rather than fabricating a gap.
        verdict = rules.classify_tracker_close(
            [],
            None,
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [
                {"conclusion": "success", "created_at": "2026-12-13T08:44:42Z"},
            ],
            1,
            post_close_success=self.PROBE_1001,
        )
        self.assertTrue(verdict["compliant"])
        self.assertNotIn("the run was created", verdict["reason"])

    def test_filing_window_close_outran_names_the_filing_bound(self):
        # The deliberate-close window (#998) carries the same
        # distinction, worded for its bound: the run was created
        # after the close, and the filing window's open end is why
        # the read sees it at all.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T05:45:55Z",
            "closed",
            "hivecommons-hive[bot]",
            None,
            [{"conclusion": "success", "created_at": "2026-12-13T06:15:34Z"}],
            1,
            window_started_at_filing=True,
            post_close_success=("2026-12-13T06:15:34Z", "2026-12-13T06:15:34+00:00"),
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("the run was created", verdict["reason"])
        self.assertIn("after the close", verdict["reason"])

    def test_preceding_zeros_are_not_zero_padded(self):
        # The gap renders compact (0:00:01, not 0:00:01 with hours
        # zero-padded or seconds padded to two digits), pinned so a
        # reformat cannot silently change the line's shape.
        verdict = rules.classify_tracker_close(
            [],
            "2026-12-13T08:44:41Z",
            "closed",
            "kubestellar-prow[bot]",
            "ab1f069f01619953a3ba6a7bfec9b8bca2bf5d7f",
            [{"conclusion": "success", "created_at": "2026-12-13T08:51:59Z"}],
            1,
            post_close_success=("2026-12-13T08:51:59Z", "2026-12-13T08:51:59+00:00"),
        )
        self.assertTrue(verdict["compliant"])
        self.assertIn("by 0:07:18", verdict["reason"])
        self.assertNotIn("0:07:018", verdict["reason"])

    def test_parse_iso_instant_defensive_arms(self):
        # The parser's three defensive shapes, pinned for the 100%
        # coverage floor the gate enforces: an unparseable string
        # reads as no instant (never a fabricated one), a
        # space-separated timestamp parses to the same instant as
        # its T-separated twin (a format difference cannot fabricate
        # a distinction), and a naive timestamp (no zone) reads as
        # UTC rather than crashing on comparison.
        self.assertIsNone(rules._parse_iso_instant("not-a-timestamp"))
        self.assertEqual(
            rules._parse_iso_instant("2026-12-13 08:44:41Z"),
            rules._parse_iso_instant("2026-12-13T08:44:41Z"),
        )
        self.assertEqual(
            rules._parse_iso_instant("2026-12-13T08:44:41"),
            "2026-12-13T08:44:41+00:00",
        )
        # None and empty read as no instant, never a crash.
        self.assertIsNone(rules._parse_iso_instant(None))
        self.assertIsNone(rules._parse_iso_instant(""))

    def test_parse_iso_instant_matches_across_zones(self):
        # An offset-carrying timestamp parses to the same canonical
        # instant as its Z form, so a payload carrying +00:00 vs Z
        # cannot flip the created-vs-close comparison.
        self.assertEqual(
            rules._parse_iso_instant("2026-12-13T09:44:42+01:00"),
            rules._parse_iso_instant("2026-12-13T08:44:42Z"),
        )

    def test_probe_window_end_adds_the_probe_minutes(self):
        # The probe URL's end bound is the close plus
        # POST_CLOSE_PROBE_MINUTES, rendered in the API's native
        # Z-suffixed form (the #1001 close probes to 09:44:41Z).
        self.assertEqual(
            rules._probe_window_end("2026-12-13T08:44:41+00:00", 60),
            "2026-12-13T09:44:41Z",
        )
