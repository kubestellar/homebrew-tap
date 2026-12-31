#!/usr/bin/env python3
r"""Drift tests pinning every canary alarm body's runbook pointer to
the split runbook's redirect stub and its target section (issue
#1211, the #1055 fix class's second through fifth members).

``alert-canary.yml`` files five tracker alarms whose ``BODY=`` lines
end with the same pointer shape: "See
runbooks/scheduled-workflow-failure.md, the <subject> section." That
file is the split runbook's redirect stub (the #1047 split kept it so
the alarm bodies' file references stay valid), and the stub's
resolution list resolved only ONE of the five pointers - the
run-that-never-starts paragraph, the member #1055 fixed - while the
event-caller pointer (landed #1112), the stranded-check pointer
(landed #1210), the finished-jobs-residue pointer (landed #1252) and
the twin-push blind-spot pointer (landed #1266)
dangled: a responder following either landed on a
page that named neither their section nor the page holding it, and
had to guess which of the four split pages to open.

This suite closes the class for the four dangling members, in both
directions, driven by one spec table (one row per pointer) rather
than one suite copy per member - the same shared-factory move
``lib_gate_doc_drift.py`` made when the actionlint gate doc-drift
family grew its second member and the jscpd ratchet (baseline 0)
rejected the near-identical copy:

- While an alarm body carries its pointer phrase, the stub must carry
  a resolution line naming BOTH the section and
  ``immediate_triage.md`` (one hop, not a search).
- The named page must actually hold the section's load-bearing
  opening sentence, so the resolution line cannot drift honest while
  its target moves in a future re-split.
- A reworded or dropped pointer trips the state-decided test (the
  rename-trip every wiring-state suite carries), so this suite
  cannot silently go stale behind a workflow edit.

The stuck alarm's pointer stays pinned by its own #1055 pair
(``test_stuck_alarm_stub_resolution_doc_drift.py`` /
``test_stuck_alarm_runbook_target_doc_drift.py``); folding that
member into this spec table would duplicate their subject, so this
suite's specs deliberately cover only the four pointers no suite
pinned (event-caller, stranded-check, finished-jobs residue,
twin-push blind spot).

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks
the file up through ``scripts/unittest_summary.sh``'s ``test_*.py``
glob, so no wiring edit is needed for these assertions to run in CI.
Multi-line phrases are pinned as whitespace-flexible regexes (the
``\s+``-joined ``reflow_safe`` helper shared by the doc-drift
suites, ``scripts/lib_wiring_doc_drift.py``) so a cosmetic re-wrap
of the stub, the runbook or the workflow cannot fail a test while
dropping or rewording the pinned phrase still trips it.
"""

import unittest
from pathlib import Path

from lib_wiring_doc_drift import reflow_safe
from lib_runbook_pages import runbook_pages

REPO_ROOT = Path(__file__).resolve().parent.parent
STUB = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"
ALERT_CANARY = (
    REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
)
TARGET_PAGE = REPO_ROOT / "runbooks" / "scheduled-workflow-failure" / "immediate_triage.md"

# One row per dangling pointer (issue #1211). Each row carries:
#   key            - the spec's short name, used in failure messages;
#   pointer        - the alarm body's ending phrase, exactly as the
#                    step's BODY= line carries it;
#   step_word      - the stub's ordinal for the section's numbered
#                    triage step ("18th"/"19th"), so a renumbering
#                    that leaves the pointer intact fails loudly;
#   class_sentence - the section's load-bearing opening on the target
#                    page: the sentence that names the class, which
#                    the resolution line's one-hop promise depends on;
#   mode_marker    - a non-comment workflow token the alarm's own step
#                    carries, so the suite fails with rename guidance
#                    if the step that owns the pointer is removed.
POINTER_SPECS = (
    {
        "key": "event-caller",
        "pointer": (
            "See runbooks/scheduled-workflow-failure.md, the "
            "event-caller class section."
        ),
        "step_word": "18th",
        "class_sentence": (
            "For the event-triggered reusable-caller class — the "
            "eight workflows that delegate their entire job body to "
            "a `kubestellar/infra` reusable at a pinned SHA"
        ),
        "mode_marker": "event-caller-failure-count",
    },
    {
        "key": "stranded-check",
        "pointer": (
            "See runbooks/scheduled-workflow-failure.md, the "
            "stranded-check class section."
        ),
        "step_word": "19th",
        "class_sentence": (
            "For the stranded-check class — a PR-gating check "
            "stranded by a cancelled `pull_request_target` run (the "
            "cross-PR cancellation defect"
        ),
        "mode_marker": "stranded-check-count",
    },
    {
        # The stuck-inprogress pointer (issue #1251's workflow half):
        # the finished-jobs residue class, the 24th numbered step -
        # the fourth member of the pointer family, added with the
        # step that carries it.
        "key": "finished-jobs residue",
        "pointer": (
            "See runbooks/scheduled-workflow-failure.md, the "
            "finished-jobs residue paragraph."
        ),
        "step_word": "24th",
        "class_sentence": (
            "For a `Workflow failure: run stuck in_progress after "
            "its jobs completed` tracker (the finished-jobs residue "
            "class, the sibling status value of step 17's "
            "run-that-never-starts class): a workflow run "
            "**started, its jobs ran and completed, and only the "
            "run-level record never closed**"
        ),
        "mode_marker": "stuck-inprogress-count",
    },
    {
        # The cancelled-failure pointer (issue #1266's workflow
        # half): the twin-push blind-spot class, the 25th numbered
        # step - the fifth member of the pointer family, added with
        # the step that carries it.
        "key": "twin-push blind-spot",
        "pointer": (
            "See runbooks/scheduled-workflow-failure.md, the "
            "twin-push blind-spot section."
        ),
        "step_word": "25th",
        "class_sentence": (
            "For a `Workflow failure: cancelled main run hiding a "
            "failing job` tracker (the twin-push blind-spot class, "
            "issue [#1266](https://github.com/kubestellar/"
            "homebrew-tap/issues/1266)): a `main` push whose CI "
            "job failed ended its run-level conclusion `cancelled`"
        ),
        "mode_marker": "cancelled-failure-count",
    },
    {
        # The push-dispatch pointer (issue #1294's workflow half):
        # the push/dispatch startup_failure class, the 27th numbered
        # step - the sixth member of the pointer family, added with
        # the step that carries it.
        "key": "push/dispatch",
        "pointer": (
            "See runbooks/scheduled-workflow-failure.md, the "
            "push/dispatch class section."
        ),
        "step_word": "27th",
        "class_sentence": (
            "For a `Workflow failure: push or dispatched run that "
            "never started` tracker (the push/dispatch "
            "startup_failure class, issue [#1294](https://"
            "github.com/kubestellar/homebrew-tap/issues/1294)'s "
            "workflow half): a run whose event is `push` or "
            "`workflow_dispatch`"
        ),
        "mode_marker": "push-dispatch-failure-count",
    },
)


class CanaryAlarmPointerStubResolutionDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub_text = STUB.read_text(encoding="utf-8")
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.target_text = TARGET_PAGE.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # The state the suite branches on: the alarm bodies' pointers.
    # ------------------------------------------------------------------
    def test_pointer_states_are_decided_not_assumed(self):
        # Every spec's pointer phrase must still be carried by an
        # alarm body in alert-canary.yml. A rewording of an alarm
        # body (for example repointing it at the split page's exact
        # anchor) trips here rather than silently disarming that
        # spec's resolution pins: the phrase is the pointer whose
        # landing page the rest of this suite guarantees, and a
        # renamed pointer must update its POINTER_SPECS row in the
        # same PR - the same rename-trip contract the wiring-state
        # suites carry.
        for spec in POINTER_SPECS:
            with self.subTest(pointer=spec["key"]):
                self.assertRegex(
                    self.canary_text,
                    reflow_safe(spec["pointer"]),
                    f"alert-canary.yml's {spec['key']} alarm body no "
                    f"longer carries the {spec['pointer']!r} pointer; "
                    "if the body was reworded (for example repointed "
                    "at the split runbook's exact page), update its "
                    "POINTER_SPECS row in "
                    "scripts/test_alarm_pointer_stub_resolution_doc_drift.py "
                    "in the same PR",
                )
                # The alarm's own step must still exist: the mode
                # token is the machinery behind the pointer, and a
                # removed step leaves the spec pinning a pointer no
                # workflow carries.
                self.assertIn(
                    spec["mode_marker"],
                    self.canary_text,
                    f"alert-canary.yml no longer references "
                    f"{spec['mode_marker']}; if the "
                    f"{spec['key']} step or mode was renamed, update "
                    "its POINTER_SPECS row in "
                    "scripts/test_alarm_pointer_stub_resolution_doc_drift.py "
                    "in the same PR",
                )

    # ------------------------------------------------------------------
    # The pin: while a pointer exists, the stub resolves it.
    # ------------------------------------------------------------------
    def test_stub_resolves_every_pointer_to_its_page(self):
        # The stub is each alarm body's landing page; a responder
        # scanning it must see their subject AND the page that holds
        # it. Before this suite's subject landed the stub named
        # neither section - the pointer resolved only for a reader
        # who already knew the split's shape (the exact #1055
        # finding on the stuck member).
        for spec in POINTER_SPECS:
            with self.subTest(pointer=spec["key"]):
                self.assertRegex(
                    self.stub_text,
                    reflow_safe(
                        f"the {spec['key']} class section (the "
                        f"{spec['key']} alarm body's pointer"
                    ),
                    f"the {spec['key']} alarm body's pointer lands on "
                    "the split runbook's redirect stub, but the stub "
                    f"carries no line resolving the {spec['key']} "
                    "class section to the page that holds it; a "
                    "responder following the alarm body must guess "
                    "which of the four split pages to open (issue "
                    "#1211, the #1055 fix class)",
                )
                self.assertRegex(
                    self.stub_text,
                    reflow_safe(
                        f"its {spec['step_word']} numbered step"
                    ),
                    f"the stub's {spec['key']} resolution does not "
                    f"name the {spec['step_word']} numbered triage "
                    "step; the resolution must carry the ordinal so a "
                    "renumbering of immediate_triage.md fails here "
                    "in the same run as the stub edit that should "
                    "have updated it",
                )
                self.assertIn(
                    "immediate_triage.md",
                    self.stub_text,
                    "the stub's resolution list no longer names "
                    "immediate_triage.md; a responder cannot reach "
                    "the class sections in one hop",
                )

    def test_resolved_page_holds_every_section(self):
        # The resolution lines are only honest while the page they
        # name carries the sections the pointers promise: each
        # section's load-bearing class sentence must be findable on
        # immediate_triage.md. If a section moves (a future
        # re-split), this trips in the same run as the stub edit
        # that should have updated the resolution line.
        for spec in POINTER_SPECS:
            with self.subTest(pointer=spec["key"]):
                self.assertRegex(
                    self.target_text,
                    reflow_safe(spec["class_sentence"]),
                    f"the stub resolves the {spec['key']} class "
                    "section to immediate_triage.md, but that page "
                    "does not carry the section's class sentence; if "
                    "the section moved, update the stub's resolution "
                    "line and the POINTER_SPECS row in the same PR",
                )


if __name__ == "__main__":
    unittest.main()
