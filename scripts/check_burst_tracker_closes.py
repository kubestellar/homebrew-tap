#!/usr/bin/env python3
r"""Gate: a closed burst-tracking issue must carry its clean-window all-clear.

The runbook's Closing the Loop section defines a two-part close condition
for a burst-tracking issue (title ``Workflow failure: pull_request_target
startup_failure burst``): "the burst clears and a patrol window reports a
clean pass". The patrol delivers the second half as a comment rendered by
the regression-tested ``startup_failure_patrol.sh clean-window-body`` mode
(heading ``## Clean window: pull_request_target startup_failure burst``),
and a maintainer (or the verify-close lane) closes the issue with that
comment as the evidence. The patrol never closes the issue itself.

On 2026-12-07 that contract was violated three times in one morning while
the burst was verifiably live (#897): a fix PR's ``Fixes`` keyword closed
#867 at 02:07:14Z (PR #879, whose own body said the issue should stay
open), a direct close with no all-clear closed #867 again at 06:11:38Z,
and a record PR's ``Closes`` keyword closed #890 at 11:23:15Z with 83
in-class runs in the window and the newest four minutes old. Every
premature close forces the patrol to file a fresh tracker instead of
commenting on the existing one, and the all-clear the closed issue was
waiting for lands on a dead timeline.

The runbook rule that forbids closing keywords was already in place for
two of those three closes; what was missing is any observer of the close
*event*. This script is that observer: for each burst-tracking issue, a
close is compliant only when the issue's own timeline carries the
clean-window all-clear comment. Whatever closed it - keyword or hand
- a close with no all-clear is a contract violation, reported with the
evidence.

One verdict per close *event*, both listing states walked (issue #937,
the console-kb #4131 contract ported into the Python original): a
collateral-closed tracker that a lane reopens - the established
remediation for the class - returns to ``state=open`` and vanishes from
a closed-only listing walk, taking its past closes with it, and a
tracker closed and reopened several times carries several past closes
the listing's ``closed_at`` (only ever the final close) cannot show.
The live audit therefore walks the open listing beside the closed one
and judges each tracker's close-event history from the events endpoint:
the sibling repos that run this audit each fixed the identical gap on
live data (console-kb #4131's five recorded reopened closes reported as
``trackers:0``; kubestellar-mcp #1533's 14 close events reported as
``trackers:2``; docs #7869 carried the per-close-event contract from
day one), and the tap's own three trackers carry six close events of
which the closed-only walk judges three.

Two modes:

- pure (default in tests): ``classify_close(events, closed_at)`` and
  ``classify_tracker_closes(...)`` decide compliance from timelines and
  event histories the caller supplies, so the classification logic runs
  in CI on fixtures with no network;
- live: ``--audit REPOSITORY`` reads the real tracker timeline via the
  ``gh`` CLI (the same read-only query the patrol's dedup step uses) and
  prints one verdict line per close event. The live mode reports; it
  does not fail CI on historical violations (they are recorded facts,
  not gate regressions), so it exits 0 unless the query itself fails.
  It runs from the patrol workflow's "Audit closed burst trackers"
  step on every successful patrol run (landed by a workflows-capable
  lane; the runbook's Closing the Loop section carries the wired
  contract).

A third mode extends the same audit to every other ``Workflow
failure:`` tracker title (issue #993): ``--audit-all-titles
REPOSITORY`` judges each non-burst failure tracker's close against the
runbook's verifying-run contract - a close is compliant only when the
tracker's named workflow has a run that concluded success in the
verification window (the merge commit a closing keyword applied on,
with the window opened at the close instant - the same second the
keyword applies the merge; for a deliberate close with no readable
commit, the tracker's own filing instant, the earliest bound the API
carries for the fix), or when the owner left a ruling comment on the
timeline. Both run reads pass ``status=completed`` beside their
conclusion filters (issue #1015): a run that has not concluded yet -
the patrol's own in-flight execution carrying this audit - can never
be the verifying success, and was being counted as a failed one (the
2026-12-13 patrol run judged #985 from inside its own execution and
printed the VIOLATION two seconds before that run concluded
``success``). The 2026-12-12 closes that filed #993 (the canary tracker
#983 closed two seconds after PR #984 merged, the patrol tracker #985
one second after PR #986, with zero runs of either workflow at the fix
SHA) are the shapes this mode exists to see; the compliance rule
differs from the burst rule (a passing run in the window, not a
clean-window all-clear), so it carries its own classifier
(``classify_tracker_close``) and fixture set. The filing-instant bound
for deliberate closes is issue #998: the close instant as that bound
inverted the contract (a close that follows its verifying run - the
only compliant ordering - could never see that run), so the
verified-then-closed #995 read as a ZERO-runs VIOLATION on the mode's
first live day.

The live mode also emits, with ``--summary``, one bounded structured
outcome record (``AUDIT_SUMMARY:`` JSON line via
``lib_emit_summary.py``, issue #957): the every-sibling-emits-one
convention the patrol's own ``PATROL_SUMMARY`` record established
(#839, #829) for every repo script a scheduled workflow runs. The
record distinguishes a successful read with reported violations
(``status: "pass"`` - violations are facts, not gate regressions, so
the exit stays 0) from a failed query (``status: "query_error"``,
counts ``"unknown"`` - never 0 - and exit 1), so a green audit run
leaves a grep-able outcome behind and a dead query cannot read as a
clean audit. The flag is additive: without it every existing output
contract (per-close verdict lines, the summary prose line, both exit
codes) is byte-identical, so the pure/CI ``unittest`` discovery path
and the ``--selftest`` smoke path stay unchanged.

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite.
"""
# Concern split (issue #1043): the close-classification rules moved to
# ``scripts/lib_burst_close_rules.py`` and the GitHub API walking and
# repository audits moved to ``scripts/lib_burst_api_walk.py``; this
# module stays the entry point and CLI the workflow invokes, importing
# both back so every existing ``gate.<name>`` reference (the test
# suites) and workflow invocation keeps working unchanged.

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lib_burst_api_walk import (
    COMMENTS_PAGE_SIZE,
    EVENTS_PAGE_CAP,
    EVENTS_PAGE_SIZE,
    LISTING_PAGE_CAP,
    LISTING_PAGE_SIZE,
    VERIFYING_RUNS_PAGE_SIZE,
    WORKFLOW_LISTING_PAGE_SIZE,
    _gh_api,
    _post_close_success,
    _read_close_events,
    _read_events_page,
    _resolve_workflow_file,
    _runs_at_or_after_count,
    _verifying_runs,
    _walk_issue_listing,
    audit_failure_tracker_closes,
    audit_repository,
    list_failure_trackers,
    list_trackers,
)
from lib_burst_close_rules import (
    BURST_TRACKER_TITLE,
    CLEAN_WINDOW_HEADING,
    KEYWORD_CLOSE_ACTOR_SUFFIX,
    POST_CLOSE_PROBE_MINUTES,
    RULING_EVIDENCE_ASSOCIATIONS,
    WORKFLOW_FAILURE_TITLE_PREFIX,
    _parse_iso_instant,
    _probe_window_end,
    _render_gap,
    classify_close,
    classify_tracker_close,
    classify_tracker_closes,
    select_close_events,
    select_ruling_evidence,
    workflow_name_from_title,
)

