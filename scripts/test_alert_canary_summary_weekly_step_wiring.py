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

1. the summary step exists and its env block carries no dead
   ``GH_TOKEN`` binding (facts 1 and 2 were the pre-#1034 shape: the
   step's credential-less re-query made run 48943069796 emit an
   ``unknown`` count until #982 bound the token; #1034's workflow
   half then dropped the re-query itself - the record reads
   ``steps.alert-liveness.outputs.run_count``, which the
   alert-liveness step writes ahead of its measured-pass exit - so
   the binding went with it and a re-added binding with no gh call
   in the step is the dead-env class #972/#978 filed);
2. the summary step does NOT re-invoke ``canary-run-count`` (the
   re-query existed only to paper over the unwritten hand-off;
   its absence is the step-output gate's zero-violation state) and
   its run block still feeds ``RUN_COUNT=`` to the canary-summary
   mode (the record's run_count leg keeps its source);
3. the weekly-stale step exports ``WEEKLY_FILE`` **before** its first
   ``weekly-stale`` invocation on a non-comment line (the loop body
   order: export, then query - a move of the export back into the
   alarm branch re-breaks the verdict query while the alarm branch
   stays correct, exactly the shape run 48943069796 caught);
4. the weekly-stale step still invokes ``weekly-stale`` and
   ``weekly-stale-body`` on non-comment lines (the delegation this
   suite's export pin protects - an inline rewrite of either query
   has no regression coverage and re-opens the page-ceiling and
   failed-query-fatal classes the modes close);
5. the weekly-stale step carries the ``file-alarm`` mode's exit
   status into the loop's error tally (issue #1100: the step runs
   ``set -uo pipefail`` without ``-e``, so a bare invocation simply
   discards a dead dedup query's exit 1 - a detected stale weekly
   workflow would then file no tracker, land in no tally, and the
   run exits green; the ``|| { failed=1; weekly_error=... }`` arm
   that follows the invocation is the same read the verdict query
   one branch up takes, and the summary step's WEEKLY_ERROR guard
   reds the record when it fires).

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

# Fact 5: the file-alarm filing in the weekly-stale loop must carry
# the mode's exit into the error tally. The invocation itself must
# sit on an executed line (a comment-only mention does not file), and
# the `|| { failed=1; weekly_error=... }` arm must follow it - the
# bare-invocation shape this suite was red against (issue #1100)
# matched the invocation regex with no arm at all.
_FILE_ALARM_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh file-alarm\b[^\n]*$",
    re.MULTILINE,
)
# The arm regex matches within a single YAML block scalar region bounded by
# braces: a possessive-free single-pass shape (no nested unbounded
# quantifiers, so no exponential backtracking - the CodeQL py/regex
# finding class this suite's first cut tripped). `[^{}]*` cannot cross the
# arm's own braces, and the loop-count constraint pins the arm body to at
# most three lines (the landed shape: invocation line, failed=1, tally).
_FILE_ALARM_ERROR_ARM_RE = re.compile(
    r"file-alarm\b[^\n\{]*\|\|\s*\{[\s\S]{0,200}?failed=1[\s\S]{0,200}?weekly_error=\$\(\(weekly_error \+ 1\)\)[\s\S]{0,80}?\}"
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
        # Fact 1, flipped by #1034's workflow half: the summary step
        # no longer re-queries the Actions API (its record's run_count
        # now reads steps.alert-liveness.outputs.run_count, which the
        # alert-liveness step writes ahead of its measured-pass exit),
        # so the GH_TOKEN binding that served the credential-less
        # re-query (#982) went with it. What this pins instead: the
        # step must NOT carry a dead GH_TOKEN binding - a re-added
        # binding with no gh call in the step is exactly the dead-env
        # class the #972/#978 finding filed (a binding no line of the
        # step consumes), and every remaining query in the job binds
        # its own token in its own step.
        self.assertNotIn(
            GH_TOKEN_BINDING,
            self.summary_step,
            "the 'Emit canary CI-observability summary' step binds "
            "'GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}' but no executed "
            "line of the step queries gh with it (the #982 re-query "
            "was dropped by #1034's workflow half: the record reads "
            "steps.alert-liveness.outputs.run_count now): either drop "
            "the dead binding or restore the re-query it exists for",
        )

    def test_summary_step_reads_the_step_output_not_a_requery(self):
        # Fact 2, flipped by #1034's workflow half: the record's
        # run_count comes from the alert-liveness step's own
        # $GITHUB_OUTPUT write, not from a second canary-run-count
        # query inside this step (the re-query existed only to paper
        # over the unwritten hand-off, and its removal is what the
        # step-output gate's zero-violation state asserts).
        self.assertNotRegex(
            self.summary_step,
            _RUN_COUNT_MODE_RE,
            "the 'Emit canary CI-observability summary' step "
            "re-invokes 'scripts/workflow_failure_notify.sh "
            "canary-run-count': #1034's workflow half dropped the "
            "re-query so the record reads "
            "steps.alert-liveness.outputs.run_count (written ahead of "
            "the alert-liveness step's measured-pass exit) - a "
            "restored re-query needs its GH_TOKEN binding back and a "
            "reason the step output is not the value of record",
        )
        self.assertIn(
            "RUN_COUNT=",
            self.summary_step,
            "the 'Emit canary CI-observability summary' step's run "
            "block no longer feeds RUN_COUNT to the canary-summary "
            "mode; the record's run_count leg lost its source",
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

    def test_weekly_step_carries_the_file_alarm_exit_into_the_error_tally(self):
        # Fact 5, issue #1100: the loop runs under `set -uo pipefail`
        # without `-e`, so a bare `scripts/workflow_failure_notify.sh
        # file-alarm` discards the mode's exit 1 on a dead dedup query
        # - a detected stale weekly workflow then files no tracker,
        # lands in no tally, and the run exits green (the #447 class
        # in miniature). The arm is the same read the verdict query
        # one branch up takes.
        invocation_match = _FILE_ALARM_MODE_RE.search(self.weekly_step)
        self.assertIsNotNone(
            invocation_match,
            "the 'Check weekly workflows are not stale' step does not "
            "invoke 'scripts/workflow_failure_notify.sh file-alarm' on "
            "an executed line (see fact 4's test for the delegation "
            "contract)",
        )
        self.assertRegex(
            self.weekly_step,
            _FILE_ALARM_ERROR_ARM_RE,
            "the 'Check weekly workflows are not stale' step invokes "
            "'scripts/workflow_failure_notify.sh file-alarm' without "
            "carrying its exit into the error tally: the step runs "
            "`set -uo pipefail` without `-e`, so a dead dedup query's "
            "exit 1 is discarded - the stale weekly workflow is "
            "detected and counted but never alarmed on, and no "
            "tracker is filed (issue #1100, the run-48943069796 "
            "guard's missing twin on the filing arm)",
        )


if __name__ == "__main__":
    unittest.main()
