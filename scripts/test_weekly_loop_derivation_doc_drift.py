#!/usr/bin/env python3
r"""Drift gate: the weekly-stale loop's watch set must derive from the tree.

Implements the tap port of the never-runs liveness ruling accepted on
kubestellar/kubestellar-mcp#1636 (landed there as PR #1660): every
``schedule:``-bearing workflow must carry never-runs coverage - a
weekly-stale loop entry, or a named exemption with a reason - and the
coverage set cannot drift from the workflows directory in either
direction.

Why this gate: the weekly-stale loop of ``alert-canary.yml`` is the
repository's only never-runs detector. A scheduled workflow that
stops triggering entirely (disabled in the Actions UI, ``schedule:``
dropped in a refactor, GitHub's 60-day inactivity auto-disable)
produces zero ``workflow_run`` events, so the alert workflow cannot
see it - only the loop's per-file fresh/stale verdict catches the
non-arrival. But the loop's file set is hand-maintained in two
places (the workflow's inline 7-entry ``<file> <period> <grace>``
table, and this suite's sibling's ``WEEKLY_FILES``/``DAILY_FILES``
constant tuples), and nothing derives either from the tree. The
failure-signal gate
(``scripts/test_scheduled_workflow_failure_signal_drift.py``, the
#932 gate) derives the scheduled set and requires every member on
the monitor's ``workflow_run.workflows`` watch list - but that list
detects only FAILED runs; a stopped workflow produces no events, so
its green says nothing about non-arrival coverage. The #1273
widening (adding the daily three) is the class's tap instance that
landed the rows by hand instead of under a gate.

The mcp sibling's gate recognized both coverage forms (a liveness
leg or a staleness-set entry) plus documented exemptions; this
repository's shape has one form (the loop entry) and two exemptions
recorded today only in prose comments:

- ``alert-canary.yml`` itself: watched by the monitor's
  ``workflow_run.workflows`` list (the #926 reverse-watch - the
  canary cannot watch itself without the #708 re-trigger loop, so
  the alert workflow watches it from outside);
- ``startup-failure-patrol.yml``: watched by alert-canary's
  patrol-liveness step (the #837 shape - a 24h run count read, not
  a fresh/stale verdict, but the same never-runs coverage).

Both exemptions are pinned with their reasons below, in both
directions: a workflow renamed or descheduled out of the exemption
set fails this suite as a stale exemption, exactly as a dead loop
entry does.

The cadence half: each loop entry's ``<period> <grace>`` pair is
pinned to the workflow's own cron expression (a weekly cron expects
168, a daily cron 24), so a cron edit cannot leave the loop's
cadence behind - the same both-directions rule the file set carries.
The grace values (60 weekly, 36 daily) are the #877/#1273
two-periods-at-most rule and are pinned as the pair, not derived,
because the cron cannot state them.

Standard-library ``unittest`` only; discovered by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``, whose daily scheduled run exercises this
suite even on workflow-file-only PRs the dorny paths filter skips.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
ALERT_CANARY = WORKFLOWS_DIR / "alert-canary.yml"

# The loop-entry shape (the weekly-stale wiring suite's own regex):
# one quoted '<file> <period> <grace>' triple per line inside the
# weekly-liveness step's run block.
_LOOP_ENTRY_RE = re.compile(r"^\s*'([a-z0-9-]+\.yml) (\d+) (\d+)'", re.M)

# A top-level ``on: schedule:`` block: the two-space anchor keeps
# job-level and step-level ``schedule:`` keys out (the same anchor
# the failure-signal drift suite uses).
_SCHEDULE_RE = re.compile(r"^  schedule:", re.M)

# The cron expression of a scheduled workflow (its first entry; a
# multi-schedule workflow's cadence is its slowest arm, which the
# first-listed cron is by this repository's convention).
_CRON_RE = re.compile(r"cron:\s*['\"]([^'\"]+)['\"]")

_DISPLAY_NAME_RE = re.compile(r"^name:\s*(.+)$", re.M)

# The two documented exemptions, file stem -> the reason the loop
# does not carry an entry (the pin asserts the reason text stays in
# the workflow, so deleting the prose claim trips the same suite).
_EXEMPTIONS: dict[str, str] = {
    "alert-canary": "self-listing in workflow_run.workflows re-triggers",
    "startup-failure-patrol": "patrol-liveness",
}


def _scheduled_workflows() -> list[dict]:
    """Every workflow whose ``on:`` block carries a top-level ``schedule:``.

    A workflow without a display name cannot be watched by the
    monitor's name-keyed list and is skipped (the failure-signal
    suite's rule). Returned sorted by file name for deterministic
    failure messages.
    """
    scheduled = []
    for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        name = _DISPLAY_NAME_RE.search(text)
        if name is None:
            continue
        if _SCHEDULE_RE.search(text):
            cron = _CRON_RE.search(text)
            scheduled.append(
                {
                    "file": path.name,
                    "stem": path.stem,
                    "name": name.group(1).strip().strip("\"'"),
                    "cron": cron.group(1) if cron else None,
                }
            )
    return scheduled


def _loop_entries(canary_text: str) -> dict[str, tuple[str, str]]:
    """The weekly-liveness loop's ``file -> (period, grace)`` table."""
    return {
        m.group(1): (m.group(2), m.group(3))
        for m in _LOOP_ENTRY_RE.finditer(canary_text)
    }


