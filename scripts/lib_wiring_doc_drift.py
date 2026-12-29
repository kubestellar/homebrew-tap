#!/usr/bin/env python3
r"""Shared helpers for the wiring-state doc-drift suites.

Three suites pin an ``alert-canary.yml`` (or ``actionlint.yml``) wiring
claim to the workflow's actual state, in both directions: while the
workflow invokes none of a tested mode, the SLO doc and the runbook
must carry the "not yet wired" wording instead of a present-tense
coverage claim; once a wiring step lands, the not-yet wording must be
dropped in the same PR. Each suite detects the wiring act the same way
(a non-comment line of the workflow naming the mode), and each pins
its doc wording with the same whitespace-flexible re-wrap so a cosmetic
re-flow of a doc cannot fail a test.

The suites are:

- ``scripts/test_patrol_canary_wiring_doc_drift.py`` (patrol-liveness,
  #837 / PR #872)
- ``scripts/test_weekly_stale_wiring_doc_drift.py`` (weekly-liveness,
  PR #877)
- ``scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py``
  (PR-filter parity, #866)
- ``scripts/test_alert_canary_watch_wiring_doc_drift.py`` (the alert
  workflow's watch of the canary itself, #926)

Two of those three grew byte-identical copies of the helpers below,
which the jscpd ratchet (baseline 0) rejects on merge. This module is
the single home for them, following the ``lib_emit_summary`` pattern:
a sibling module under ``scripts/`` that the suites import directly,
because ``unittest_summary.sh`` discovers them with
``-s scripts``, which puts ``scripts/`` itself on ``sys.path``.
Importing a ``lib_`` module (not a ``test_`` module) keeps it out of
test discovery while keeping every user in the same directory, with no
``sys.path`` manipulation in the suites.
"""

import re
from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

# The split SLO document (issue #1256): the same one-document view for
# docs/slo.md's pages.
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DOC = slo_pages()
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
ALERT_ISSUE_WORKFLOW = (
    REPO_ROOT / ".github" / "workflows" / "scheduled-workflow-failure-issue.yml"
)
PATROL_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "startup-failure-patrol.yml"


def invocation_lines(workflow_text: str, mode_re: re.Pattern[str]) -> list[str]:
    """Return non-comment lines of ``workflow_text`` naming ``mode_re``.

    A comment-only mention of the mode would satisfy the naive regex;
    only lines that are not YAML/bash comments count as the wiring act,
    so a rename or a different wiring shape still flips the state as
    long as an executed line calls the mode.
    """
    return [
        line
        for line in workflow_text.splitlines()
        if mode_re.search(line) and not line.lstrip().startswith("#")
    ]


def reflow_safe(phrase: str) -> re.Pattern[str]:
    r"""Compile ``phrase`` to a whitespace-flexible regex.

    Words are joined with ``\s+`` so a cosmetic re-wrap of the doc that
    keeps the same wording (line breaks inside a sentence) does not
    fail the pin; any wording change still does.
    """
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


def read_wiring_state(mode_re: re.Pattern[str]) -> dict:
    """Read both docs and the alert canary, and decide the wiring state.

    Returns a dict with the two doc texts and the workflow text plus
    the boolean the suites branch on, so every wiring-state suite
    computes the state the same way (a suite that reads the files
    differently can disagree with its siblings about whether the step
    is wired). Keys: ``slo_text``, ``runbook_text``, ``canary_text``,
    ``wired``.
    """
    canary_text = ALERT_CANARY.read_text(encoding="utf-8")
    return {
        "slo_text": SLO_DOC.read_text(encoding="utf-8"),
        "runbook_text": RUNBOOK.read_text(encoding="utf-8"),
        "canary_text": canary_text,
        "wired": bool(invocation_lines(canary_text, mode_re)),
    }


def read_watch_list_state(workflow_name_re: re.Pattern[str]) -> dict:
    """Read both docs and the alert-issue workflow, decide the watch state.

    The fourth wiring-state family member (#926) does not watch a mode
    invocation in ``alert-canary.yml``; it watches the reverse
    direction - whether ``scheduled-workflow-failure-issue.yml``'s
    ``on.workflow_run.workflows:`` list names the canary. The wiring
    act is a non-comment line of that workflow's list matching
    ``workflow_name_re`` (a ``- "Name"`` entry), so a prose mention in
    the file's header comment does not count, the same
    comment-does-not-wire rule ``invocation_lines`` applies to modes.

    Returns the same shape as :func:`read_wiring_state` (keys
    ``slo_text``, ``runbook_text``, ``canary_text``, ``wired``), with
    ``canary_text`` carrying the alert-issue workflow's text - the
    file whose list decides the state.
    """
    alert_issue_text = ALERT_ISSUE_WORKFLOW.read_text(encoding="utf-8")
    return {
        "slo_text": SLO_DOC.read_text(encoding="utf-8"),
        "runbook_text": RUNBOOK.read_text(encoding="utf-8"),
        "canary_text": alert_issue_text,
        "wired": bool(invocation_lines(alert_issue_text, workflow_name_re)),
    }


def read_patrol_wiring_state(mode_re: "re.Pattern[str]") -> dict:
    """Read both docs and the patrol, and decide the wiring state.

    The fifth wiring-state family member (#1136's wiring half, the
    orphaned-step finding) reads the wiring host the same way the
    canary-side suites read ``alert-canary.yml`` - but its host is
    ``startup-failure-patrol.yml`` (the patrol, the daily scheduled
    workflow that observes the canary, loop-free by construction):
    the #1137 script-half merge landed the tested
    ``canary-liveness-count`` / ``canary-liveness-body`` modes while
    their wiring step (``Check alert canary ran in last 24h``) landed
    nowhere, and the squash-carried ``Closes #1136`` keyword closed
    the issue that held the step's spec, so the wiring state cannot
    be read from the canary or the alert-issue workflow - the patrol
    is where the step belongs. The wiring act is the same
    comment-does-not-wire rule every sibling applies: a non-comment
    line of the patrol naming ``mode_re`` (the step's
    ``workflow_failure_notify.sh canary-liveness-count`` invocation,
    wherever a future refactor moves it inside the file).

    Returns the same shape as :func:`read_wiring_state` (keys
    ``slo_text``, ``runbook_text``, ``canary_text``, ``wired``), with
    ``canary_text`` carrying the patrol workflow's text - the file
    whose steps decide the state.
    """
    patrol_text = PATROL_WORKFLOW.read_text(encoding="utf-8")
    return {
        "slo_text": SLO_DOC.read_text(encoding="utf-8"),
        "runbook_text": RUNBOOK.read_text(encoding="utf-8"),
        "canary_text": patrol_text,
        "wired": bool(invocation_lines(patrol_text, mode_re)),
    }
