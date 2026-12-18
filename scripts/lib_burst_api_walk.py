#!/usr/bin/env python3
r"""GitHub API walking for the burst-tracker and failure-tracker audits.

The live-mode half of ``scripts/check_burst_tracker_closes.py``
(extracted by issue #1043's concern split): every ``gh``-subprocess
read, pagination guard and repository walk the two audits make, with
no classification logic of their own - the verdicts come from
``scripts/lib_burst_close_rules.py``'s pure functions, which this
module calls with the reads it returns. The functions, constants and
their docstrings are moved verbatim from the original monolith; the
entry script imports them back, and ``scripts/test_burst_api_walk.py``
carries the live-walk suites (the per-concern test split the same
issue asks for).

Moved here (the issue's table, the "Issue/event API walking" and
"audit orchestration" concerns - the walk, its page caps and the two
repository audits that compose it):

- the shared reader: ``_gh_api`` (the one ``gh`` subprocess touchpoint
  every read goes through) and ``_read_events_page``;
- the walks and guards: ``_walk_issue_listing``,
  ``_read_close_events``, ``list_trackers``,
  ``list_failure_trackers``;
- the run reads: ``_resolve_workflow_file``, ``_verifying_runs``,
  ``_runs_at_or_after_count``, ``_post_close_success``;
- the two audits: ``audit_repository``,
  ``audit_failure_tracker_closes``;
- the page-size/cap constants the guards key on:
  ``VERIFYING_RUNS_PAGE_SIZE``, ``WORKFLOW_LISTING_PAGE_SIZE``,
  ``LISTING_PAGE_SIZE``, ``LISTING_PAGE_CAP``,
  ``COMMENTS_PAGE_SIZE``, ``EVENTS_PAGE_SIZE``,
  ``EVENTS_PAGE_CAP``.

The classification constants this module reads (the tracker titles,
the keyword-close actor suffix, the probe minutes) stay in
``lib_burst_close_rules`` and are imported here, so the contract and
its enforcement cannot drift apart.

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite, and on the
100% coverage ratchet (``.coveragerc``) through the discovery-imported
duty source (``scripts/test_coverage_ratchet_membership.py``).
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone

from lib_burst_close_rules import (
    BURST_TRACKER_TITLE,
    KEYWORD_CLOSE_ACTOR_SUFFIX,
    POST_CLOSE_PROBE_MINUTES,
    WORKFLOW_FAILURE_TITLE_PREFIX,
    _parse_iso_instant,
    _probe_window_end,
    classify_tracker_close,
    classify_tracker_closes,
    select_close_events,
    workflow_name_from_title,
)

# The page sizes the #993 reads use. The verifying-run query passes
# the conclusion server-side (`status=success`, the same filter the
# Actions API applies for the UI's success filter) and reads ONE run
# body: an empty answer is a measured "no verifying run", and the
# server-side filter cannot be truncated the way a client-side page
# walk can (a page of successes is never mistaken for the absence of
# them). The workflow-name resolution reads one full page (a listing
# exactly full may hold the named workflow past page 1, so it is
# refused rather than judged - the truncation-polarity rule every
# other read here carries); 100 covers this repository's 23 workflows
# with the dynamic Copilot/Dependabot entries included in the count.
VERIFYING_RUNS_PAGE_SIZE = 1
WORKFLOW_LISTING_PAGE_SIZE = 100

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
    payload = json.loads(text)
    # The Actions endpoints wrap their arrays in an object
    # ({"total_count": n, "workflow_runs": [...]}, {"total_count": n,
    # "workflows": [...]}) while the issues/events endpoints return the
    # bare array; unwrap either shape so the callers read one list.
    if isinstance(payload, dict):
        for key in ("workflows", "workflow_runs"):
            if key in payload:
                return payload[key]
    return payload if isinstance(payload, list) else []


def _read_events_page(repository: str, issue_number: int, page_size: int) -> list[dict]:
    """One page of an issue's event history through the shared reader.

    ``_read_close_events`` walks only the ``closed`` events; the #993
    audit also reads the ``referenced`` events at the close instant
    (they carry the merge commit a keyword close applied on). The same
    single-page guarded read, one helper, so the page guards cannot
    drift between the two callers.
    """
    return _gh_api(
        "repos/{}/issues/{}/events?per_page={}".format(
            repository, issue_number, page_size
        )
    )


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

# Per-tracker close-event history pagination (the #937 port of the
# console-kb #4131 contract): the events endpoint
# /repos/{repo}/issues/{n}/events is the only read that carries a
# tracker's PAST closes, so the per-close-event audit keys on it, and
# that read is walked to its end with the same truncation-polarity
# rule the listing walk's cap carries - a missed close event is a
# missed verdict, so a history still full at the cap is refused loudly
# instead of audited as if complete. The closed walks measured on this
# tap's three trackers hold 9/4/12 events (mostly cross-references);
# a page size of 100 gives each tracker a one-page read today.
EVENTS_PAGE_SIZE = 100
EVENTS_PAGE_CAP = 20  # 2,000 events; measured 9/4/12 today


def _post_close_success(
    repository: str,
    workflow_file: str,
    close_instant: str,
) -> tuple[str, str] | None:
    """The first-read success run created within the post-close probe.

    Asks the named workflow for successful runs created in
    ``[close, close + POST_CLOSE_PROBE_MINUTES]`` (inclusive ends, one
    page of one run body). Returns the run's ``created_at`` as
    ``(raw, parsed)`` when the window holds a success, ``None`` when
    it does not. The read is server-side filtered like
    ``_verifying_runs`` (``status=completed&status=success``), so an
    empty answer is a measured absence, never a short page; the
    probe adds the upper bound ``created=<close>..<end>`` the
    open-ended read lacks, because the created-vs-close question is
    exactly "was a success created right after the close" - the API
    returns runs newest-first, so the open-ended read's one run body
    is today's newest success and cannot answer it.
    """
    end = _probe_window_end(close_instant, POST_CLOSE_PROBE_MINUTES)
    start = datetime.fromisoformat(close_instant).astimezone(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    runs = _gh_api(
        "repos/{}/actions/workflows/{}/runs?created={}..{}&status=completed&status=success&per_page={}".format(
            repository,
            workflow_file,
            start,
            end,
            VERIFYING_RUNS_PAGE_SIZE,
        )
    )
    if not runs:
        return None
    created = runs[0].get("created_at")
    parsed = _parse_iso_instant(created)
    if parsed is None:
        return None
    return (created, parsed)


def _walk_issue_listing(repository: str, state: str) -> list[dict]:
    """Walk one state's issue listing to its end and return its items.

    Both states matter (#937, the console-kb #4131 contract): a
    collateral-closed tracker that a lane reopens - the established
    remediation for the class this audit observes - returns to
    ``state=open`` and vanishes from the closed-only walk, taking its
    past closes with it. The walk contract (short page ends the walk,
    a still-full page at the cap fails loudly) is identical per state,
    so the open listing's polarity cannot differ from the closed one's.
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
        if page >= LISTING_PAGE_CAP:
            raise RuntimeError(
                "{state} issue listing for {repo} still full at page {page} "
                "(> {items} items); refusing to audit a truncated read".format(
                    state=state,
                    repo=repository,
                    page=page,
                    items=LISTING_PAGE_CAP * LISTING_PAGE_SIZE,
                )
            )
    return issues


def _read_close_events(repository: str, issue_number: int) -> list[dict]:
    """One tracker's close-event history, walked to its end.

    Returns the ``closed`` events only (``select_close_events``), in
    history order. A history still full at ``EVENTS_PAGE_CAP`` raises
    rather than being judged: a missed close event is a missed verdict
    (the truncation-polarity rule the listing walk and the #921
    comment guard carry, applied to the one read the per-close-event
    audit keys on).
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
        close_events.extend(select_close_events(batch))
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


def list_trackers(repository: str) -> list[dict]:
    """Every burst tracker in the repository, both listing states.

    The closed walk runs first, then the open walk, deduped by issue
    number: a close landing between the two reads puts a tracker in
    both listings, and dedup keeps it audited once (with the closed
    listing's state and ``closed_at``, which the events read then
    supersedes per close). In tracker-then-event order, the closed
    trackers keep their existing audit order; open trackers follow.
    """
    trackers: list[dict] = []
    seen: set[int] = set()
    for state in ("closed", "open"):
        for issue in _walk_issue_listing(repository, state):
            if issue.get("title") != BURST_TRACKER_TITLE:
                continue  # each listing carries every issue; the title is the key
            if issue["number"] in seen:
                continue
            seen.add(issue["number"])
            trackers.append(issue)
    return trackers


def audit_repository(repository: str) -> list[dict]:
    """Live mode: verdicts for every burst-tracker close in repository.

    One entry per close EVENT per tracker matching the title exactly
    (the #937 port of the console-kb #4131 contract): the events
    endpoint is the source of the close list, with the finally-closed
    listing ``closed_at`` as the fallback when the events read returns
    nothing. Network reads only; nothing is written.
    """
    verdicts = []
    for issue in list_trackers(repository):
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
        # author_association and the author login pass through with the
        # body: select_ruling_evidence reads them to recognize the
        # owner-ruling evidence comment (#906/#945) the API carries on
        # every comment record.
        issue_comments = [
            {
                "body": c.get("body", ""),
                "created_at": c.get("created_at"),
                "author_association": c.get("author_association", "NONE"),
                "user": c.get("user", {}),
            }
            for c in comments
        ]
        close_events = _read_close_events(repository, issue["number"])
        for verdict in classify_tracker_closes(
            issue_comments,
            close_events,
            issue.get("state", "closed"),
            issue.get("closed_at"),
        ):
            verdicts.append(
                {
                    "number": issue["number"],
                    **verdict,
                }
            )
    return verdicts


def list_failure_trackers(repository: str) -> list[dict]:
    """Every non-burst ``Workflow failure:`` tracker, both listing states.

    Issue #993's scope extension: the keyword ban covers any auto-filed
    failure tracker, but the burst audit above judges exactly one
    title. This listing walks the same two states with the same dedup
    discipline and returns every OTHER issue whose title carries the
    monitor's prefix (the burst title included in the prefix match is
    excluded here because ``audit_repository`` owns it; a renamed or
    deleted workflow's title is returned - the file resolution below
    reports it as unresolvable rather than skipping it silently).
    """
    trackers: list[dict] = []
    seen: set[int] = set()
    for state in ("closed", "open"):
        for issue in _walk_issue_listing(repository, state):
            title = issue.get("title", "")
            if not title.startswith(WORKFLOW_FAILURE_TITLE_PREFIX):
                continue
            if title == BURST_TRACKER_TITLE:
                continue  # the burst audit owns this title
            if issue["number"] in seen:
                continue
            seen.add(issue["number"])
            trackers.append(issue)
    return trackers


def _read_workflow_listing(repository: str) -> list[dict]:
    """The repository's workflow listing, one read for a whole walk.

    Issue #1121's read half: ``_resolve_workflow_file`` keys on this
    listing, and a per-tracker loop over N trackers resolved the same
    repository's identical listing N times. This helper is the single
    read a walk passes down through ``_resolve_workflow_file``'s
    ``listing`` parameter; the full-page truncation refusal stays in
    the resolver, so whatever the caller passes is guarded the same
    way the resolver's own read was.
    """
    return _gh_api(
        "repos/{}/actions/workflows?per_page={}".format(
            repository, WORKFLOW_LISTING_PAGE_SIZE
        )
    )


def _resolve_workflow_file(
    repository: str,
    workflow_name: str,
    listing: list[dict] | None = None,
) -> str | None:
    """Resolve a workflow display name to its file name via the API.

    The runs endpoint keys on the file name (or id), while the tracker
    title carries the workflow's display ``name:``. A workflow that was
    renamed or deleted after the tracker was filed resolves to
    ``None`` - the caller reports the tracker as unresolvable rather
    than skipping it (a tracker whose workflow no longer exists may
    still have been keyword-closed unverified).

    ``listing`` (issue #1121): a caller that resolves many names
    against one repository may pass the workflow listing it already
    read, so a per-tracker loop reuses one API read instead of
    re-fetching the identical listing once per tracker (the all-titles
    audit's 21 trackers were 21 identical listing reads of the same
    response, ~60s of the patrol step's serial latency). The
    truncation-polarity guard below still applies to whatever listing
    the caller passes - the cache owns repetition, not the refusal.
    """
    workflows = listing if listing is not None else _gh_api(
        "repos/{}/actions/workflows?per_page={}".format(
            repository, WORKFLOW_LISTING_PAGE_SIZE
        )
    )
    # A listing that comes back exactly full may hold the named
    # workflow past page 1; the same truncation-polarity rule the
    # listing walk carries applies (this tap holds 23 workflows today,
    # dynamic Copilot/Dependabot entries included in the count).
    if len(workflows) >= WORKFLOW_LISTING_PAGE_SIZE:
        raise RuntimeError(
            "workflow listing for {repo} returned exactly {size} items, "
            "so the named workflow may sit past page 1 and its run "
            "history cannot be resolved; raise "
            "WORKFLOW_LISTING_PAGE_SIZE before judging this tracker".format(
                repo=repository, size=WORKFLOW_LISTING_PAGE_SIZE
            )
        )
    for workflow in workflows:
        if workflow.get("name") == workflow_name:
            path = workflow.get("path") or ""
            if "/" in path:
                return path.rsplit("/", 1)[1]
            return path or None
    return None


def _verifying_runs(
    repository: str,
    workflow_file: str,
    since_iso: str,
) -> list[dict]:
    """The named workflow's successful runs created at or after ``since_iso``.

    The conclusion is filtered server-side (``status=success``), so
    the answer to the boolean compliance question (does ANY success
    exist at or after the fix) cannot be truncated by a page boundary
    the way a client-side page walk can: an empty list is a measured
    "no verifying run", not a possibly-short page. One run body
    crosses the wire (``per_page=1``); the count of ALL runs at or
    after the fix is a separate read the caller makes for the verdict
    line's reason.

    ``status=completed`` beside it (issue #1015): a run that has not
    concluded yet - the patrol's own in-flight execution, or a queued
    run - carries no conclusion, so it can never be the verifying
    success; excluding it server-side keeps an unfinished run from
    being counted as a failed verification. The live instance: the
    2026-12-13 patrol run judged #985 from inside its own execution,
    read exactly one run (itself, ``in_progress``), and printed
    "1 run(s) ... none concluded success" two seconds before that run
    concluded ``success``. The filter is one-sided by construction: a
    window holding only unfinished work still reads as no verifying
    run (the close stays a violation until a run actually concludes),
    so the exclusion can only remove false failures, never create a
    false pass.
    """
    return _gh_api(
        "repos/{}/actions/workflows/{}/runs?created={}..*&status=completed&status=success&per_page={}".format(
            repository, workflow_file, since_iso, VERIFYING_RUNS_PAGE_SIZE
        )
    )


def _runs_at_or_after_count(
    repository: str,
    workflow_file: str,
    since_iso: str,
) -> int:
    """How many runs of the named workflow exist at or after ``since_iso``.

    The server-computed ``total_count`` for the window read (the same
    one-run-body trick ``canary-run-count`` uses for its window
    count): the verdict line's reason distinguishes "zero runs at
    all" (#983/#985) from "runs exist but none succeeded" (the close
    outran a still-failing window). ``status=completed`` (issue #1015)
    keeps that reason honest the same way ``_verifying_runs``' filter
    does: a run that has not concluded yet - the patrol's own
    in-flight execution carrying this audit - is not a concluded
    failure, so it must not be counted in the "N run(s) ... none
    concluded success" line; the count joins the boolean read in
    seeing only finished work.
    """
    # ``_gh_api`` unwraps the workflow_runs array; the count is read
    # separately through gh's --jq projection to the total_count field
    # (a plain number, not an array), so this helper runs its own
    # subprocess read rather than bending the shared wrapper.
    run = subprocess.run(
        [
            "gh",
            "api",
            "repos/{}/actions/workflows/{}/runs?created={}..*&status=completed&per_page=1".format(
                repository, workflow_file, since_iso
            ),
            "--jq",
            ".total_count",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        raise RuntimeError(
            "gh api runs count for {file} failed (exit {code}): {err}".format(
                file=workflow_file,
                code=run.returncode,
                err=run.stderr.strip()[:200],
            )
        )
    text = run.stdout.strip()
    if not text:
        raise RuntimeError(
            "runs count read for {file} returned empty output".format(
                file=workflow_file
            )
        )
    try:
        return int(text)
    except ValueError:
        raise RuntimeError(
            "runs count read for {file} returned non-numeric output "
            "{out!r}".format(file=workflow_file, out=text)
        )


def audit_failure_tracker_closes(repository: str) -> list[dict]:
    """Live mode: verdicts for every non-burst failure-tracker close.

    Issue #993's enforcement half. For each ``Workflow failure: <name>``
    tracker (any title under the prefix except the burst audit's own),
    the finally-close event's actor and commit are read from the events
    endpoint (the commit is the merge SHA the keyword applied on, when
    the close is keyword-shaped; a close by a person carries no commit
    and is judged from the tracker's filing instant - issue #998: the
    close instant as that bound inverted the contract, because a close
    that follows its verifying run can never see that run), the named
    workflow's runs in the window from that instant are read, and
    ``classify_tracker_close``
    decides compliance. One verdict per tracker (the current close -
    past close events on a reopened tracker are the burst audit's
    per-close-event shape and are not re-judged here, because the
    non-burst rule keys on the fix SHA a past close's commit carried,
    which the events endpoint does not retain per event).

    Network reads only; nothing is written.

    The workflow listing is read at most ONCE for the whole walk
    (issue #1121): every tracker in the loop resolves its named
    workflow against the same repository's listing, and the
    pre-cache walk re-fetched that identical response once per
    tracker - 21 identical reads for this repository's 21 trackers,
    ~60s of the patrol step's serial API latency against its
    5-minute job timeout. The read is lazy (on the first closed
    tracker that needs a resolution, not before the loop) so a
    walk whose trackers are all open - the steady state between
    filing and verification - still performs no workflow reads at
    all, the contract the open-tracker test pins. The listing's own
    truncation-polarity refusal fires on the single read (inside
    ``_resolve_workflow_file``, which the cached listing is passed
    through to), so a full-page listing still fails loudly on the
    first tracker rather than 21 times.
    """
    verdicts = []
    workflow_listing: list[dict] | None = None
    for issue in list_failure_trackers(repository):
        workflow_name = workflow_name_from_title(issue.get("title", ""))
        if workflow_name is None:
            continue  # unreachable: the listing filter guarantees the prefix
        # The events read supplies the close actor and commit. Only the
        # tracker's close events are needed here (the current close is
        # the one whose fix the verifying runs are read against), so
        # the same walked read the burst audit uses is reused and the
        # LAST close event is taken: the listing's state and closed_at
        # name the current close, and the events walk is in history
        # order.
        close_events = _read_close_events(repository, issue["number"])
        close_event = close_events[-1] if close_events else {}
        close_actor = close_event.get("actor", {}).get("login")
        # The fix commit a keyword close rode: the platform records it
        # on the close event itself when the PR's commits carry the
        # keyword (a squash merge names the squash commit; a merge
        # commit names the PR head whose message carried it), and on
        # the referenced event at the close second otherwise (a PR-body
        # keyword: the merge commit's message references the issue).
        # A close with neither readable commit is a deliberate close,
        # judged from the tracker's filing instant (the window bound
        # below carries the #998 reasoning); classify_tracker_close
        # names the commit gap in its reason line.
        merge_commit_sha = close_event.get("commit_id")
        if not merge_commit_sha:
            events = _read_events_page(
                repository, issue["number"], EVENTS_PAGE_SIZE
            )
            if len(events) >= EVENTS_PAGE_SIZE:
                raise RuntimeError(
                    "event history for #{number} possibly truncated: "
                    "the page returned exactly {size} events, so the "
                    "referenced commit may sit past page 1; walk the "
                    "history by hand before judging this close".format(
                        number=issue["number"], size=EVENTS_PAGE_SIZE
                    )
                )
            for event in events:
                if (
                    event.get("event") == "referenced"
                    and event.get("commit_id")
                    and event.get("created_at") == close_event.get("created_at")
                ):
                    merge_commit_sha = event.get("commit_id")
                    break
        # Comments: the same single-page guarded read the burst audit
        # carries, because the owner-ruling escape hatch reads the
        # timeline (association OWNER/MEMBER).
        comments = _gh_api(
            "repos/{}/issues/{}/comments?per_page={}".format(
                repository, issue["number"], COMMENTS_PAGE_SIZE
            )
        )
        if len(comments) >= COMMENTS_PAGE_SIZE:
            raise RuntimeError(
                "comment timeline for #{number} possibly truncated: the "
                "page returned exactly {size} comments, so an owner "
                "ruling may sit past page 1; walk the timeline by hand "
                "(or raise COMMENTS_PAGE_SIZE) before judging this "
                "close".format(number=issue["number"], size=COMMENTS_PAGE_SIZE)
            )
        issue_comments = [
            {
                "body": c.get("body", ""),
                "created_at": c.get("created_at"),
                "author_association": c.get("author_association", "NONE"),
                "user": c.get("user", {}),
            }
            for c in comments
        ]
        state = issue.get("state", "closed")
        closed_at = issue.get("closed_at")
        if state != "closed":
            verdicts.append(
                {
                    "number": issue["number"],
                    # The key must be present even though an open
                    # tracker has no close instant (the CLI's verdict
                    # line formats {closed_at} unconditionally, so a
                    # missing key crashes the report loop on the first
                    # tracker left open awaiting its verifying run -
                    # the state the runbook says to leave it in).
                    "closed_at": closed_at,
                    "compliant": True,
                    "reason": "open: no close to judge",
                }
            )
            continue
        # Resolve the workflow and read its verifying runs. A tracker
        # whose workflow no longer resolves is reported as a violation
        # with the resolution gap named (never silently skipped: the
        # two #993 closes were invisible precisely because no observer
        # existed, and an unresolvable workflow is a fact a responder
        # needs, not a clean read). The listing read is lazy (#1121):
        # the first closed tracker populates the cache every later
        # tracker reuses, so an all-open walk reads no listing at all.
        if workflow_listing is None:
            workflow_listing = _read_workflow_listing(repository)
        workflow_file = _resolve_workflow_file(
            repository, workflow_name, workflow_listing
        )
        if workflow_file is None:
            verdict = {
                "compliant": False,
                "reason": (
                    "the tracker names workflow {!r}, which no longer "
                    "resolves in the repository's workflow listing "
                    "(renamed or deleted after the tracker was filed); "
                    "the close cannot be verified against run history "
                    "it names, so it is reported rather than skipped "
                    "(issue #993)".format(workflow_name)
                ),
            }
        else:
            # The at-or-after bound: the merge commit's timestamp when
            # the close is keyword-shaped with a readable commit (the
            # commit itself is not readable as an instant, but the
            # close fires the same second the merge lands, so the close
            # instant IS the merge instant for that shape); else - a
            # deliberate close, which carries no commit on the close
            # event - the tracker's OWN FILING instant. #998: the
            # close instant as the deliberate close's bound inverted
            # the contract: a close that follows its verifying run (the
            # only compliant ordering) can never see that run, because
            # the run happened before the close - #995's verified-
            # then-closed tracker read as a ZERO-runs VIOLATION on the
            # mode's first live day. The filing instant is the earliest
            # bound the API carries for the fix (a run before the
            # filing cannot be the verifying run of the fix that
            # answered the filing), so the window [filing, close] is
            # where a correct verification must have happened. A run
            # created in the close's own second still counts (the
            # inclusive ..* bound), the same second-sharing rule the
            # keyword shape keeps.
            keyword_bound = bool(
                close_actor
                and close_actor.endswith(KEYWORD_CLOSE_ACTOR_SUFFIX)
                and merge_commit_sha
            )
            since_iso = (
                (closed_at or "1970-01-01T00:00:00Z")
                if keyword_bound
                else (issue.get("created_at") or "1970-01-01T00:00:00Z")
            )
            runs = _verifying_runs(repository, workflow_file, since_iso)
            run_total = _runs_at_or_after_count(
                repository, workflow_file, since_iso
            )
            # The post-close probe (issue #1024): a bounded read of
            # successes created in [close, close + probe minutes],
            # answering whether the close outran its verifying run
            # (the #1001 shape: keyword-closed one second before the
            # merge-triggered run existed). Only a close with a
            # readable close instant can be probed; an unreadable one
            # keeps the plain reason (no fabricated gap).
            probe_result = None
            parsed_close = _parse_iso_instant(closed_at)
            if parsed_close is not None:
                probe_result = _post_close_success(
                    repository, workflow_file, parsed_close
                )
            verdict = classify_tracker_close(
                issue_comments,
                closed_at,
                state,
                close_actor,
                merge_commit_sha,
                runs,
                run_total,
                window_started_at_filing=not keyword_bound,
                post_close_success=probe_result,
            )
        verdicts.append(
            {"number": issue["number"], "closed_at": closed_at, **verdict}
        )
    return verdicts