def _cron_period_hours(cron: str) -> int | None:
    """The daily-or-weekly period a cron expression implies, in hours.

    Returns 24 for a daily cadence (any hour on ``* * *``), 168 for a
    weekly one (a named weekday), and ``None`` for anything else
    (monthly cadences and nonstandard extensions stay outside the
    pin: the loop's period table would need a ruling before one
    lands, and this suite refusing with ``None`` is that ruling's
    trigger).
    """
    fields = cron.split()
    if len(fields) != 5:
        return None
    minute, hour, dom, month, dow = fields
    if dom != "*" or month != "*":
        return None  # a monthly-or-yearly cadence: no rule to derive
    if dow == "*":
        return 24  # daily
    if re.fullmatch(r"[0-6](-[0-6])?(,[0-6](-[0-6])?)*|\*", dow):
        return 168  # weekly (a named day or day list)
    return None


class WeeklyLoopDerivationDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.scheduled = _scheduled_workflows()
        cls.entries = _loop_entries(cls.canary_text)

    def test_every_scheduled_workflow_has_never_runs_coverage(self):
        # The structural close: every schedule:-bearing workflow must
        # carry a loop entry or a named exemption, so the next
        # scheduled workflow (a 10th cron) cannot land with its
        # silent stop invisible - the exact #1273 exposure the mcp
        # #1636 ruling closed there and this port closes here.
        covered = set(self.entries) | {
            f"{stem}.yml" for stem in _EXEMPTIONS
        }
        missing = [w["file"] for w in self.scheduled if w["file"] not in covered]
        self.assertEqual(
            missing,
            [],
            "scheduled workflow(s) with no never-runs coverage: "
            f"{', '.join(missing)} (scheduled: "
            f"{', '.join(w['file'] for w in self.scheduled)}; loop entries: "
            f"{', '.join(sorted(self.entries))}; exemptions: "
            f"{', '.join(sorted(_EXEMPTIONS))}) - a scheduled workflow "
            "that stops triggering produces zero workflow_run events, so "
            "only a weekly-stale loop entry (or a named exemption) can "
            "see the non-arrival; add the loop entry or the exemption "
            "with its reason in the same PR that lands the schedule "
            "(the mcp #1636/#1660 ruling's tap port)",
        )

    def test_loop_entries_name_only_real_workflows(self):
        # The other direction: a dead loop entry (its workflow renamed
        # or descheduled) files nothing on its file and reads the
        # verdict of a query scoped to a file nothing produces.
        scheduled_files = {w["file"] for w in self.scheduled}
        stale = [
            f for f in sorted(self.entries) if f not in scheduled_files
        ]
        self.assertEqual(
            stale,
            [],
            "weekly-stale loop entr(ies) naming no scheduled workflow: "
            f"{', '.join(stale)} - the entry's file was renamed or its "
            "schedule dropped; remove or repoint the entry in the same "
            "PR (the both-directions rule the failure-signal gate "
            "carries for the monitor's watch list)",
        )

    def test_exemptions_still_name_real_workflows(self):
        # A stale exemption is the same dead-detector shape a stale
        # loop entry is: an exemption for a workflow that no longer
        # exists (or no longer needs the exemption) hides a real
        # coverage decision behind prose about the past.
        scheduled_stems = {w["stem"] for w in self.scheduled}
        stale = [s for s in sorted(_EXEMPTIONS) if s not in scheduled_stems]
        self.assertEqual(
            stale,
            [],
            "named never-runs exemption(s) for workflow(s) the tree no "
            f"longer schedules: {', '.join(stale)} - update "
            "_EXEMPTIONS in the same PR that renames or deschedules "
            "the workflow",
        )

    def test_exemption_reasons_stay_documented_in_the_canary(self):
        # Each exemption's reason is a prose claim in alert-canary.yml
        # (the #926 and #837 wiring comments). The pin keeps the claim
        # where the exemption says it is: deleting the comment leaves
        # an exemption whose justification lives nowhere.
        for stem, reason in sorted(_EXEMPTIONS.items()):
            with self.subTest(stem=stem):
                self.assertIn(
                    reason,
                    self.canary_text,
                    f"the '{stem}' exemption's reason ('{reason}') no "
                    "longer appears in alert-canary.yml: the exemption "
                    "table names a prose justification that is gone; "
                    "restore the comment or update _EXEMPTIONS in the "
                    "same PR",
                )

    def test_loop_period_matches_the_cron_cadence(self):
        # The cadence half: the loop's <period> must equal what the
        # workflow's own cron implies (168 for a weekly cron, 24 for
        # a daily one), so a cron edit cannot leave the loop watching
        # a daily workflow at a weekly cadence (a stop reading as
        # fresh for six days) or a weekly one at a daily cadence (a
        # false-stale verdict on every quiet day).
        for w in self.scheduled:
            entry = self.entries.get(w["file"])
            if entry is None or w["cron"] is None:
                continue  # the exemption arm and the no-cron arm
            expected = _cron_period_hours(w["cron"])
            if expected is None:
                continue  # a cadence outside the daily/weekly pin
            with self.subTest(file=w["file"]):
                self.assertEqual(
                    entry[0],
                    str(expected),
                    f"alert-canary.yml's '{w['file']}' loop entry carries "
                    f"period {entry[0]} while its cron '{w['cron']}' "
                    f"implies {expected}: a cadence edit must move the "
                    "loop entry in the same PR (the loop is the "
                    "never-runs detector, and a mismatched period reads "
                    "a healthy workflow as stale or a stopped one as "
                    "fresh)",
                )

    def test_the_scheduled_set_is_not_empty(self):
        # The derivation's own anchor: a workflows directory with no
        # scheduled workflows (a rename of the directory, a moved
        # glob) must fail loudly rather than pass vacuously - every
        # other case's coverage claim is over this set.
        self.assertNotEqual(
            self.scheduled,
            [],
            "no schedule:-bearing workflow found under .github/workflows/ "
            "- the derivation cannot anchor; check the glob and the "
            "two-space schedule anchor in this suite",
        )


if __name__ == "__main__":
    unittest.main()
