#!/usr/bin/env python3
r"""Close-classification rules for burst-tracker and failure-tracker closes.

The pure half of ``scripts/check_burst_tracker_closes.py`` (extracted by
issue #1043's concern split): every classification decision the close
audits make, with no network, no ``gh`` subprocess and no repository
walk - the callers supply timelines, event histories and run reads as
plain data, so the rules run in CI on fixtures with no network (the
``pure`` mode the entry script's docstring names). The functions,
constants and their docstrings are moved verbatim from the original
monolith; the entry script imports them back, and
``scripts/test_burst_close_rules.py`` carries the pure-classification
suites (the per-concern test split the same issue asks for).

Moved here (the issue's table, the "close-classification rule engine"
concern):

- the burst-tracker close rule: ``classify_close``,
  ``select_ruling_evidence``, ``select_close_events``,
  ``classify_tracker_closes``;
- the non-burst tracker-close rule: ``classify_tracker_close``,
  ``workflow_name_from_title``;
- the time helpers the rules read instants through:
  ``_parse_iso_instant``, ``_render_gap``, ``_probe_window_end``;
- the contract constants the rules key on: ``BURST_TRACKER_TITLE``,
  ``CLEAN_WINDOW_HEADING``, ``RULING_EVIDENCE_ASSOCIATIONS``,
  ``WORKFLOW_FAILURE_TITLE_PREFIX``, ``KEYWORD_CLOSE_ACTOR_SUFFIX``,
  ``POST_CLOSE_PROBE_MINUTES``.

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite, and on the
100% coverage ratchet (``.coveragerc``) through the discovery-imported
duty source (``scripts/test_coverage_ratchet_membership.py``).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

# The stable title the patrol files under (the dedup key
# workflow_failure_notify.sh check-existing-issue matches).
BURST_TRACKER_TITLE = "Workflow failure: pull_request_target startup_failure burst"

# The heading the tested clean-window-body mode renders as the first line
# of the all-clear comment. Pinning the heading (not a looser phrase)
# means only the patrol's own resolution comment counts as the all-clear.
CLEAN_WINDOW_HEADING = "## Clean window: pull_request_target startup_failure burst"

# An owner-ruling close (the #906/#945 shape, pinned by the runbook's
# dated records): a deliberate, evidence-backed non-standard close by
# the repository owner - a root-cause remedy or a detector-replay
# ruling - that the runbook rules "expected" in the audit's output
# while a close with neither an owner ruling nor an all-clear comment
# stays a violation. The GitHub API carries author association on both
# comments and events ("OWNER" for the repository owner; a bot's
# association is "CONTRIBUTOR"/"NONE"), so the ruling is read from the
# association field rather than from a hand-maintained login list: the
# #906 evidence came from clubanderson's 15:40:09Z "Fixed:" comment
# minutes before the close, and #945's from the 14:34:59Z closing
# comment one second before the close.
RULING_EVIDENCE_ASSOCIATIONS = ("OWNER", "MEMBER")

# The structured record's "unknown" counts (issue #957): a failed query
# The title prefix every auto-filed failure tracker carries (the
# scheduled-workflow-failure monitor renders "Workflow failure: <name>"
# from the failed workflow's own name, issue #993). The burst audit
# above judges ONE such title exactly; the tracker-close audit below
# judges every OTHER title under this prefix, because the keyword ban
# (the runbook's Closing the Loop bullet 3) covers "ANY PR kind" for
# ANY auto-filed issue, and the two 2026-12-12 closes (#983 by PR
# #984's keyword, #985 by PR #986's keyword) fired it with zero runs
# of either workflow at the fix SHA and no mechanical observer.
WORKFLOW_FAILURE_TITLE_PREFIX = "Workflow failure: "

# A close is keyword-shaped only when the actor login names a bot (the
# platform applies a PR-body closing keyword as the merging identity,
# which in this repository is always an app bot - kubestellar-prow[bot]
# applied #983's, hivecommons-hive[bot] applied #985's and #842's; a
# human's keyword close merges as the human). Human closes are judged
# by the same verifying-run rule below - the runbook's bullet 2 binds
# whoever closes - but the verdict line names the keyword shape only
# when the evidence says keyword (a close by a person at a keyboard can
# be an owner ruling the timeline carries).
KEYWORD_CLOSE_ACTOR_SUFFIX = "[bot]"


# The post-close probe window (issue #1024): how many minutes after
# the close instant the created-vs-close distinction reads from. The
# platform applies a PR-body closing keyword the same second the
# merge lands, so a verifying run created within this window is the
# merge-triggered run, not a coincidence; the #1001 live instance
# was created one second after its close. The probe is bounded and
# one-sided (the class docstring in the test suite carries the full
# reasoning): a settled close whose verifying run predates the close
# reads no post-close success in the window, and a slow fix whose
# first green run lands beyond the window also reads plain - the
# under-reporting direction. The one-run page is enough because the
# question is boolean (does ANY success exist in the window) and the
# run body carries the created_at the gap renders from.
POST_CLOSE_PROBE_MINUTES = 60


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
    on its timeline (the all-clear the close condition requires), or -
    the #906/#945 shape the runbook rules "expected" - when the owner
    left a ruling comment on the timeline as the close's evidence (see
    ``select_ruling_evidence``). The all-clear is not time-ordered
    against the close: the runbook's contract is that the maintainer
    closes *with that comment as the evidence*, and an all-clear that
    exists on the timeline is the evidence regardless of which second
    each event landed in. An open issue is always compliant (nothing
    to judge yet).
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
    if select_ruling_evidence(comments):
        author, created_at = select_ruling_evidence(comments)
        return {
            "compliant": True,
            "reason": (
                "owner-ruling close: the repository owner's evidence "
                "comment ({}) is on the timeline (the #906/#945 shape "
                "the runbook's dated records rule expected)".format(
                    "{} at {}".format(author, created_at or "unknown time")
                )
            ),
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


def select_ruling_evidence(comments: list[dict]) -> tuple[str, str] | None:
    """The owner-ruling evidence comment on a tracker's timeline, if any.

    The runbook rules two closes in this tap's tracker line as
    deliberate, evidence-backed non-standard closes whose audit
    VIOLATION lines are "expected" (#906's root-cause close on
    2026-12-09, #945's detector-replay close on 2026-12-10), both taken
    by the repository owner with a ruling comment on the tracker's own
    timeline as the evidence. This helper finds that evidence so
    ``classify_close`` can mark such a close compliant-with-a-recorded-
    ruling instead of a violation: an "OWNER"/"MEMBER" author
    association on any comment on the timeline (the API field; #906's
    evidence was the owner's 15:40:09Z "Fixed:" comment, #945's the
    14:34:59Z closing comment one second before the close).

    A close stays a violation without owner evidence: bot and outside
    comments (association "CONTRIBUTOR", "NONE", "FIRST_TIME_CONTRIBUTOR"
    - the shape every premature close in the class took) return ``None``
    here, so the ruling cannot be self-granted by the agent lanes that
    comment on these trackers daily.
    """
    for comment in comments:
        if comment.get("author_association") in RULING_EVIDENCE_ASSOCIATIONS:
            author = comment.get("user", {}).get("login") or "unknown author"
            return (author, comment.get("created_at") or "")
    return None


def select_close_events(events: list[dict]) -> list[dict]:
    """The ``closed`` events from a tracker's event history, in order.

    The events endpoint is the only read that carries a tracker's PAST
    closes (the issue object and the issue listing expose only the
    current state and the final ``closed_at``), so the per-close-event
    audit keys on it. Non-``closed`` events (reopens, labels, cross
    references) pass through unjudged; a non-array input reads as no
    events, which the caller's fallback handles.
    """
    if not isinstance(events, list):
        return []
    return [event for event in events if event.get("event") == "closed"]


def classify_tracker_closes(
    comments: list[dict],
    close_events: list[dict],
    state: str,
    closed_at: str | None,
) -> list[dict]:
    """One verdict per ``closed`` event on a tracker's history.

    The console-kb #4131 contract (issue #937's port into the Python
    original): every close event is judged against the same all-clear
    rule ``classify_close`` applies to the tracker's comment timeline
    (the timeline is shared by every close), so a collateral close that
    a lane later reopens keeps its violation instead of vanishing from
    the audit's read when the tracker returns to ``state=open``.

    ``closed_at`` (the listing's close timestamp) is the fallback when
    the events read returns nothing for a finally-closed tracker, so
    the audit keeps a verdict even on an event history the endpoint
    cannot serve; an open tracker with no readable close events has
    nothing to judge.

    Returns one dict per close, ``{closed_at, compliant, reason}``, in
    event order. A violation on a currently-open tracker notes the
    reopen in its reason (the state is the remediation's own signature:
    the runbook's established response to a collateral close).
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
        reason = verdict["reason"]
        if not verdict["compliant"] and state != "closed":
            reason = "{}; the tracker was reopened (state: open)".format(reason)
        if verdict["compliant"] and "owner-ruling close" in reason:
            # The ruling is read from the timeline every close on this
            # tracker is judged against, so the record names it on each
            # verdict (a reader of one line sees why it is OK).
            reason = "{} (ruling applies to every close judged on this timeline)".format(
                reason
            )
        verdicts.append(
            {
                "closed_at": close_event.get("created_at"),
                "compliant": verdict["compliant"],
                "reason": reason,
            }
        )
    return verdicts


def workflow_name_from_title(title: str) -> str | None:
    """The workflow name a ``Workflow failure:`` tracker title carries.

    Returns ``None`` for any title outside the prefix (including the
    burst tracker, whose own audit above owns it) and for a bare
    prefix. The name is the exact string the scheduled-workflow-failure
    monitor rendered from the failed workflow's ``name:`` field, so it
    maps back onto the workflow through the repository's workflow
    listing (``_workflow_file_for_name``) - the API needs the file
    name or id, not the display name, and a renamed workflow is
    reported as an unresolvable title rather than silently skipped.
    """
    if not title.startswith(WORKFLOW_FAILURE_TITLE_PREFIX):
        return None
    name = title[len(WORKFLOW_FAILURE_TITLE_PREFIX) :]
    return name or None


def classify_tracker_close(
    comments: list[dict],
    closed_at: str | None,
    state: str,
    close_actor: str | None,
    merge_commit_sha: str | None,
    verifying_runs: list[dict],
    runs_at_or_after: int | None = None,
    window_started_at_filing: bool = False,
    post_close_success: tuple[str, str] | None = None,
) -> dict:
    """Decide whether one non-burst failure-tracker close was verified.

    The rule is the runbook's Closing the Loop contract for a
    ``Workflow failure: <name>`` tracker (issue #993's enforcement
    half): the close is compliant only when a run of ``<name>``'s
    workflow **concluded success at or after the fix** - the merge
    commit the close rode, when the close is keyword-shaped (the
    platform applies a PR-body closing keyword the moment the PR
    merges, so the merge commit IS the fix SHA) - or when the owner
    left a ruling comment on the timeline (the same #906/#945 evidence
    shape the burst audit accepts). Everything else is a violation:

    - the #983/#985 shape: a close with **zero** runs of the workflow
      in the verification window - the fix landed unverified by a
      single execution and the next firing forks a fresh tracker;
    - the close that outran a still-unverified window: runs exist in
      the window but none succeeded yet (``runs_at_or_after``
      > 0 while ``verifying_runs`` is empty);
    - a close with no readable merge commit and no verifying runs is
      still a violation (the evidence gap is not an all-clear), with
      the reason naming what is missing.

    ``verifying_runs`` is the named workflow's SUCCESSFUL runs created
    in the verification window (server-side filtered; an empty list
    is a measured absence, never a short page). ``runs_at_or_after``
    is the total count of runs in the window (any conclusion) for the
    verdict's reason line; ``None`` reads as unknown and the reason
    falls back to the verifying-runs fact alone.
    ``post_close_success`` (issue #1024) is the ``(raw, parsed)``
    ``created_at`` of a success run created within the post-close
    probe window - the walk's bounded read answering "was a success
    created right after the close" - or ``None`` when the window
    holds none (a settled close, or a slow fix whose first green run
    landed beyond the probe bound). ``None`` keeps the plain
    compliant reason; a hit appends the created-after-close
    distinction with the measured gap.

    ``window_started_at_filing`` names which bound the caller read
    the window from (issue #998): ``True`` is the deliberate close's
    window, opened at the tracker's own filing instant (a run before
    the filing cannot be the verifying run of the fix that answered
    the filing); ``False`` (the default) is the keyword-shaped
    close's window, opened at the close instant - the same second the
    keyword applies the merge, so the two coincide for that shape.
    The verdict's reason lines name the window actually used, so a
    reader of one line can tell which bound judged the close.

    An open tracker is always compliant (nothing to judge), matching
    ``classify_close``.
    """
    if state != "closed":
        return {"compliant": True, "reason": "open: no close to judge"}
    # The owner-ruling escape hatch is shared with the burst audit:
    # a deliberate, evidence-backed close by the repository owner
    # (association OWNER/MEMBER on the timeline) is compliant with
    # the ruling named, whatever the run history says.
    if select_ruling_evidence(comments):
        author, created_at = select_ruling_evidence(comments)
        return {
            "compliant": True,
            "reason": (
                "owner-ruling close: the repository owner's evidence "
                "comment ({}) is on the timeline (the #906/#945 shape "
                "the runbook's dated records rule expected)".format(
                    "{} at {}".format(author, created_at or "unknown time")
                )
            ),
        }
    keyword_shaped = bool(close_actor and close_actor.endswith(KEYWORD_CLOSE_ACTOR_SUFFIX))
    actor_word = close_actor or "unknown actor"
    if keyword_shaped and merge_commit_sha:
        fix_word = "the fix merge {}".format(merge_commit_sha[:10])
    elif keyword_shaped:
        fix_word = "the fix merge (commit not readable from the close event)"
    else:
        fix_word = "the close at {}".format(closed_at or "unknown time")
    # #998: the window phrase names the bound the caller read, so a
    # deliberate close's verdict says where its verification had to
    # happen (at or after the tracker's filing) instead of reading as
    # the keyword shape's at-or-after-the-fix line.
    window_word = (
        "at or after the tracker's filing (the earliest bound the API "
        "carries for the fix - a run before the filing cannot be the "
        "verifying run of the fix that answered the filing)"
        if window_started_at_filing
        else "at or after {}"
    )
    if verifying_runs:
        success_word = (
            "at or after the tracker's filing"
            if window_started_at_filing
            else "at or after {}".format(fix_word)
        )
        reason = (
            "a run of the workflow concluded success {} ({} "
            "successful run(s) read)".format(
                success_word,
                len(verifying_runs),
            )
        )
        # The created-vs-close distinction (issue #1024, the folded
        # #1004 finding): the verifying runs are read by their
        # CURRENT conclusion, so a run created after the close is
        # invisible on the close instant and visible on every later
        # read - the #1001 shape, keyword-closed one second before
        # its verifying run existed. The verdict stays compliant (the
        # run did conclude success at or after the fix, and #1015's
        # one-sided polarity rule stays intact); what changes is what
        # the line SAYS, so a responder reading one line can tell a
        # settled verification from an outrun one without re-deriving
        # the timeline by hand. The walk's probe read answers the
        # question (the open-ended read cannot: its one run body is
        # the newest success, which postdates every historical
        # close); a probe hit past the window bound reads plain, the
        # under-reporting direction.
        close_instant = _parse_iso_instant(closed_at)
        if (
            close_instant is not None
            and post_close_success is not None
            and post_close_success[1] > close_instant
        ):
            raw_created, parsed_created = post_close_success
            gap_seconds = int(
                (
                    datetime.fromisoformat(parsed_created)
                    - datetime.fromisoformat(close_instant)
                ).total_seconds()
            )
            reason = (
                "{} - the run was created {}, after the close; "
                "the close outran its verifying run by {}".format(
                    reason,
                    raw_created,
                    _render_gap(gap_seconds),
                )
            )
        return {"compliant": True, "reason": reason}
    total_word = (
        str(runs_at_or_after) if runs_at_or_after is not None else "an unknown number of"
    )
    if runs_at_or_after:
        return {
            "compliant": False,
            "reason": (
                "closed by {} at {} with {} run(s) of the workflow "
                "{} and none concluded success; the runbook's "
                "Closing the Loop contract requires a passing run on "
                "main before the tracker closes".format(
                    actor_word,
                    closed_at or "unknown time",
                    total_word,
                    window_word.format(fix_word),
                )
            ),
        }
    if runs_at_or_after is None:
        return {
            "compliant": False,
            "reason": (
                "closed by {} at {} with an unknown number of runs of "
                "the workflow {} (the run-count read was "
                "unavailable) and no run concluded success; the "
                "runbook's Closing the Loop contract requires a "
                "passing run on main before the tracker "
                "closes".format(
                    actor_word,
                    closed_at or "unknown time",
                    window_word.format(fix_word),
                )
            ),
        }
    return {
        "compliant": False,
        "reason": (
            "closed by {} at {} with ZERO runs of the workflow "
            "{} (the fix landed unverified by a single "
            "execution; the next firing forks a fresh tracker instead "
            "of continuing this one - the #983/#985 shape, issue "
            "#993)".format(
                actor_word,
                closed_at or "unknown time",
                window_word.format(fix_word),
            )
        ),
    }


def _parse_iso_instant(text: str | None) -> str | None:
    """Parse one API ISO-8601 timestamp into a comparable canonical form.

    ``None`` or an unparseable value reads as ``None`` (the callers
    treat a missing instant as "no comparison possible" rather than
    fabricating one). The API serves ``2026-12-13T08:44:41Z``-shaped
    strings; the space-separated variant some payloads carry is
    normalized so a format difference cannot fabricate a distinction.
    """
    if not text:
        return None
    normalized = text.strip().replace(" ", "T")
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _render_gap(seconds: int) -> str:
    """Render a duration gap compactly: ``0:00:01``, ``0:07:18``.

    Hours are not zero-padded and minutes/seconds are (the
    ``timedelta`` str's ``0:00:01`` shape), pinned by
    ``VerdictReadInstantTests`` so the reason line's format cannot
    silently change.
    """
    return str(timedelta(seconds=seconds))


def _probe_window_end(close_instant: str, minutes: int) -> str:
    """The probe window's end instant, ``minutes`` after the close.

    Both bounds are rendered in the API's native ``Z``-suffixed form
    (the same form the open-ended read's ``since_iso`` carries, so
    the probe URL matches the wire contract the fixtures pin) from
    the close instant's parsed canonical form.
    """
    parsed = datetime.fromisoformat(close_instant)
    end = parsed + timedelta(minutes=minutes)
    return end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