# The structured record's "unknown" counts (issue #957): a failed query
# must never read as a clean audit, so the record's tracker/close/
# violation counts carry the literal string "unknown" (kept textual by
# the emitter's :str typing, the same rule PATROL_SUMMARY's RUN_COUNT
# carries) instead of a 0 a consumer could mistake for a measured
# empty audit.
UNKNOWN_COUNT = "unknown"


def _emit_audit_summary(
    status: str,
    tracker_count: int | str,
    close_count: int | str,
    violation_count: int | str,
) -> str:
    """Emit the bounded ``AUDIT_SUMMARY:`` record (issue #957).

    One line via ``lib_emit_summary.py``'s ``emit_ci_summary`` - the
    Python owner of the shared ``'<PREFIX>: {json}'`` wire contract -
    plus the generic ``$GITHUB_STEP_SUMMARY`` table when that variable
    is set (a no-op locally and under unittest). Fields are bounded:
    the status vocabulary and three counts, nothing else - no issue
    numbers, titles or author logins (those stay on the per-close
    verdict lines, which this record summarizes, not replaces). Counts
    are passed as values mixed with the literal ``"unknown"`` on the
    query_error path, which the emitter renders as JSON strings (a
    numeric count renders as a JSON number), so 0-vs-unknown stays
    distinguishable the same way PATROL_SUMMARY's run_count keeps it
    (a dead query can never read as a measured empty audit).
    """
    # Imported lazily so the pure/classification import surface (and
    # every existing test that imports this module) does not depend on
    # a sibling module's presence - the same standalone-fixture
    # discipline startup_failure_patrol.sh's lazy source follows.
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from lib_emit_summary import emit_ci_summary

    return emit_ci_summary(
        "AUDIT_SUMMARY",
        {
            "status": status,
            "tracker_count": tracker_count,
            "close_count": close_count,
            "violation_count": violation_count,
        },
    )


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_mutually_exclusive_group()
    sub.add_argument(
        "--audit",
        metavar="REPOSITORY",
        help="live mode: audit the repository's burst-tracker closes, one verdict per close event (owner/name)",
    )
    sub.add_argument(
        "--audit-all-titles",
        metavar="REPOSITORY",
        help="live mode: also audit every other `Workflow failure:` tracker close against the verifying-run rule (issue #993)",
    )
    sub.add_argument(
        "--selftest",
        action="store_true",
        help="print the pure classification verdicts for built-in fixture timelines",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="with --audit or --audit-all-titles: also emit the bounded AUDIT_SUMMARY structured record (issue #957); without either the flag has no effect",
    )
    return parser.parse_args(argv)


