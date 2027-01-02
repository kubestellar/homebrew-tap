#!/usr/bin/env python3
r"""Drift tests pinning the ``event-caller-failure-count`` watch table
to ``.github/workflows/``'s actual state, in both directions (the tap
port of console-kb#4311 / console#26039, the eight-file class after
the #1132 widening and the #1294 dispatch widening - the mcp #1716 /
marketplace #1440 sibling rules).

``scripts/startup_failure_patrol.sh`` gained the tested
``event-caller-failure-count`` mode: it counts the watch table's eight
event-triggered workflows that delegate their entire job body to a
``kubestellar/infra`` reusable at a pinned SHA (add-help-wanted,
assignment-helper, copilot-dco, feedback, label-helper, plus the two
dual-trigger callers greetings and ai-fix) whose runs
concluded ``startup_failure`` in the ``EVENT_CALLER_WINDOW_HOURS``
window (default 26h), querying the repository-wide runs endpoint with
both window bounds server-side and the watch-table name filter riding
the ``--jq`` projection. No other detector in this tap can see the
class: the alert workflow's ``workflow_run`` arm can never observe a
``startup_failure`` source (GitHub does not start the downstream run,
console-kb#3980), ``list-runs`` filters to the ``pull_request_target``
burst class by design (an EVENT-scoped filter: the projection selects
``.event == "pull_request_target"``, so a dual-trigger caller's
``issues`` runs are dropped exactly like a pure event caller's runs -
the boundary the #1132 widening corrected), the liveness table watches
``schedule:``-bearing files only, and the stuck-queued window holds
runs that never concluded. The class hit this tap on 2026-07-03 (four
runs across add-help-wanted and assignment-helper, the org-wide
permissions-reshape window console records as its #20190 instance -
and four Greetings ``issues``-event startup_failure runs in the same
June-30..July-3 window that the five-member table counted as zero),
found only by the Actions-API query the mode automates.

The mode's coverage is EXACTLY its watch table, so the table and the
workflows directory cannot be allowed to drift apart in EITHER
direction:

- a table entry whose workflow file no longer exists (deleted, or
  renamed) is a stale entry: the mode's projection counts a name
  nothing in this repository can produce;
- a workflow file that joins the class (a class event trigger plus a
  ``uses: kubestellar/infra/`` call as its only job body, no
  ``schedule:``, and not prt-only) without a table entry is
  un-enumerated: invisible to the mode exactly as it was before the
  mode existed.

This is the same both-directions pin
``scripts/test_stuck_queued_wiring_doc_drift.py`` and its family hold
for their wiring acts, applied to a watch table, and the same shape
the console port's drift suite carries (console#26039). Only the
standard library is imported (``unittest``); discovery comes from the
``test_*.py`` glob in ``scripts/unittest_summary.sh`` under
``validate-formulae.yml``, so the daily scheduled run exercises this
suite even on doc-only PRs the dorny paths filter skips.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# The per-mode split moved the watch table into
# scripts/patrol-modes/patrol_lib.sh; the extractor follows the table.
SCRIPT = REPO_ROOT / "scripts" / "patrol-modes" / "patrol_lib.sh"
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
RUNBOOK_STUB = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"

# The watch table block inside the script: from the assignment line to
# the closing single quote. Each entry line is `<file>|<name>`.
_WATCH_TABLE_RE = re.compile(
    r"^EVENT_CALLER_WATCH_TABLE='(.*?)'$", re.MULTILINE | re.DOTALL
)
_ENTRY_RE = re.compile(r"^([^|\n]+)\|([^|\n]+)$", re.MULTILINE)

# The class shape, from the workflows directory's side: an event
# trigger (issues/issue_comment/pull_request, never
# pull_request_target as the SOLE trigger, never schedule) and a
# kubestellar/infra reusable call, with no run:/actions/ steps of its
# own (the entire job body is the reusable call). The prt-only
# exclusion (the #1132 boundary correction, the mcp #1716 /
# marketplace #1440 sibling rule): a workflow carrying
# pull_request_target is burst-covered only for its
# pull_request_target-EVENT runs, because the burst projection
# selects ``.event == "pull_request_target"`` client-side - so a
# dual-trigger caller (greetings, ai-fix) is in class for its issues
# runs and must NOT be excluded, while a prt-only caller
# (pr-verifier) has no class event and stays out. The #1294 dispatch
# widening: a ``workflow_dispatch`` trigger breaks prt-only the same
# way a class event does, because a dispatched run is not
# burst-projected either (the projection selects the event, and a
# dispatch run's event is ``workflow_dispatch``) - the reasoning the
# mcp sibling's own rule documents ("a dispatch trigger produces no
# event-driven runs" is false for a file that carries
# workflow_dispatch: it produces dispatch runs), so
# copilot-automation, a pull_request_target + workflow_dispatch
# caller, is IN class for its dispatched runs and needs its table
# entry (issue #1294's second member).
#
# Trigger detection reads the ``on:`` block only (the lines from the
# top-level ``on:`` key to the first top-level key after it): a job's
# ``issues: write`` permissions line is indented like a trigger key
# and would otherwise read as one (the over-match the pre-widening
# suite never hit, because its pull_request_target exclusion fired
# first on every workflow that carries one).
_INFRA_CALL_RE = re.compile(r"uses:\s*kubestellar/infra/")
_EVENT_TRIGGER_RE = re.compile(
    r"^\s+(issues|issue_comment|pull_request):", re.MULTILINE
)
_PR_TARGET_TRIGGER_RE = re.compile(r"^\s+pull_request_target:", re.MULTILINE)
_DISPATCH_TRIGGER_RE = re.compile(r"^\s+workflow_dispatch:", re.MULTILINE)
_SCHEDULE_TRIGGER_RE = re.compile(r"^\s+schedule:", re.MULTILINE)
_RUN_OR_ACTION_STEP_RE = re.compile(r"^\s+(run:|uses: actions/)", re.MULTILINE)
_TOP_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*:")


def _on_block(text: str) -> str:
    """The ``on:`` block's own lines (top-level ``on:`` to the next
    top-level key), so trigger detection cannot over-match a
    permissions line like ``issues: write`` inside a job body."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^on:\s*(?:#.*)?$", line):
            start = i + 1
            break
    if start is None:
        return ""
    block: list[str] = []
    for line in lines[start:]:
        if _TOP_KEY_RE.match(line):
            break
        block.append(line)
    return "\n".join(block)


