#!/usr/bin/env python3
"""Drift tests for the ``pull_request_target`` ``startup_failure`` burst
incident-class section of ``runbooks/scheduled-workflow-failure.md``.

The incident-class section (first observed 2026-12-04 on PR #807) pins a
set of repository-verifiable facts about the burst class and about the
alert that does *not* cover it:

1. The four workflows the section names as ``pull_request_target``-
   triggered (``pr-verifier.yml``, ``greetings.yml``, ``ai-fix.yml``,
   ``copilot-automation.yml``) all exist and still carry that trigger,
   and no *other* workflow does — a workflow added to (or removed from)
   the trigger changes the burst signature the section describes.
2. ``scheduled-workflow-failure-issue.yml`` still gates on
   ``conclusion == 'failure'`` only and still watches none of the four,
   which is the factual basis of the section's patrol-not-arm claim (the
   alert workflow's arm can never see this class; the detector is the
   separately landed ``startup-failure-patrol.yml``). The patrol workflow
   itself must exist, run on a ``schedule:`` trigger, and invoke
   ``scripts/startup_failure_patrol.sh``, the tested half of the
   detector, so a deleted or unwired patrol fails here rather than
   silently reopening the pre-patrol blindness.
3. The section heading and the links that point at it from
   ``docs/slo.md``, ``README.md`` and the runbook's own header/Notes
   lines stay in sync — the anchor is cross-referenced from four places,
   and a rename silently breaks all four.
4. The recurrence record ("The day did not stop there") pins the
   all-day shape of the 2026-12-04 event (22/22 runs, five branches,
   still failing at 12:44Z) and the escalation decision that shape
   forces (the criterion in response step 4 was crossed; the only viable
   detector is a scheduled Actions-API patrol, per the console-kb#3980
   constraint). A doc that regresses to "short transient" framing, or
   proposes a watch-list arm that provably cannot fire, fails here.

These tests exist so the docs and the files they describe cannot drift
apart silently: if any pinned fact changes, the docs and these tests
must change together in the same PR.

Written as a standalone ``unittest`` module (no third-party
dependencies, same discipline as
``scripts/test_scheduled_workflow_failure_issue_invariants.py``) so it
is discovered by ``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml``.
"""

import re
import unittest
from pathlib import Path


# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
SLO_DOC = slo_pages()
README = REPO_ROOT / "README.md"
ALERT_WORKFLOW = WORKFLOWS_DIR / "scheduled-workflow-failure-issue.yml"

# The exact heading the incident-class section uses. The GitHub anchor
# generated from it is cross-linked from docs/slo.md, README.md and the
# runbook's own header/Notes lines; every consumer must agree on it.
SECTION_HEADING = (
    "## Incident class: correlated `startup_failure` bursts on "
    "`pull_request_target` workflows"
)
# The split runbook (issue #1047) moved the section to its own page,
# so external links point at the page itself; the anchor form below is
# the historical single-file shape the runbook's own cross-references
# still pin (they must move to the page link in the same PR that
# renames or re-splits the section).
SECTION_ANCHOR = "scheduled-workflow-failure/incident_class_correlated.md"
SECTION_HEADING_ANCHOR = (
    "#incident-class-correlated-startup_failure-bursts-on-"
    "pull_request_target-workflows"
)

# The four workflows the section names. pr-verifier.yml is self-contained
# (no reusable-workflow call since #463); the other three call pinned
# kubestellar/infra reusable workflows. The section's not-a-local-defect
# argument leans on exactly this mixed population.
PR_TARGET_WORKFLOW_FILES = (
    "pr-verifier.yml",
    "greetings.yml",
    "ai-fix.yml",
    "copilot-automation.yml",
)

# `pull_request_target:` at exactly two spaces of indentation = a trigger
# key under `on:`, not a nested `types:` entry.
_PR_TARGET_TRIGGER_RE = re.compile(r"^  pull_request_target:", re.MULTILINE)
# `  schedule:` at the same trigger-key indentation (used to assert the
# patrol workflow keeps a schedule trigger).
_SCHEDULE_TRIGGER_RE = re.compile(r"^  schedule:", re.MULTILINE)

# The recurrence record for the 2026-12-04 event. The observed-instance
# table alone describes only the first hour (five runs on one branch);
# the record underneath it carries the all-day facts and is the part an
# operator reads to size the outage and decide on escalation.
RECURRENCE_HEADING = "#### The day did not stop there (recurrence record)"
RECURRENCE_COUNT_CLAIM = "**22 of 22 runs, zero successes**"
RECURRENCE_LAST_OBSERVED = "12:44:26Z"
# The constraint proven in kubestellar/console-kb#3980: a workflow_run
# arm cannot observe a startup_failure source run. Any proposal in this
# repo's docs must be the scheduled Actions-API patrol, not the arm.
ARM_CANNOT_FIRE_WARNING = "cannot observe a source run that\n   concluded `startup_failure`"
PATROL_PROPOSAL = "scheduled Actions-API patrol"


