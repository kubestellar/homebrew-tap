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

The audit judges every close a tracker's history carries, not only the
finally-closed state (the console-kb #4131 lesson, applied here after
every sibling ported it): a collateral-closed tracker that a lane
reopens - the established remediation for the class, and the exact class
this audit was built to observe - returns to ``state=open`` and vanishes
from a closed-only listing, taking its past closes with it, and the
issue object's ``closed_at`` field holds only the final close anyway.
The live mode therefore walks the ``state=open`` listing beside the
closed one (deduped by number, closed walk first), reads each tracker's
close-event history from ``repos/{repo}/issues/{n}/events`` (the only
read that carries PAST closes), and emits one verdict per ``closed``
event; a finally-closed tracker whose history returns no close events
is still judged once on the listing's ``closed_at`` so the prior output
stays a subset, never a rewrite.

Two modes:

- pure (default in tests): ``classify_close(comments, closed_at)`` and
  ``classify_tracker_closes(comments, close_events, state, closed_at)``
  decide compliance from a timeline the caller supplies, so the
  classification logic runs in CI on fixtures with no network;
- live: ``--audit REPOSITORY`` reads the real tracker timelines via the
  ``gh`` CLI (the same read-only query the patrol's dedup step uses) and
  prints one verdict line per recorded close event. The live mode
  reports; it does not fail CI on historical violations (they are
  recorded facts, not gate regressions), so it exits 0 unless the query
  itself fails. It runs from the patrol workflow's "Audit closed burst
  trackers" step on every successful patrol run (landed by a
  workflows-capable lane; the runbook's Closing the Loop section
  carries the wired contract).

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

# The stable title the patrol files under (the dedup key
# workflow_failure_notify.sh check-existing-issue matches).
BURST_TRACKER_TITLE = "Workflow failure: pull_request_target startup_failure burst"

# The heading the tested clean-window-body mode renders as the first line
# of the all-clear comment. Pinning the heading (not a looser phrase)
# means only the patrol's own resolution comment counts as the all-clear.
CLEAN_WINDOW_HEADING = "## Clean window: pull_request_target startup_failure burst"


def classify_close(
    comments: list[dict],
    closed_at: str | None,
    state: str = "closed",
) -> dict:
    """Decide whether one tracker close satisfied the runbook contract.

    ``comments`` is the issue's comment timeline as a list of dicts with
    ``body`` and ``created_at`` keys (the shape the GitHub API returns;
    tests supply fixtures). ``closed_at`` is the close timestamp or
    ``None`` for an open issue. ``state`` is the issue state.

    Returns ``{compliant, reason}``: a closed issue is compliant only
    when at least one comment carrying the clean-window heading exists
    on its timeline (the all-clear the close condition requires). The
    all-clear is not time-ordered against the close: the runbook's
    contract is that the maintainer closes *with that comment as the
    evidence*, and an all-clear that exists on the timeline is the
    evidence regardless of which second each event landed in. An open
    issue is always compliant (nothing to judge yet).
    """
    if state != "closed":
        return {"compliant": True, "reason": "open: no close to judge"}
    has_all_clear = any(
        comment.get("body", "").lstrip().startswith(CLEAN_WINDOW_HEADING)
        for comment in comments
    )
    if has_all_clear:
        return {
            "compliant": True,
            "reason": "clean-window all-clear present on the timeline",
        }
    return {
        "compliant": False,
        "reason": (
            "closed at {} with no clean-window all-clear comment on its "
            "timeline (the patrol's clean-window-body mode is the only "
            "evidence the Closing the Loop section accepts)".format(
                closed_at or "unknown time"
            )
        ),
    }


def select_close_events(events: list[dict]) -> list[dict]:
    """Pick the ``closed`` events from one tracker's event history.

    The events endpoint carries every event kind (labeled,
    cross-referenced, commented, ...); only ``closed`` events are
    verdicts. ``reopened`` events are deliberately NOT returned: the
    reopen is the remediation, not the violation, and each close's own
    compliance is read from the comment timeline, exactly as the
    finally-closed path reads it.
    """
    if not isinstance(events, list):
        return []
    return [
        {"event": "closed", "created_at": event.get("created_at")}
        for event in events
        if isinstance(event, dict) and event.get("event") == "closed"
    ]