def _prt_only(text: str) -> bool:
    """True when ``pull_request_target`` is the workflow's only event
    trigger of the class's kind (the marketplace sibling's
    ``prTargetOnly`` rule): such a workflow's runs are all
    burst-projected, so it is the one shape the class excludes. A
    workflow that ALSO carries ``issues``/``issue_comment``/
    ``pull_request`` has class-event runs the burst projection drops,
    so it is in class, never excluded. A workflow that ALSO carries
    ``workflow_dispatch`` (the #1294 widening) has dispatched runs
    the burst projection drops the same way (a dispatch run's event
    is ``workflow_dispatch``, never ``pull_request_target``), so it
    is in class for those runs too, never excluded."""
    on_block = _on_block(text)
    return bool(_PR_TARGET_TRIGGER_RE.search(on_block)) and not bool(
        _EVENT_TRIGGER_RE.search(on_block)
    ) and not bool(_DISPATCH_TRIGGER_RE.search(on_block))


def _reflow_safe(phrase):
    """Compile ``phrase`` to a whitespace-flexible regex (the family's
    standard shape, ``lib_wiring_doc_drift.reflow_safe``): words joined
    with ``\\s+`` so a cosmetic re-wrap of the runbook that keeps the
    same wording does not fail the pin; any wording change still does.
    Kept local rather than imported so this suite reads standalone in
    a fixture tree (the same standalone-fixture discipline the shell
    suite's stub-driven cases rely on)."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The class section's opening phrase (the numbered triage step): the
# runbook is the workflow half's spec home while the step is unlanded.
_CLASS_SECTION_RE = _reflow_safe(
    "For the event-triggered reusable-caller class"
)
# The manual-only caveat: present exactly while no workflow invokes
# the mode, dropped in the same change that wires it.
_MANUAL_ONLY_RE = _reflow_safe(
    "No workflow invokes the event-caller mode yet"
)


def read_watch_table():
    """Return the watch table as a list of ``(file, name)`` tuples."""
    text = SCRIPT.read_text(encoding="utf-8")
    match = _WATCH_TABLE_RE.search(text)
    if match is None:
        return None
    return _ENTRY_RE.findall(match.group(1))


class EventCallerWatchTableDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = read_watch_table()
        cls.workflow_files = sorted(
            p.name for p in WORKFLOWS_DIR.glob("*.yml")
        )

    def test_watch_table_is_parseable(self):
        # The detector itself: the assignment must exist and parse into
        # file|name entries. A reformat of the constant must update this
        # suite in the same PR (a table the suite cannot read is a
        # table no drift check covers).
        self.assertIsNotNone(
            self.table,
            "EVENT_CALLER_WATCH_TABLE not found in "
            "scripts/patrol-modes/patrol_lib.sh; if the constant was "
            "renamed or reformatted, update "
            "scripts/test_event_caller_watch_table_doc_drift.py in "
            "the same PR",
        )
        self.assertTrue(
            len(self.table) >= 1,
            "EVENT_CALLER_WATCH_TABLE parsed to zero entries; the "
            "<file>|<name> line format must hold",
        )

    def test_every_entry_names_an_existing_class_shaped_workflow(self):
        # Direction 1: a deleted or renamed workflow file leaves a
        # stale entry - the mode's projection counts a name nothing in
        # this repository can produce. Since the #1132 widening an
        # entry MAY also carry a pull_request_target trigger beside
        # its class trigger (the dual-trigger members): the burst
        # projection covers only that trigger's EVENT runs, so the
        # entry's issues runs still need the table.
        for wf_file, wf_name in self.table:
            with self.subTest(entry=wf_file):
                path = WORKFLOWS_DIR / wf_file
                self.assertTrue(
                    path.is_file(),
                    f"watch-table entry {wf_file} names a workflow "
                    "file that no longer exists: a deleted workflow "
                    "file leaves a stale entry, and the mode's "
                    "projection counts a name nothing in this "
                    "repository can produce - remove the entry in the "
                    "same change that deletes the file",
                )
                text = path.read_text(encoding="utf-8")
                self.assertTrue(
                    _INFRA_CALL_RE.search(text),
                    f"watch-table entry {wf_file} no longer delegates "
                    "to a kubestellar/infra reusable: the class is "
                    "defined by the infra reusable call, and a "
                    "workflow that stopped delegating left the class "
                    "its entry describes",
                )
                self.assertTrue(
                    _EVENT_TRIGGER_RE.search(text)
                    or _DISPATCH_TRIGGER_RE.search(text),
                    f"watch-table entry {wf_file} no longer carries an "
                    "issues/issue_comment/pull_request event trigger "
                    "or a workflow_dispatch trigger: the class is "
                    "event-triggered, and since the #1294 widening a "
                    "dispatch trigger keeps the workflow in class for "
                    "its dispatched runs",
                )
                self.assertFalse(
                    _prt_only(text),
                    f"watch-table entry {wf_file} carries only a "
                    "pull_request_target trigger (no class event and "
                    "no workflow_dispatch): every run such a workflow "
                    "can produce is burst-projected, so the entry "
                    "double-counts the burst class and should be "
                    "removed in the same change",
                )
                self.assertFalse(
                    _SCHEDULE_TRIGGER_RE.search(text),
                    f"watch-table entry {wf_file} gained a schedule: "
                    "trigger: a scheduled workflow left the "
                    "event-triggered class its entry describes",
                )
                # The entry's name must match the workflow file's own
                # name: field, because the projection counts API names
                # - a renamed workflow silently drops out of the count
                # (the stale-entry shape, one edit earlier).
                file_name = re.search(
                    r"^name:\s*(.+)$", text, re.MULTILINE
                )
                self.assertIsNotNone(
                    file_name,
                    f"watch-table entry {wf_file}'s workflow file "
                    "carries no name: field to match against",
                )
                self.assertEqual(
                    file_name.group(1).strip(),
                    wf_name,
                    f"watch-table entry {wf_file} carries name "
                    f"{wf_name!r} but the workflow file's name: is "
                    f"{file_name.group(1).strip()!r}: the mode's --jq "
                    "projection counts API names, and a workflow "
                    "rename that does not update the table silently "
                    "drops the workflow out of the count",
                )

    def test_every_class_shaped_workflow_is_enumerated(self):
        # Direction 2: a workflow file that joins the class without a
        # table entry is un-enumerated - invisible to the mode exactly
        # as it was before the mode existed. Only files whose ENTIRE
        # job body is the infra reusable call count. The exclusion is
        # EVENT-scoped since the #1132 widening (the mcp #1716 /
        # marketplace #1440 sibling rule, ``_prt_only``): a workflow
        # carrying pull_request_target is burst-covered for its
        # pull_request_target runs ONLY (the projection selects
        # ``.event == "pull_request_target"``), so a dual-trigger
        # caller (one that also fires on issues/issue_comment/
        # pull_request) has class-event runs nothing else counts and
        # MUST land enumerated, and since the #1294 widening a
        # workflow carrying workflow_dispatch beside its
        # pull_request_target trigger (today copilot-automation.yml)
        # has dispatched runs nothing else counts and MUST land
        # enumerated too. Only a prt-ONLY caller (today
        # pr-verifier.yml) is excluded: its every run is
        # burst-projected.
        enumerated = {wf_file for wf_file, _ in self.table}
        unenumerated = []
        for name in self.workflow_files:
            if name in enumerated:
                continue
            text = (WORKFLOWS_DIR / name).read_text(encoding="utf-8")
            if (
                _INFRA_CALL_RE.search(text)
                and (
                    _EVENT_TRIGGER_RE.search(text)
                    or _DISPATCH_TRIGGER_RE.search(text)
                )
                and not _SCHEDULE_TRIGGER_RE.search(text)
                and not _prt_only(text)
                and not _RUN_OR_ACTION_STEP_RE.search(text)
            ):
                unenumerated.append(name)
        self.assertEqual(
            unenumerated,
            [],
            "workflow files that join the event-triggered "
            "reusable-caller class without a watch-table entry are "
            "invisible to the event-caller-failure-count mode exactly "
            "as they were before the mode existed; add them to "
            "EVENT_CALLER_WATCH_TABLE in "
            "scripts/patrol-modes/patrol_lib.sh in the same change "
            "that lands them. Un-enumerated: "
            f"{', '.join(unenumerated)}",
        )

    def test_watch_table_carries_exactly_eight_entries(self):
        # The count is pinned so an entry added or removed by a
        # drive-by edit surfaces in review (the both-directions pins
        # above hold the membership itself). Eight since the #1294
        # widening: the five pure event callers, the two dual-trigger
        # callers (greetings, ai-fix) and the prt-plus-dispatch caller
        # copilot-automation.
        self.assertEqual(
            len(self.table),
            8,
            "the watch table carries exactly eight entries (the "
            "eight-file class: five pure event callers, the two "
            "dual-trigger callers greetings and ai-fix, and the "
            "prt-plus-dispatch caller copilot-automation); an edit "
            "that adds or removes an entry must update this count "
            "and name its reason",
        )

    def test_dual_trigger_members_are_enumerated(self):
        # The #1132 widening's own both-directions pin: the two
        # dual-trigger callers (greetings.yml, ai-fix.yml) are IN
        # class for their issues-event runs, because the burst
        # projection's event-scoped select drops those runs - the
        # re-application of the old file-scoped exclusion (dropping
        # any workflow carrying pull_request_target) would reopen the
        # blind spot on the class's own recorded instance (Greetings'
        # four issues-event startup_failure runs, 2026-06-30 through
        # 2026-07-01, run ids 28421904595/28470488157/28484478197/
        # 28550492997, each verified zero-job).
        members = {wf_file for wf_file, _ in self.table}
        for wf_file, wf_name in (
            ("greetings.yml", "Greetings"),
            ("ai-fix.yml", "AI Fix with Copilot"),
        ):
            with self.subTest(member=wf_file):
                self.assertIn(
                    wf_file,
                    members,
                    f"{wf_file} dropped out of EVENT_CALLER_WATCH_TABLE: "
                    "it fires on issues events and delegates its whole "
                    "job body to a kubestellar/infra reusable, and the "
                    "burst projection covers only its "
                    "pull_request_target-event runs - its issues-event "
                    "startup_failure runs would be invisible to every "
                    "detector again (the #1132 blind spot)",
                )
                names = {n for _, n in self.table}
                self.assertIn(
                    wf_name,
                    names,
                    f"the watch table's entry for {wf_file} must carry "
                    f"its workflow name {wf_name!r}: the mode's --jq "
                    "projection counts API names, and a missing or "
                    "misspelled name silently drops the workflow out "
                    "of the count",
                )

    def test_dispatch_member_is_enumerated(self):
        # The #1294 widening's own both-directions pin: the
        # prt-plus-dispatch caller (copilot-automation.yml) is IN
        # class for its workflow_dispatch runs, because the burst
        # projection's event-scoped select drops every run whose
        # event is not pull_request_target - dispatched runs
        # included - and the pre-#1294 boundary treated it as
        # prt-only on the false reasoning that a dispatch trigger
        # produces no event-driven runs. No dispatched
        # copilot-automation startup_failure run exists on record
        # (event=workflow_dispatch totals 0 for the workflow), so the
        # member is preventive - the same reason the push member of
        # the same issue is proven live and this one is not.
        members = {wf_file for wf_file, _ in self.table}
        wf_file, wf_name = ("copilot-automation.yml", "Copilot PR Automation")
        self.assertIn(
            wf_file,
            members,
            f"{wf_file} dropped out of EVENT_CALLER_WATCH_TABLE: it "
            "carries a workflow_dispatch trigger beside its "
            "pull_request_target one and delegates its whole job body "
            "to a kubestellar/infra reusable, and the burst projection "
            "covers only its pull_request_target-event runs - its "
            "dispatched startup_failure runs would be invisible to "
            "every detector again (the #1294 dispatch blind spot)",
        )
        names = {n for _, n in self.table}
        self.assertIn(
            wf_name,
            names,
            f"the watch table's entry for {wf_file} must carry its "
            f"workflow name {wf_name!r}: the mode's --jq projection "
            "counts API names, and a missing or misspelled name "
            "silently drops the workflow out of the count",
        )

    def test_runbook_carries_the_class_section(self):
        # The runbook is the workflow half's spec home: the section
        # recording the class, its July 2026 instance and the by-hand
        # backstop must stay while the workflow half is unlanded.
        runbook_dir = REPO_ROOT / "runbooks" / "scheduled-workflow-failure"
        text = "\n\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted(runbook_dir.glob("*.md"))
        )
        self.assertRegex(
            text,
            _CLASS_SECTION_RE,
            "the runbook's event-caller class section (the workflow "
            "half's spec home) was dropped; the section recording the "
            "class, its July 2026 instance and the by-hand backstop "
            "must stay until the workflow half lands",
        )
        self.assertIn(
            "event-caller-failure-count",
            text,
            "the runbook no longer names the "
            "event-caller-failure-count mode; an operator triaging "
            "the class needs the tested half's name in one hop",
        )

    def test_no_workflow_invokes_the_mode_yet_and_runbook_says_so(self):
        # The wiring-state pin (the family's standard both-directions
        # shape): while no executed line of any workflow invokes the
        # mode, the runbook must carry the not-yet-wired caveat; once
        # a step lands, the caveat must be dropped in the same PR.
        invokers = []
        for name in self.workflow_files:
            for line in (WORKFLOWS_DIR / name).read_text(
                encoding="utf-8"
            ).splitlines():
                if "event-caller-failure-count" in line and not line.lstrip().startswith("#"):
                    invokers.append(name)
                    break
        runbook_dir = REPO_ROOT / "runbooks" / "scheduled-workflow-failure"
        text = "\n\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted(runbook_dir.glob("*.md"))
        )
        if invokers:
            self.assertNotRegex(
                text,
                _MANUAL_ONLY_RE,
                f"workflow(s) {', '.join(invokers)} invoke the "
                "event-caller mode but the runbook still says none "
                "does; flip the manual-only caveat to the wired state "
                "in the same change that wired the mode",
            )
        else:
            self.assertRegex(
                text,
                _MANUAL_ONLY_RE,
                "no workflow invokes event-caller-failure-count "
                "today; dropping the manual-only caveat without the "
                "wiring would let the class read as covered when only "
                "the by-hand form exists",
            )


if __name__ == "__main__":
    unittest.main()
