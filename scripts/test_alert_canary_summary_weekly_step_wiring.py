#!/usr/bin/env python3
r"""Drift tests pinning alert-canary.yml's two env-dependent steps to
their landed, env-fed shapes.

Two steps of ``alert-canary.yml`` invoke
``scripts/workflow_failure_notify.sh`` modes that read required
environment variables, and both were landed with a gap between the
step's shell and the mode's environment on their **first scheduled
run** (run 48943069796, 2026-12-12 06:43 UTC - the wiring had merged
the previous day in #972/#977's chain):

1. ``Emit canary CI-observability summary`` re-queries the alert
   workflow's 24h run count through ``canary-run-count``, but its
   env block bound no ``GH_TOKEN`` while the job's checkout sets
   ``persist-credentials: false``: the query ran credential-less,
   ``gh`` refused with ``To use GitHub CLI in a GitHub Actions
   workflow, set the GH_TOKEN environment variable`` and the record
   emitted ``run_count=unknown`` on every canary run (issue #982,
   the exact prediction it filed the day before).
2. ``Check weekly workflows are not stale`` iterates a shell ``for
   WEEKLY_FILE in ...`` loop, but ``weekly-stale``'s
   ``require WEEKLY_FILE`` reads the *environment*, and the loop
   variable was only exported inside the stale-verdict alarm branch -
   after the verdict query. Every one of the four iterations refused
   with ``missing required env var WEEKLY_FILE``, the
   ``|| { failed=1; continue; }`` arm red the job four times without
   a single verdict resolved, and the alert workflow filed the
   ``Workflow failure: Alert Workflow Canary`` tracker (#983) for a
   canary whose alert workflow, patrol and record were all green.

Both fixes are single-site, both break a whole day's canary signal
when they regress, and neither is behavior-tested anywhere else: the
mode suites (``test_workflow_failure_notify_weekly_stale.sh``,
``test_workflow_failure_notify_canary_summary.sh``) pin the script's
own contract by exporting the env themselves, so a step that feeds
the mode nothing passes them all. This suite pins the workflow side,
the same one-pin-per-fact shape
``scripts/test_alert_canary_patrol_step_wiring.py`` established for
the patrol-liveness step, sharing its step slicer through
``scripts/lib_alert_canary_step.py``.

Pinned facts (all enforced unconditionally - both steps exist and are
wired on main):

1. the summary step exists and its env block binds ``GH_TOKEN`` (the
   credential every sibling gh-querying step in the job carries; its
   absence is what made run 48943069796 emit an ``unknown`` count);
2. the summary step invokes ``canary-run-count`` on a non-comment
   line (the re-query the record's run_count comes from, and the only
   reason the token matters);
3. the weekly-stale step exports ``WEEKLY_FILE`` **before** its first
   ``weekly-stale`` invocation on a non-comment line (the loop body
   order: export, then query - a move of the export back into the
   alarm branch re-breaks the verdict query while the alarm branch
   stays correct, exactly the shape run 48943069796 caught);
4. the weekly-stale step still invokes ``weekly-stale`` and
   ``weekly-stale-body`` on non-comment lines (the delegation this
   suite's export pin protects - an inline rewrite of either query
   has no regression coverage and re-opens the page-ceiling and
   failed-query-fatal classes the modes close).

Standard-library ``unittest`` only; discovered through
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``, whose daily scheduled run exercises this
file even on doc-only PRs the paths filter skips.
"""

import re
import unittest

from lib_alert_canary_step import read_alert_canary, step_body

SUMMARY_STEP_NAME = "- name: Emit canary CI-observability summary"
WEEKLY_STEP_NAME = "- name: Check weekly workflows are not stale"

# Fact 1: the summary step binds GH_TOKEN in its env block.
GH_TOKEN_BINDING = "GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}"

# Facts 2 and 4: the executed bodies must invoke the tested modes on
# non-comment lines. A comment-only mention satisfies neither.
_RUN_COUNT_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh canary-run-count\b[^\n]*$",
    re.MULTILINE,
)
_WEEKLY_STALE_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh weekly-stale\b[^\n]*$",
    re.MULTILINE,
)
_WEEKLY_BODY_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh weekly-stale-body\b[^\n]*$",
    re.MULTILINE,
)




class AlertCanarySummaryWeeklyStepWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = read_alert_canary()
        cls.summary_step = step_body(cls.canary_text, SUMMARY_STEP_NAME)
        cls.weekly_step = step_body(cls.canary_text, WEEKLY_STEP_NAME)

    def test_step_body_returns_empty_for_an_absent_step(self):
        # The shared slicer's absent-step branch: a workflow text that
        # does not carry the step yields "" (not a crash, not the whole
        # text), which is what lets the existence tests above report
        # the gap with their own rename guidance. The 100% coverage
        # ratchet measures this module through the suites that import
        # it, so the branch needs a direct test.
        self.assertEqual(step_body("name: Alert Workflow Canary\n", WEEKLY_STEP_NAME), "")
        self.assertEqual(step_body("", SUMMARY_STEP_NAME), "")

    def test_summary_step_exists(self):
        # The step's absence is itself the regression this family
        # catches (the record's wiring is the #971/#839 half); a
        # rename away from the landed name must trip here rather than
        # passing every other case vacuously.
        self.assertNotEqual(
            self.summary_step,
            "",
            "alert-canary.yml no longer carries the "
            "'Emit canary CI-observability summary' step; if the step "
            "was renamed, update STEP_NAME in "
            "scripts/test_alert_canary_summary_weekly_step_wiring.py "
            "in the same PR",
        )

    def test_summary_step_binds_gh_token(self):
        # Fact 1. The job's checkout sets persist-credentials: false,
        # so this binding is the only credential the step's re-query
        # has. Its absence made the first scheduled run after the
        # wiring emit run_count=unknown on a healthy window (#982).
        self.assertIn(
            GH_TOKEN_BINDING,
            self.summary_step,
            "the 'Emit canary CI-observability summary' step does not "
            "bind 'GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}': the job's "
            "checkout sets persist-credentials: false, so its "
            "canary-run-count re-query runs credential-less and every "
            "canary run's record emits run_count=unknown (the "
            "run-48943069796 class, issue #982)",
        )

    def test_summary_step_requeries_through_the_tested_mode(self):
        # Fact 2: the record's run_count comes from the tested mode.
        self.assertRegex(
            self.summary_step,
            _RUN_COUNT_MODE_RE,
            "the 'Emit canary CI-observability summary' step no longer "
            "invokes 'scripts/workflow_failure_notify.sh "
            "canary-run-count' on an executed line: an inline count "
            "query has no regression coverage and re-opens the "
            "page-ceiling class the mode closes (the GH_TOKEN binding "
            "exists for this call; without it the binding is dead)",
        )

    def test_weekly_step_exists(self):
        self.assertNotEqual(
            self.weekly_step,
            "",
            "alert-canary.yml no longer carries the 'Check weekly "
            "workflows are not stale' step; if the step was renamed, "
            "update WEEKLY_STEP_NAME in "
            "scripts/test_alert_canary_summary_weekly_step_wiring.py "
            "in the same PR",
        )

    def test_weekly_step_exports_the_loop_variable_before_the_query(self):
        # Fact 3, the ordering: the export must precede the step's
        # first weekly-stale invocation on an executed line. Run
        # 48943069796's shape had the export only inside the alarm
        # branch (after the query), so the verdict query refused on
        # every iteration; the alarm branch alone staying correct is
        # what made the gap invisible to the mode's own suite.
        export_index = self.weekly_step.find("export WEEKLY_FILE")
        query_match = _WEEKLY_STALE_MODE_RE.search(self.weekly_step)
        self.assertIsNotNone(
            query_match,
            "the 'Check weekly workflows are not stale' step no longer "
            "invokes 'scripts/workflow_failure_notify.sh weekly-stale' "
            "on an executed line (see fact 4's test for the delegation "
            "contract)",
        )
        self.assertGreater(
            export_index,
            -1,
            "the 'Check weekly workflows are not stale' step does not "
            "export WEEKLY_FILE at all: weekly-stale's `require "
            "WEEKLY_FILE` reads the environment, and a shell loop "
            "variable alone does not reach the subprocess (the "
            "run-48943069796 class, issue #983)",
        )
        self.assertLess(
            export_index,
            query_match.start(),
            "the 'Check weekly workflows are not stale' step exports "
            "WEEKLY_FILE only after its weekly-stale invocation: the "
            "mode's `require WEEKLY_FILE` reads the environment at "
            "query time, so the verdict query refuses on every "
            "iteration (the run-48943069796 class, issue #983)",
        )

    def test_weekly_step_delegates_both_modes(self):
        # Fact 4: verdict and body stay delegated to the tested modes.
        self.assertRegex(
            self.weekly_step,
            _WEEKLY_STALE_MODE_RE,
            "the 'Check weekly workflows are not stale' step does not "
            "invoke 'scripts/workflow_failure_notify.sh weekly-stale' "
            "on an executed line: an inline freshness query has no "
            "regression coverage and re-opens the failed-query-is-"
            "fatal contract only the mode carries",
        )
        self.assertRegex(
            self.weekly_step,
            _WEEKLY_BODY_MODE_RE,
            "the 'Check weekly workflows are not stale' step does not "
            "invoke 'scripts/workflow_failure_notify.sh "
            "weekly-stale-body' on an executed line: an inline alarm "
            "body has no regression coverage and can silently drop "
            "the runbook link an on-call reader needs",
        )


if __name__ == "__main__":
    unittest.main()