def classify_tracker_closes(
    comments: list[dict],
    close_events: list[dict],
    state: str,
    closed_at: str | None,
) -> list[dict]:
    """One verdict per ``closed`` event on a tracker's history.

    Why per close event (the console-kb #4131 contract): the
    finally-closed path judges one close per tracker (the listing's
    ``closed_at``), which is correct only for a tracker that was never
    reopened. A collateral-closed tracker that a lane reopens - the
    established remediation for the class - carries its violations in
    its PAST closes and reads as ``open`` on every other surface. Each
    close event is judged by the same all-clear rule ``classify_close``
    applies: the all-clear is present-or-absent on the timeline, not
    time-ordered against each close.

    The fallback: a finally-closed tracker whose event history returns
    no close events (the events endpoint can lag or page oddly) is
    still judged once, on the listing's ``closed_at``, so the
    finally-closed path's verdicts cannot silently disappear. An open
    tracker with no readable close events is not judged (nothing to
    judge).

    Returns a list of ``{closed_at, compliant, reason}`` dicts, one per
    close, in event order; a violation on a currently-open tracker
    notes the reopen in its reason.
    """
    events = select_close_events(close_events)
    if not events:
        if state != "closed":
            return []
        verdict = classify_close(comments, closed_at)
        return [{"closed_at": closed_at, **verdict}]
    verdicts = []
    for close_event in events:
        verdict = classify_close(comments, close_event.get("created_at"))
        if state != "closed":
            verdict = {
                **verdict,
                "reason": "{}; the tracker was reopened (state: open)".format(
                    verdict["reason"]
                ),
            }
        verdicts.append({"closed_at": close_event.get("created_at"), **verdict})
    return verdicts