def _workflow_names_in_watch_list(alert_text: str) -> list[str]:
    """Return the workflow names listed under on.workflow_run.workflows.

    Mirrors the parsing contract of
    test_scheduled_workflow_failure_issue_invariants.py (a run of
    `      - "<name>"` lines terminated by the first non-list line).
    """
    block = re.search(
        r"^\s*workflows:\s*\n((?:\s+-\s+\"[^\"]+\"\s*\n)+)",
        alert_text,
        re.MULTILINE,
    )
    if block is None:
        return []
    return re.findall(r'^\s*-\s+"([^"]+)"\s*$', block.group(1), re.MULTILINE)


class PrTargetStartupFailureDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.alert_text = ALERT_WORKFLOW.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.readme_text = README.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The named workflows still match reality.
    # ------------------------------------------------------------------
    def test_named_pr_target_workflows_exist(self):
        for name in PR_TARGET_WORKFLOW_FILES:
            with self.subTest(workflow=name):
                self.assertTrue(
                    (WORKFLOWS_DIR / name).is_file(),
                    f"the incident-class section names {name}, but it does "
                    "not exist in .github/workflows/ — update the section "
                    "(and its observed-instance table) in the same PR",
                )

    def test_named_workflows_still_trigger_on_pr_target(self):
        for name in PR_TARGET_WORKFLOW_FILES:
            with self.subTest(workflow=name):
                text = (WORKFLOWS_DIR / name).read_text(encoding="utf-8")
                self.assertRegex(
                    text,
                    _PR_TARGET_TRIGGER_RE,
                    f"{name} no longer triggers on pull_request_target; "
                    "the incident-class section's burst signature (all "
                    "`pull_request_target` workflows failing together) "
                    "no longer describes this repository",
                )

    def test_no_other_workflow_triggers_on_pr_target(self):
        others = sorted(
            path.name
            for path in WORKFLOWS_DIR.glob("*.yml")
            if path.name not in PR_TARGET_WORKFLOW_FILES
            and _PR_TARGET_TRIGGER_RE.search(
                path.read_text(encoding="utf-8")
            )
        )
        self.assertEqual(
            others,
            [],
            "workflows beyond the four the incident-class section names "
            f"now trigger on pull_request_target: {others}. The burst "
            "signature the section documents has changed — update the "
            "section and PR_TARGET_WORKFLOW_FILES together",
        )

    def test_pr_verifier_is_self_contained(self):
        # The section's not-a-local-defect argument leans on pr-verifier
        # being self-contained (no reusable-workflow call since #463): a
        # workflow that calls no reusable workflow cannot fail because a
        # reusable-workflow pin broke. If this ever regresses, the
        # argument needs re-deriving, not just the file list.
        text = (WORKFLOWS_DIR / "pr-verifier.yml").read_text(encoding="utf-8")
        self.assertNotRegex(
            text,
            r"^\s*uses:\s*\S+/\.github/workflows/",
            re.MULTILINE,
        )

    # ------------------------------------------------------------------
    # 2. The "not covered by any alert" claim stays true.
    # ------------------------------------------------------------------
    def test_alert_gate_still_excludes_startup_failure(self):
        # The arm constraint (console-kb#3980) is why the patrol exists:
        # the alert workflow's workflow_run gate can never observe a
        # startup_failure source run. If this gate ever admits
        # startup_failure, the arm-provably-cannot-fire reasoning in the
        # runbook and docs/slo.md is stale and must be re-derived.
        self.assertIn(
            "github.event.workflow_run.conclusion == 'failure'",
            self.alert_text,
            "scheduled-workflow-failure-issue.yml no longer gates on "
            "conclusion == 'failure' only — if it now admits "
            "startup_failure, the arm-cannot-fire constraint the "
            "patrol exists for has been overturned and the runbook "
            "must be re-derived in the same change",
        )

    def test_patrol_workflow_exists(self):
        # The detector the response ladder proposes. Deleting it (or
        # renaming the file) reopens the pre-patrol blindness the
        # incident-class section records; the runbook, docs/slo.md and
        # README all say it landed.
        self.assertTrue(
            (WORKFLOWS_DIR / "startup-failure-patrol.yml").is_file(),
            "startup-failure-patrol.yml does not exist: the "
            "incident-class section, docs/slo.md and README.md all "
            "record the patrol as landed; deleting it silently "
            "reopens the unalerted gap they describe",
        )

    def test_patrol_workflow_is_scheduled(self):
        patrol_text = (WORKFLOWS_DIR / "startup-failure-patrol.yml").read_text(
            encoding="utf-8"
        )
        self.assertRegex(
            patrol_text,
            _SCHEDULE_TRIGGER_RE,
            "startup-failure-patrol.yml no longer carries a schedule: "
            "trigger; a workflow_dispatch-only patrol never runs on "
            "its own and the burst class is unalerted again",
        )

    def test_patrol_workflow_invokes_the_tested_script(self):
        patrol_text = (WORKFLOWS_DIR / "startup-failure-patrol.yml").read_text(
            encoding="utf-8"
        )
        for mode in ("list-runs", "patrol-body", "patrol-summary"):
            with self.subTest(mode=mode):
                self.assertIn(
                    f"scripts/startup_failure_patrol.sh {mode}",
                    patrol_text,
                    f"scripts/startup_failure_patrol.sh {mode} is no "
                    "longer invoked by startup-failure-patrol.yml: the "
                    "workflow is drifting away from its regression-"
                    "tested half (the startup_failure_patrol.*.test.sh family parts, issue #1213)",
                )

    def test_patrol_workflow_wires_the_summary_step(self):
        # The patrol-summary record is only a live observability record
        # while an if: always() step invokes it (#839 item 4): without
        # the step, grep-ing PATROL_SUMMARY: across a patrol run's log
        # finds nothing and a silently skipped or failed patrol leaves
        # no grep-able outcome behind. The mode assertion above only
        # pins that the string appears somewhere in the workflow text;
        # this one pins the step-level wiring (if: always() plus the
        # outcome-keyed PATROL_STATUS expression) so a refactor that
        # drops the step, or rewires it to skip on failure, fails here.
        patrol_text = (WORKFLOWS_DIR / "startup-failure-patrol.yml").read_text(
            encoding="utf-8"
        )
        # The summary step must run on every exit path: a dead query
        # (steps.list.outcome == 'failure') still emits its record.
        self.assertRegex(
            patrol_text,
            r"- name: Emit patrol CI-observability summary\n"
            r"(?:\s*#[^\n]*\n)*"
            r"\s*if: always\(\)\n",
            "startup-failure-patrol.yml's patrol-summary step must be "
            "an if: always() step: without it a failed list query "
            "skips the record and the patrol's own outcome is "
            "invisible in the job log",
        )
        # PATROL_STATUS must key on the list step's outcome, never on
        # run_count alone: the list step's `grep -c . || true` writes
        # run_count=0 even when the query fails, so keying on the count
        # would read a dead query as a clean window (the exact reading
        # the record exists to prevent, #839).
        self.assertIn(
            "steps.list.outcome == 'success'",
            patrol_text,
            "PATROL_STATUS must be derived from steps.list.outcome: "
            "steps.list.outputs.run_count is set even when the query "
            "fails, so keying the status on the count alone reads a "
            "dead query as a clean window",
        )

    def test_patrol_regression_test_exists(self):
        # The family parts carry the split coverage (issue #1213): the
        # list-runs part holds the query/lookback/body assertions the
        # original single file carried.
        self.assertTrue(
            (REPO_ROOT / "scripts" / "test_startup_failure_patrol.list-runs.sh").is_file(),
            "scripts/test_startup_failure_patrol.list-runs.sh does not exist: "
            "the patrol's query, lookback filter and body rendering "
            "have lost their regression coverage",
        )

    def test_alert_watch_list_has_no_pr_target_workflow(self):
        watched = _workflow_names_in_watch_list(self.alert_text)
        for name in ("PR Verifier", "Greetings", "AI Fix with Copilot",
                     "Copilot PR Automation"):
            with self.subTest(workflow=name):
                self.assertNotIn(
                    name,
                    watched,
                    f"scheduled-workflow-failure-issue.yml now watches "
                    f"{name!r} — the incident-class section's and "
                    "docs/slo.md's not-covered claims are stale; update "
                    "them in the same change",
                )

    # ------------------------------------------------------------------
    # 3. Every cross-reference to the section stays intact.
    # ------------------------------------------------------------------
    def test_section_heading_exists(self):
        self.assertIn(
            SECTION_HEADING,
            self.runbook_text,
            "the incident-class section heading was renamed; every anchor "
            "that points at it (docs/slo.md, README.md, the runbook's own "
            "header and Notes lines, and this test) must be updated in "
            "the same PR",
        )

    def test_slo_doc_links_the_section_anchor(self):
        self.assertIn(
            SECTION_ANCHOR,
            self.slo_text,
            "docs/slo.md no longer links the incident-class anchor — its "
            "alert-coverage-gap entry would point nowhere",
        )

    def test_readme_links_the_section_anchor(self):
        self.assertIn(
            SECTION_ANCHOR,
            self.readme_text,
            "README.md no longer links the incident-class anchor from its "
            "runbook index row",
        )

    def test_runbook_header_and_notes_link_the_section(self):
        # The runbook's own "Applies to" line and Notes section both
        # point at the section. Since the #1047 split, both use the
        # page link (./incident_class_correlated.md from the index
        # page; the split section's own file is the target).
        self.assertGreaterEqual(
            self.runbook_text.count("](./incident_class_correlated.md)"),
            3,
            "the runbook's header/Notes cross-references to the "
            "incident-class section changed — they are the discovery path "
            "from the auto-filed-issue workflow to the burst guidance",
        )

    # ------------------------------------------------------------------
    # 4. The all-day recurrence record stays intact.
    # ------------------------------------------------------------------
    def test_recurrence_record_section_exists(self):
        self.assertIn(
            RECURRENCE_HEADING,
            self.runbook_text,
            "the recurrence record subsection was renamed or removed; the "
            "observed-instance table alone describes only the first hour "
            "of the 2026-12-04 event, and docs/slo.md's gap entry cites "
            "the all-day shape — keep them in the same PR",
        )

    def test_recurrence_record_pins_all_day_count(self):
        self.assertIn(
            RECURRENCE_COUNT_CLAIM,
            self.runbook_text,
            "the 22-of-22 all-day count is no longer pinned in the "
            "runbook; if the count changed (new runs verified on a later "
            "audit), update the record and this constant together rather "
            "than dropping the count",
        )

    def test_recurrence_record_pins_last_observed_time(self):
        self.assertIn(
            RECURRENCE_LAST_OBSERVED,
            self.runbook_text,
            "the last-observed timestamp of the 2026-12-04 event is no "
            "longer pinned; the record's 'through at least' bound is what "
            "makes the duration claim decidable — update it and this "
            "constant together",
        )

    def test_response_names_the_sibling_check_as_discriminator(self):
        # The response ladder's step 3 test ("later, different PR") was
        # true all day on 2026-12-04 while the sibling check was false in
        # every sibling; the runbook must keep saying the sibling check,
        # not the recurrence count, is the discriminator.
        self.assertIn(
            "the sibling check is the discriminator,\n   not the recurrence count",
            self.runbook_text,
            "the runbook no longer states that the sibling check (not the "
            "recurrence count) is the external-vs-repo-local "
            "discriminator; on 2026-12-04 recurrence alone would have "
            "misclassified an org-wide external outage as repo-local",
        )

    def test_response_step4_records_crossed_criterion(self):
        self.assertIn(
            "**The 2026-12-04 event crossed this criterion**",
            self.runbook_text,
            "response step 4 no longer records that the 2026-12-04 event "
            "crossed the escalation criterion; the full-day 100%-failure "
            "shape is the documented instance of 'materially delays PR "
            "processing' and the trigger for the patrol proposal",
        )

    def test_response_step4_warns_arm_cannot_fire(self):
        self.assertIn(
            ARM_CANNOT_FIRE_WARNING,
            self.runbook_text,
            "the runbook's detection proposal no longer carries the "
            "console-kb#3980 constraint that a workflow_run arm can "
            "never observe a startup_failure source run; without it a "
            "reader will propose the arm and it will silently never fire",
        )

    def test_response_step4_proposes_the_patrol(self):
        self.assertIn(
            PATROL_PROPOSAL,
            self.runbook_text,
            "the runbook's detection proposal no longer names the "
            "scheduled Actions-API patrol as the only viable detector; "
            "the arm alternative is proven dead (console-kb#3980)",
        )

    def test_slo_doc_carries_the_all_day_shape(self):
        # docs/slo.md's alert-coverage-gap entry must describe the same
        # event shape the runbook records, not the first-hour version.
        self.assertIn(
            "22 of 22 in this repository",
            self.slo_text,
            "docs/slo.md's alert-coverage-gap entry no longer carries the "
            "all-day (22/22) shape of the 2026-12-04 event; it and the "
            "runbook's recurrence record must agree",
        )

    def test_slo_doc_warns_arm_cannot_fire(self):
        self.assertIn(
            "can never observe these runs",
            self.slo_text,
            "docs/slo.md's alert-coverage-gap entry no longer warns that "
            "a workflow_run arm cannot observe startup_failure runs; "
            "without the constraint a reader will conclude the existing "
            "alert workflow only needs a watch-list addition",
        )


if __name__ == "__main__":
    unittest.main()
