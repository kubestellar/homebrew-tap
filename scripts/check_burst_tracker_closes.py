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
*event*. This script is that observer: for each closed burst-tracking
issue, a close is compliant only when the issue's own timeline carries
the clean-window all-clear comment. Whatever closed it - keyword or hand
- a close with no all-clear is a contract violation, reported with the
evidence.

Two modes:

- pure (default in tests): ``classify_close(events, closed_at)`` decides
  compliance from a timeline the caller supplies, so the classification
  logic runs in CI on fixtures with no network;
- live: ``--audit REPOSITORY`` reads the real tracker timeline via the
  ``gh`` CLI (the same read-only query the patrol's dedup step uses) and
  prints one verdict line per closed tracker. The live mode reports; it
  does not fail CI on historical violations (they are recorded facts,
  not gate regressions), so it exits 0 unless the query itself fails.
  It runs from the patrol workflow's "Audit closed burst trackers"
  step on every successful patrol run (landed by a workflows-capable
  lane; the runbook's Closing the Loop section carries the wired
  contract).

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


def audit_repository(repository: str) -> list[dict]:
    """Live mode: verdicts for every closed burst tracker in repository.

    One entry per closed issue matching the tracker title exactly, in
    the order the API returns them. Network reads only; nothing is
    written.
    """
    issues: list[dict] = []
    page = 0
    while True:
        page += 1
        batch = _gh_api(
            "repos/{}/issues?state=closed&per_page={}&page={}".format(
                repository, LISTING_PAGE_SIZE, page
            )
        )
        issues.extend(batch)
        if len(batch) < LISTING_PAGE_SIZE:
            break  # short page: the listing is exhausted
        if page >= LISTING_PAGE_CAP:
            raise RuntimeError(
                "closed-issue listing for {} still full at page {} "
                "(> {} items); refusing to audit a truncated read".format(
                    repository, page, LISTING_PAGE_CAP * LISTING_PAGE_SIZE
                )
            )
    verdicts = []
    for issue in issues:
        if issue.get("title") != BURST_TRACKER_TITLE:
            continue  # the listing carries every closed issue; the title is the key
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
        verdict = classify_close(
            issue_comments, issue.get("closed_at"), issue.get("state", "closed")
        )
        verdicts.append(
            {
                "number": issue["number"],
                "closed_at": issue.get("closed_at"),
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
        help="live mode: audit the repository's closed burst trackers (owner/name)",
    )
    sub.add_argument(
        "--selftest",
        action="store_true",
        help="print the pure classification verdict for a built-in fixture timeline",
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
            "burst-tracker close audit: {} closed tracker(s), {} contract violation(s)".format(
                len(verdicts), violations
            )
        )
        return 0
    print(__doc__.splitlines()[0])
    print("use --audit <owner/name> or --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())