def run_cli(argv: list[str] | None = None) -> int:
    """Parse args, print the audit verdict, and return a shell exit code."""
    args = _parse_args(argv)
    if args.selftest:
        fixture = [
            {"body": "classification comment", "created_at": "2026-12-07T09:46:51Z"},
            {"body": "claim comment", "created_at": "2026-12-07T11:03:37Z"},
        ]
        verdict = classify_close(fixture, "2026-12-07T11:23:15Z")
        print(
            "burst-tracker close audit selftest: compliant={} ({})".format(
                verdict["compliant"], verdict["reason"]
            )
        )
        # The #937 shape: a reopened tracker's two past closes keep
        # their verdicts (the closed-only read judged zero of them).
        reopened_events = [
            {"event": "closed", "created_at": "2026-12-08T14:07:19Z"},
            {"event": "reopened", "created_at": "2026-12-08T14:30:00Z"},
            {"event": "closed", "created_at": "2026-12-08T20:21:38Z"},
        ]
        reopened_verdicts = classify_tracker_closes(
            fixture, reopened_events, "open", None
        )
        print(
            "burst-tracker close audit selftest: reopened tracker "
            "closes={} violations={} ({})".format(
                len(reopened_verdicts),
                sum(1 for v in reopened_verdicts if not v["compliant"]),
                reopened_verdicts[0]["reason"] if reopened_verdicts else "no verdict",
            )
        )
        # The #906/#945 shape: the repository owner's ruling comment on
        # the timeline reads as a compliant close with the ruling named
        # (the bot-only timeline cannot self-grant it).
        owner_fixture = [
            {
                "body": "verification pass comment",
                "created_at": "2026-12-09T09:22:15Z",
                "author_association": "CONTRIBUTOR",
                "user": {"login": "hivecommons-hive[bot]"},
            },
            {
                "body": "## Fixed: repository Actions policy now allows it",
                "created_at": "2026-12-09T15:40:09Z",
                "author_association": "OWNER",
                "user": {"login": "clubanderson"},
            },
        ]
        owner_verdict = classify_close(owner_fixture, "2026-12-09T15:40:13Z")
        print(
            "burst-tracker close audit selftest: owner-ruling close "
            "compliant={} ({})".format(
                owner_verdict["compliant"], owner_verdict["reason"]
            )
        )
        # The #993 shape: a keyword close with zero verifying runs of
        # the named workflow at or after the fix merge.
        unverified = classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            "46314accaf261956e48494a7f327ca1fe48bd8fb",
            [],
        )
        print(
            "tracker close audit selftest: unverified keyword close "
            "compliant={} ({})".format(
                unverified["compliant"], unverified["reason"]
            )
        )
        # And the compliant shape: a run concluded success at or after
        # the fix.
        verified = classify_tracker_close(
            [],
            "2026-12-12T12:40:43Z",
            "closed",
            "kubestellar-prow[bot]",
            "46314accaf261956e48494a7f327ca1fe48bd8fb",
            [
                {"conclusion": "failure", "created_at": "2026-12-13T06:30:00Z"},
                {"conclusion": "success", "created_at": "2026-12-13T06:31:00Z"},
            ],
        )
        print(
            "tracker close audit selftest: verified close compliant={} ({})".format(
                verified["compliant"], verified["reason"]
            )
        )
        return 0
    if args.audit:
        try:
            verdicts = audit_repository(args.audit)
        except RuntimeError as err:
            # The query_error record is emitted BEFORE the exit-status
            # decision (and before the stderr diagnostic's consumer can
            # act), so a dead query leaves a grep-able
            # status:"query_error" line behind exactly as PATROL_SUMMARY
            # does for the patrol's list step - the counts read
            # "unknown", never 0, so the failed read cannot be mistaken
            # for a measured empty audit (#957's polarity rule).
            if args.summary:
                _emit_audit_summary(
                    "query_error", UNKNOWN_COUNT, UNKNOWN_COUNT, UNKNOWN_COUNT
                )
            print("burst-tracker close audit: query failed: {}".format(err), file=sys.stderr)
            return 1
        if not verdicts:
            if args.summary:
                _emit_audit_summary("pass", 0, 0, 0)
            print(
                "burst-tracker close audit: no {} issues found".format(
                    BURST_TRACKER_TITLE
                )
            )
            return 0
        violations = 0
        for verdict in verdicts:
            marker = "OK" if verdict["compliant"] else "VIOLATION"
            if not verdict["compliant"]:
                violations += 1
            print(
                "burst-tracker close audit: #{number} closed {closed_at}: {marker} - {reason}".format(
                    marker=marker, **verdict
                )
            )
        # Historical violations are recorded facts, not gate regressions:
        # the audit reports them and exits 0 (the patrol workflow's
        # audit step keys only the query's success, so a dead query
        # reds the job and a reported violation does not). The summary
        # names trackers AND closes (the #937 shape: one tracker with
        # several collateral closes must not read as one verdict).
        tracker_count = len({v["number"] for v in verdicts})
        print(
            "burst-tracker close audit: {} tracker(s), {} close(s), {} contract violation(s)".format(
                tracker_count, len(verdicts), violations
            )
        )
        # The record lands after the verdict lines it summarizes (the
        # per-close lines are the evidence; this is the outcome), and
        # status is "pass" even with violations reported: a violation is
        # a recorded fact the audit succeeded in reading, not a gate
        # regression (the exit code above stays 0 either way).
        if args.summary:
            _emit_audit_summary("pass", tracker_count, len(verdicts), violations)
        return 0
    if args.audit_all_titles:
        # Issue #993's enforcement half: the same report-and-exit-0
        # polarity the burst audit carries (violations are recorded
        # facts; only a dead query exits 1), the same record shape, and
        # its own verdict-line prefix so a reader of one line knows
        # which contract judged the close.
        try:
            verdicts = audit_failure_tracker_closes(args.audit_all_titles)
        except RuntimeError as err:
            if args.summary:
                _emit_audit_summary(
                    "query_error", UNKNOWN_COUNT, UNKNOWN_COUNT, UNKNOWN_COUNT
                )
            print("tracker close audit: query failed: {}".format(err), file=sys.stderr)
            return 1
        if not verdicts:
            if args.summary:
                _emit_audit_summary("pass", 0, 0, 0)
            print(
                "tracker close audit: no {}* issues found".format(
                    WORKFLOW_FAILURE_TITLE_PREFIX
                )
            )
            return 0
        violations = 0
        for verdict in verdicts:
            marker = "OK" if verdict["compliant"] else "VIOLATION"
            if not verdict["compliant"]:
                violations += 1
            print(
                "tracker close audit: #{number} closed {closed_at}: {marker} - {reason}".format(
                    marker=marker, **verdict
                )
            )
        tracker_count = len({v["number"] for v in verdicts})
        print(
            "tracker close audit: {} tracker(s), {} close(s), {} contract violation(s)".format(
                tracker_count, len(verdicts), violations
            )
        )
        if args.summary:
            _emit_audit_summary("pass", tracker_count, len(verdicts), violations)
        return 0
    print(__doc__.splitlines()[0])
    print("use --audit <owner/name>, --audit-all-titles <owner/name> or --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())