def _gh_api(path: str) -> list[dict]:
    """Run one read-only ``gh api`` query and parse its JSON output.

    Raises ``RuntimeError`` on a non-zero exit so the live mode can fail
    loudly on a dead query instead of reporting an empty (clean) result -
    the same polarity rule the patrol's list-runs mode follows. The REST
    endpoint is used (not ``gh issue list``) because it is the same
    read-only query the patrol's own dedup path can fall back to, and it
    returns the title verbatim for the exact-match filter below.
    """
    run = subprocess.run(
        ["gh", "api", path],
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        raise RuntimeError(
            "gh api {} failed (exit {}): {}".format(
                path.split("?")[0], run.returncode, run.stderr.strip()[:200]
            )
        )
    text = run.stdout.strip()
    if not text:
        return []
    return json.loads(text)


# Closed-issue listing pagination. The /repos/{repo}/issues?state=closed
# endpoint returns closed issues AND closed PRs (907 items in this tap
# today, 10 pages of 100), newest-created first. A page-1-only read goes
# blind as merges push trackers past page 1 (#913), so the listing is
# walked to its end; the page cap exists so an unexpectedly huge listing
# fails loudly instead of reading as a complete (clean) audit - the same
# truncation-polarity rule the patrol's list-runs mode carries (PR #905).
LISTING_PAGE_SIZE = 100
LISTING_PAGE_CAP = 50  # 5,000 closed items; the tap is at 907 today

# The open-state listing walk beside the closed one (the console-kb
# #4131 contract): a collateral-closed tracker that a lane reopens
# returns to state=open and vanishes from the closed-only walk, taking
# its past closes with it. The open listing is far smaller than the
# closed one (the tap holds a handful of open issues at a time), but it
# carries the same walk contract - paged to its end, loud page cap -
# so a growing open listing fails loudly rather than reading as a
# complete audit that silently missed a reopened tracker.
OPEN_LISTING_PAGE_CAP = 50

# Per-tracker comment read page size (#921, console-kb #4118's contract
# landed there as its #4119): a page that comes back exactly full can
# hold more comments past page 1, and the all-clear classify_close keys
# on is the LAST comment chronologically on a correctly-closed tracker
# - the one most likely past page 1 - so a possibly-truncated timeline
# is refused below instead of judged, the same truncation-polarity rule
# the listing walk's cap carries. Measured 2026-12-08, the three closed
# trackers carry 11/2/5 comments; the per-tracker comment volume is
# patrol-driven (one comment per daily run), far below the page size.
COMMENTS_PAGE_SIZE = 100

# Per-tracker close-event history page size (the #913/#921 truncation
# polarity applied to the events read, mirroring console-kb #4131 and
# the docs #7871 port): the events endpoint
# (repos/{repo}/issues/{n}/events) carries every label churn,
# cross-reference and comment the tracker accumulated, so a busy
# tracker can hold several pages. A missed close event is a missed
# verdict, so a possibly-truncated history is refused below rather
# than judged. Measured 2026-12-10, the three trackers hold 29/2/8
# events each - patrol-driven, one burst of events per daily run.
EVENTS_PAGE_SIZE = 100
EVENTS_PAGE_CAP = 20  # 2,000 events per tracker; the tap is at 29 today


def _walk_issue_listing(repository: str, state: str, page_cap: int) -> list[dict]:
    """Walk one state's issue listing to its end (#913's contract).

    The closed walk and the open walk share this loop; only the page
    cap differs (the open listing is far smaller). A short page ends
    the walk; a listing still full at its cap fails loudly rather than
    reading as a complete audit - the truncation-polarity rule the
    patrol's list-runs mode carries (PR #905).
    """
    issues: list[dict] = []
    page = 0
    while True:
        page += 1
        batch = _gh_api(
            "repos/{}/issues?state={}&per_page={}&page={}".format(
                repository, state, LISTING_PAGE_SIZE, page
            )
        )
        issues.extend(batch)
        if len(batch) < LISTING_PAGE_SIZE:
            break  # short page: the listing is exhausted
        if page >= page_cap:
            raise RuntimeError(
                "{} issue listing for {} still full at page {} "
                "(> {} items); refusing to audit a truncated read".format(
                    state, repository, page, page_cap * LISTING_PAGE_SIZE
                )
            )
    return issues


def _read_close_events(repository: str, issue_number) -> list[dict]:
    """Read one tracker's close-event history to its end.

    The events endpoint (repos/{repo}/issues/{n}/events) is the only
    read that carries a tracker's PAST closes: the issue object and
    the listing expose only the current state, so a
    collateral-closed-then-reopened tracker reads as open everywhere
    else. The history is walked to its end and fails loudly at the
    events page cap on a full page - a missed close event is a missed
    verdict, so a possibly-truncated history is never judged (the same
    polarity the listing walk and the comment-page guard carry).
    """
    close_events: list[dict] = []
    page = 0
    while True:
        page += 1
        batch = _gh_api(
            "repos/{}/issues/{}/events?per_page={}&page={}".format(
                repository, issue_number, EVENTS_PAGE_SIZE, page
            )
        )
        close_events.extend(
            e for e in batch if isinstance(e, dict) and e.get("event") == "closed"
        )
        if len(batch) < EVENTS_PAGE_SIZE:
            break  # short page: the history is exhausted
        if page >= EVENTS_PAGE_CAP:
            raise RuntimeError(
                "close-event history for #{number} still full at page "
                "{page} (> {events} events); refusing to audit a possibly "
                "truncated read".format(
                    number=issue_number,
                    page=page,
                    events=EVENTS_PAGE_CAP * EVENTS_PAGE_SIZE,
                )
            )
    return close_events


def audit_repository(repository: str) -> list[dict]:
    """Live mode: verdicts for every close on every burst tracker.

    One entry per ``closed`` event on every issue matching the tracker
    title exactly - finally closed and reopened alike - in listing
    order, closed walk first (a close landing between the two reads
    judges a tracker once, from the closed walk's read). Network reads
    only; nothing is written.
    """
    issues = _walk_issue_listing(repository, "closed", LISTING_PAGE_CAP)
    # The open walk beside the closed one (console-kb #4131): a
    # reopened tracker's past closes are invisible to the closed-only
    # walk, so both states are read and deduped by number.
    issues.extend(
        issue
        for issue in _walk_issue_listing(repository, "open", OPEN_LISTING_PAGE_CAP)
        if issue.get("number") not in {i.get("number") for i in issues}
    )
    verdicts = []
    for issue in issues:
        if issue.get("title") != BURST_TRACKER_TITLE:
            continue  # the listings carry every issue; the title is the key
        # Single-page comments read, guarded by the full-page refusal
        # below: a page that comes back exactly COMMENTS_PAGE_SIZE items
        # may hold the all-clear past page 1, so the audit refuses to
        # judge it rather than reporting a compliant close as a
        # VIOLATION (or the reverse) on a read it cannot see the end of
        # (#921, the console-kb #4118/#4119 contract).
        comments = _gh_api(
            "repos/{}/issues/{}/comments?per_page={}".format(
                repository, issue["number"], COMMENTS_PAGE_SIZE
            )
        )
        if len(comments) >= COMMENTS_PAGE_SIZE:
            raise RuntimeError(
                "comment timeline for #{number} possibly truncated: the "
                "page returned exactly {size} comments, so the timeline "
                "may hold more past page 1 and the all-clear can be among "
                "them; walk the timeline by hand (or raise "
                "COMMENTS_PAGE_SIZE) before judging this close".format(
                    number=issue["number"], size=COMMENTS_PAGE_SIZE
                )
            )
        issue_comments = [
            {"body": c.get("body", ""), "created_at": c.get("created_at")}
            for c in comments
        ]
        close_events = _read_close_events(repository, issue["number"])
        tracker_verdicts = classify_tracker_closes(
            issue_comments,
            close_events,
            issue.get("state", "closed"),
            issue.get("closed_at"),
        )
        for verdict in tracker_verdicts:
            verdicts.append(
                {
                    "number": issue["number"],
                    **verdict,
                }
            )
    return verdicts


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_mutually_exclusive_group()
    sub.add_argument(
        "--audit",
        metavar="REPOSITORY",
        help="live mode: audit the repository's burst-tracker close events (owner/name)",
    )
    sub.add_argument(
        "--selftest",
        action="store_true",
        help="print the pure classification verdicts for built-in fixture timelines",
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
        # The reopened shape the closed-only walk hides (#867's day):
        # two past closes on a tracker now back to state=open.
        reopened_verdicts = classify_tracker_closes(
            fixture,
            [
                {"event": "closed", "created_at": "2026-12-07T02:07:15Z"},
                {"event": "reopened", "created_at": "2026-12-07T02:48:18Z"},
                {"event": "closed", "created_at": "2026-12-07T02:57:38Z"},
            ],
            "open",
            None,
        )
        print(
            "burst-tracker close audit selftest: reopened tracker closes={} violations={} ({})".format(
                len(reopened_verdicts),
                sum(1 for v in reopened_verdicts if not v["compliant"]),
                reopened_verdicts[0]["reason"],
            )
        )
        return 0
    if args.audit:
        try:
            verdicts = audit_repository(args.audit)
        except RuntimeError as err:
            print("burst-tracker close audit: query failed: {}".format(err), file=sys.stderr)
            return 1
        if not verdicts:
            print(
                "burst-tracker close audit: no closed {} issues found".format(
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
        # reds the job and a reported violation does not).
        print(
            "burst-tracker close audit: {} tracker(s), {} close event(s) judged, {} contract violation(s)".format(
                len({v["number"] for v in verdicts}), len(verdicts), violations
            )
        )
        return 0
    print(__doc__.splitlines()[0])
    print("use --audit <owner/name> or --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())
