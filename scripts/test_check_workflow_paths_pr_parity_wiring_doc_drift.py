#!/usr/bin/env python3
r"""Drift tests pinning the PR-filter-parity gate's coverage claims to
``actionlint.yml``'s actual wiring state.

PR #866 landed the script and docs half of the parity gate
(``scripts/check_workflow_paths.py --pr-filter-parity`` plus its
``docs/slo.md`` bullet and the failure runbook's triage step 11) while
the workflow half could not land: the ``workflow-paths`` job of
``actionlint.yml`` still runs only the path-filter, job-timeout and
action-pin gates, so no CI step passes the mode flag. In that state
the docs must not read as live CI coverage - the runbook's step 11
originally said the job "runs
``scripts/check_workflow_paths.py --pr-filter-parity``", and a
maintainer triaging a red ``path filters cover invoked files`` run
would look for a parity banner that cannot appear. The wiring also
matters for detection itself: the unittest arm that runs the mode
(``test_repo_workflows_pass_parity_today``) is gated by
``validate-formulae.yml``'s dorny filter, which does not match a
workflow-file-only PR - the exact PR shape that produces the drift -
so until the ``workflow-paths`` step lands, the only live catch for
that shape is a local or scheduled run.

These tests hold both docs to the pending-wiring convention, in both
directions (the same shape
``scripts/test_weekly_stale_wiring_doc_drift.py`` established and
``scripts/test_patrol_canary_wiring_doc_drift.py`` follows):

- while no executed line of ``actionlint.yml`` invokes the mode, the
  SLO bullet must carry the not-yet-invoked wording and the runbook's
  step 11 must state where the mode actually runs;
- once a step that passes ``--pr-filter-parity`` exists in
  ``actionlint.yml``, the not-yet wording must be dropped in the same
  PR that lands it.

Detection is deliberately on the wiring act, a non-comment line of
the workflow carrying the mode flag, not on step names or env-var
names, so any wiring shape that invokes the mode flips the state.

Both doc pins are anchored to the parity entry's own subject on
BOTH sides of the flip (#884): the un-anchored wired-branch pin
matched the CANARY_SUMMARY entry's identical pending clause while
that step is still genuinely unwired (#837), so the suite failed the
day the parity wiring landed even though the parity bullet itself
had flipped correctly.

Only the standard library is used; the daily ``validate-formulae``
run discovers this module through the same ``test_*.py`` glob as
every other scripts/ suite, so it runs even on doc-only PRs that
the dorny path filter skips.
"""

import re
import unittest
from pathlib import Path

_MODE_FLAG_RE = re.compile(r"--pr-filter-parity\b")
# The wiring act: a step in actionlint.yml must pass this mode flag. A
# comment-only mention would satisfy the naive regex; the filter
# below keeps only lines that are not YAML/bash comments.

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

RUNBOOK = runbook_pages()
_HERE = Path(__file__).resolve().parent
SLO_DOC = _HERE.parent / "docs" / "slo.md"
ACTIONLINT = _HERE.parent / ".github" / "workflows" / "actionlint.yml"


def _invocation_lines(workflow_text: str) -> list[str]:
    """Non-comment lines of ``workflow_text`` that pass the mode flag."""
    hits = []
    for line in workflow_text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if _MODE_FLAG_RE.search(line):
            hits.append(line)
    return hits


# The not-yet-wired convention wording, pinned as whitespace-flexible
# regexes so a cosmetic re-wrap keeps the same meaning and must not
# fail these tests. ``_reflow_safe`` joins the phrase's words with
# ``\\s+`` after escaping each one.
def _reflow_safe(phrase: str) -> re.Pattern[str]:
    joined = r"\s+".join(re.escape(word) for word in phrase.split())
    return re.compile(joined)


# Both SLO pins are anchored to the parity-gate entry's own subject
# (the `actionlint.yml` workflow-paths job) so a false result from
# another entry's pending clause is impossible in either wiring
# state: the CANARY_SUMMARY and weekly-stale entries of docs/slo.md
# carry near-identical "The mode is not yet invoked by any workflow"
# wording while their own steps stay unwired (patrol-canary #837;
# canary-summary), and the
# un-anchored wired-branch regex tripped on exactly that wording the
# day the parity wiring landed (#884: the mode was wired, the parity
# bullet dropped its clause, and the suite still failed on the
# canary-summary entry's clause five headings away). Each pin must
# pair the clause with the parity entry's own subject, not just any
# "not yet invoked" sentence in the document.
SLO_PENDING_RE = _reflow_safe(
    "The mode is not yet invoked by any workflow**: `actionlint.yml`'s"
)
SLO_PARITY_CLAUSE_RE = SLO_PENDING_RE

