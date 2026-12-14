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
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
# must never read as a clean audit, so the record's tracker/close/
# violation counts carry the literal string "unknown" (kept textual by
# the emitter's :str typing, the same rule PATROL_SUMMARY's RUN_COUNT
# carries) instead of a 0 a consumer could mistake for a measured
# empty audit.
UNKNOWN_COUNT = "unknown"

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


def _resolve_workflow_file(repository: str, workflow_name: str) -> str | None:
    """Resolve a workflow display name to its file name via the API.

    The runs endpoint keys on the file name (or id), while the tracker
    title carries the workflow's display ``name:``. A workflow that was
    renamed or deleted after the tracker was filed resolves to
    ``None`` - the caller reports the tracker as unresolvable rather
    than skipping it (a tracker whose workflow no longer exists may
    still have been keyword-closed unverified).
    """
    workflows = _gh_api(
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
    """
    verdicts = []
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
        # needs, not a clean read).
        workflow_file = _resolve_workflow_file(repository, workflow_name)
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