# The runbook's pins are anchored the same way: the unwired wording
# the step-10 entry carried named the `workflow-paths` job of
# `actionlint` as where the mode does NOT run, and the wired-branch
# pin pairs the pending clause with that subject so the patrol-canary
# section's "the step is not yet wired into `alert-canary.yml`"
# phrase (correct while #837's step is pending) cannot satisfy or
# trip either branch. The reflow-safe words below are the pre-#883
# step-10 sentence verbatim.
RUNBOOK_PENDING_RE = _reflow_safe(
    "the mode is not yet wired into the "
    "`workflow-paths` job of `actionlint`"
)

# The pre-correction live-coverage claim in the runbook's step 11,
# whose reappearance while the mode is unwired is the exact drift
# these tests exist to catch.
RUNBOOK_LIVE_CLAIM_RE = _reflow_safe(
    "the `workflow-paths` job of `actionlint`, which runs "
    "`scripts/check_workflow_paths.py --pr-filter-parity`"
)


class PrParityWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read all three pinned files once; the wiring state decides
        # which branch of every two-sided assertion below runs.
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.actionlint_text = ACTIONLINT.read_text(encoding="utf-8")
        cls.wired = bool(_invocation_lines(cls.actionlint_text))

    def test_no_comment_only_mode_reference_hides_unwired_state(self):
        # The detector itself: actionlint.yml passing the flag only in
        # comments would leave `wired` false with a non-empty hit
        # list, so assert the list is empty in that state. A change to
        # the flag's spelling must trip here rather than silently
        # flipping every other case to the "wired" branch through a
        # failed regex; a flag rename updates this file in the same PR.
        if self.wired:
            self.assertNotEqual(
                _invocation_lines(self.actionlint_text),
                [],
                "wired is true but no non-comment line passes "
                "--pr-filter-parity; the regex in this module no "
                "longer matches the workflow's wiring shape",
            )
        else:
            self.assertEqual(
                _invocation_lines(self.actionlint_text),
                [],
                "actionlint.yml appears to reference --pr-filter-parity "
                "only in comments; if the mode flag was renamed, update "
                "the regex in "
                "scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py "
                "in the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "actionlint.yml invokes --pr-filter-parity but "
                "docs/slo.md still says the mode is not yet invoked by "
                "any workflow; update the parity-gate bullet to the "
                "live-coverage wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PARITY_CLAUSE_RE,
                "docs/slo.md's parity-gate bullet does not pair the "
                "not-yet-invoked clause with actionlint.yml's "
                "workflow-paths job, while actionlint.yml passes no "
                "--pr-filter-parity flag; the gate's contract is being "
                "documented as live CI coverage (regression of the "
                "#866 doc drift)",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "actionlint.yml invokes --pr-filter-parity but the "
                "runbook's triage step 11 still says the mode is not "
                "yet wired in; drop the where-it-runs paragraph in the "
                "wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's triage step 11 does not state "
                "where the parity mode runs while actionlint.yml passes "
                "no --pr-filter-parity flag; the step teaches a check "
                "the workflow-paths job does not run (regression of the "
                "#866 doc drift)",
            )

    def test_runbook_live_claim_absent_while_unwired(self):
        # The strongest form of the drift: the exact "which runs"
        # clause #866 shipped, which reads as the job executing the
        # mode. While the mode is unwired it must not reappear; once
        # wired, this test holds no opinion (the live wording is free
        # to return).
        if self.wired:
            self.skipTest("parity mode is wired; live wording allowed")
        self.assertNotRegex(
            self.runbook_text,
            RUNBOOK_LIVE_CLAIM_RE,
            "the failure runbook's triage step 11 says the "
            "workflow-paths job of actionlint runs the parity mode "
            "while no step of that job passes --pr-filter-parity; the "
            "entry documents a check that does not run (the #866 doc "
            "drift)",
        )

    def test_docs_name_the_tracker(self):
        # Both docs must keep pointing at the issue that carries the
        # wiring's record, in either state, so an applier who needs
        # the step's spec can find it. The folded tracker was #869;
        # it closed as complete when the wiring landed (#883, per the
        # spec folded into #869), and the docs now cite it as the
        # closed record alongside #883 itself, so the link stays a
        # live pointer to the spec. If the record ever moves, point
        # both docs at the new tracker in the same PR.
        for name, text in (("docs/slo.md", self.slo_text), ("runbook", self.runbook_text)):
            with self.subTest(doc=name):
                self.assertIn(
                    "issues/869",
                    text,
                    f"{name} no longer links #869; the PR-filter-parity "
                    "wiring record (the spec source, closed complete "
                    "once #883 wired the mode) is the spec for the step",
                )

    def test_runbook_names_the_manual_reproduction(self):
        # While the mode is unwired, the runbook must keep the
        # one-line local reproduction, so a maintainer reading step 11
        # can still run the check the banner belongs to.
        if self.wired:
            self.skipTest("parity mode is wired; manual line optional")
        self.assertIn(
            "python3 scripts/check_workflow_paths.py --pr-filter-parity",
            self.runbook_text,
            "the runbook's triage step 11 no longer carries the local "
            "reproduction command for the unwired parity mode; a "
            "reader cannot run the check the entry describes",
        )


if __name__ == "__main__":
    unittest.main()
