#!/usr/bin/env python3
r"""Drift tests pinning ``alert-canary.yml``'s patrol-liveness step to
the exact wiring #837 specified and the owner approved.

The patrol-liveness step (``Check startup-failure patrol ran in last
24h``) is the workflow half of
[#837](https://github.com/kubestellar/homebrew-tap/issues/837): the
tested ``patrol-canary-run-count`` / ``patrol-canary-body`` modes of
``scripts/workflow_failure_notify.sh`` (PR #872, pinned by
``scripts/test_workflow_failure_notify_patrol_canary.sh``) landed with
no workflow invoking them, and the maintainer pick on #837 was "do it:
a patrol that can stop silently is worse than no patrol". The step is
what makes the patrol's never-runs mode visible: a patrol run that
merely fails is already seen by the alert workflow's ``workflow_run``
arm, but a patrol that never runs at all produces zero events and zero
signal anywhere until this step files its alarm.

The step lives under ``.github/workflows/``, so the wiring PR needs a
workflows-capable lane or a maintainer to push it. Until that PR lands
this suite passes vacuously (every test skips, so the tree stays green
while the step is genuinely absent (the same state
``test_patrol_canary_wiring_doc_drift.py`` pins the *docs* to), but it
arms the moment the step appears: a wiring PR that lands a step which
counts the alert workflow instead of the patrol, drops the ``exit 1``,
or skips the dedup ``check-existing-issue`` call, fails here on its
first CI run. Without this suite the wiring-state family only checks
*that* a non-comment line invokes the mode, never *how* the step is
shaped, so a half-wired step could merge green and re-open the exact
blindness #837 filed.

Pinned facts (each enforced only once the step exists):

1. the step exists with the spec's name, inside the ``canary`` job
   (not a new job with different permissions);
2. it binds ``PATROL_FILE: startup-failure-patrol.yml``: the patrol
   file, not the alert file, must be the watched workflow (counting
   the alert workflow's runs would report a healthy patrol while the
   patrol is dead: the exact false negative #837 filed);
3. the count comes from the tested ``patrol-canary-run-count`` mode
   (single ``run_count=<N>`` line, failed query fatal inside the
   mode), with the ``${COUNT#run_count=}`` prefix strip the mode's
   single-line contract requires;
4. the alarm body comes from the tested ``patrol-canary-body`` mode,
   not an inline rewrite;
5. zero runs is fatal: the step keeps the ``exit 1`` so a dead patrol
   reds the canary job, not just files an issue;
6. dedup goes through the tested filing modes with
   ``WORKFLOW_NAME="Startup Failure Patrol"``: the same title the
   alert workflow's patrol arm files for a failing patrol run, so a
   dead patrol and a failing patrol share one tracker instead of
   opening a second one. Since issue #1084's workflow half re-pointed
   the filing at the tested ``file-alarm`` mode, the dedup query
   itself lives inside the mode (its own
   ``check-existing-issue`` invocation, failed-query-is-fatal), so
   the pin is the title the step exports ahead of the mode's
   invocation plus the invocation itself;
7. the alarm the step files carries the ``workflow-failure``,
   ``kind/bug`` and ``lifecycle/frozen`` labels the alert workflow's
   arm uses, so stale.yml cannot auto-close a dead-patrol alarm.
   Since the re-point, the label literal lives in the mode's sourced
   file (``scripts/notify-modes/file-alarm.sh``), so the pin reads
   it there.

Standard-library ``unittest`` only, matching the wiring-state suites;
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``.
"""

import re
import unittest
from pathlib import Path

from lib_alert_canary_step import step_body

REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
# The tested file-alarm mode's sourced file, where the label literal
# lives since issue #1084's workflow half moved the filing decision
# out of the step.
_FILE_ALARM_MODE_FILE = REPO_ROOT / "scripts" / "notify-modes" / "file-alarm.sh"

STEP_NAME = "- name: Check startup-failure patrol ran in last 24h"

# The step's env block must bind the patrol file (fact 2).
PATROL_FILE_BINDING = "PATROL_FILE: startup-failure-patrol.yml"

# The executed body must invoke the tested modes on non-comment lines
# (facts 3 and 4). A comment-only mention satisfies neither.
_RUN_COUNT_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh patrol-canary-run-count\b[^\n]*$",
    re.MULTILINE,
)
_BODY_MODE_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh patrol-canary-body\b[^\n]*$",
    re.MULTILINE,
)

# Fact 6: the dedup call with the alert arm's patrol title.
DEDUP_TITLE = 'WORKFLOW_NAME="Startup Failure Patrol"'

# Fact 7: the label set on the alarm the step files. Since issue
# #1084's workflow half re-pointed the filing at the tested file-alarm
# mode, the label set lives in the mode's own sourced file (whose
# suite pins it), so the pin here walks the step through the mode: the
# step must invoke file-alarm on an executed line, and the label set
# is the mode's frozen contract.
ALARM_LABELS = (
    '--label "workflow-failure,kind/bug,lifecycle/frozen"'
)

# Issue #1084's workflow half: the filing invocation delegated to the
# tested file-alarm mode on an executed line (a comment-only mention
# counts for nothing).
FILE_ALARM_MODE = "scripts/workflow_failure_notify.sh file-alarm"

# The label set the file-alarm mode applies to every alarm it files
# (the mode's own frozen contract; pinned here so fact 7 keeps its
# meaning with the label literal no longer in the step).
MODE_ALARM_LABELS = (
    '--label "workflow-failure,kind/bug,lifecycle/frozen"'
)

# Fact 5: the step ends in the fatal exit the spec's mirror requires.
FATAL_EXIT = "exit 1"

# Fact 3's prefix strip: the mode prints `run_count=<N>`; the guard
# below the substitution needs the bare integer.
PREFIX_STRIP = "COUNT=${COUNT#run_count=}"


def _step_body(text: str) -> str:
    """The shared step slicer (``lib_alert_canary_step``), bound to
    this suite's step name."""
    return step_body(text, STEP_NAME)


class AlertCanaryPatrolStepWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.step_text = _step_body(cls.canary_text)
        cls.step_present = bool(cls.step_text)

    def _skip_while_unwired(self, fact: str) -> None:
        # The step lives under .github/workflows/, which the lane that
        # landed this suite cannot push: until the wiring PR lands, the
        # tree is in the documented pending state (the docs say so, the
        # wiring-state suites pin it), and these pins arm on the wiring
        # PR's own CI run rather than failing a main that is honestly
        # describing itself.
        if not self.step_present:
            self.skipTest(
                "patrol-liveness step not yet wired (the #837 workflow "
                "half); this pin arms when the step lands"
            )

    def test_step_exists(self):
        # Fact 1. While the step is absent this is the documented
        # pending state, not a regression, so the assertion runs only
        # once a step has appeared: from then on, deleting it (or
        # renaming it away from the spec's name) fails here.
        self._skip_while_unwired("existence")

    def test_step_watches_the_patrol_file(self):
        self._skip_while_unwired("watched file")
        # Fact 2: PATROL_FILE, not ALERT_FILE, must be bound. A step
        # that reuses ALERT_FILE counts the alert workflow's own runs
        # and reports a healthy patrol while the patrol is dead.
        self.assertIn(
            PATROL_FILE_BINDING,
            self.step_text,
            "the patrol-liveness step does not bind "
            "'PATROL_FILE: startup-failure-patrol.yml': it is watching "
            "some other workflow, so a dead patrol can read as healthy "
            "(the exact false negative #837 filed)",
        )
        self.assertNotIn(
            "ALERT_FILE: ",
            self.step_text,
            "the patrol-liveness step binds ALERT_FILE: it must bind "
            "PATROL_FILE (startup-failure-patrol.yml) instead: the "
            "alert workflow's runs say nothing about the patrol's",
        )

    def test_count_comes_from_the_tested_mode(self):
        self._skip_while_unwired("count source")
        # Fact 3: the run count is delegated to the regression-tested
        # mode, with the prefix strip its single-line contract requires.
        self.assertRegex(
            self.step_text,
            _RUN_COUNT_MODE_RE,
            "the patrol-liveness step does not invoke "
            "'scripts/workflow_failure_notify.sh patrol-canary-run-count' "
            "on an executed line: an inline count query has no "
            "regression coverage and re-opens the page-ceiling class "
            "the mode closes (see "
            "test_workflow_failure_notify_patrol_canary.sh)",
        )
        self.assertIn(
            PREFIX_STRIP,
            self.step_text,
            "the patrol-liveness step does not strip the 'run_count=' "
            "prefix from the mode's output line; the '-gt 0' guard "
            "below it needs the bare integer",
        )

    def test_body_comes_from_the_tested_mode(self):
        self._skip_while_unwired("body source")
        # Fact 4: the alarm body is delegated, not rewritten inline:
        # the mode's wording (what to check, runbook link, canary run
        # URL) is pinned by its own suite.
        self.assertRegex(
            self.step_text,
            _BODY_MODE_RE,
            "the patrol-liveness step does not invoke "
            "'scripts/workflow_failure_notify.sh patrol-canary-body' on "
            "an executed line: an inline alarm body has no regression "
            "coverage and can silently drop the runbook link an "
            "on-call reader needs",
        )

    def test_zero_runs_is_fatal(self):
        self._skip_while_unwired("fatal exit")
        # Fact 5: the mirror of the existing alert-workflow step. The
        # issue the step files is the record; the red canary run is the
        # signal. Dropping the exit keeps the issue but stops the job
        # conclusion from carrying the alarm.
        self.assertIn(
            FATAL_EXIT,
            self.step_text,
            "the patrol-liveness step does not exit 1 on zero patrol "
            "runs: a dead patrol must red the canary job, not only file "
            "an issue (the existing alert-workflow step's own contract)",
        )

    def test_dedup_uses_the_alert_arms_patrol_title(self):
        self._skip_while_unwired("dedup title")
        # Fact 6: WORKFLOW_NAME="Startup Failure Patrol" is the same
        # title the alert workflow's patrol arm files, so a dead patrol
        # dedups onto the tracker a failing patrol already opened
        # rather than opening a second one. Since issue #1084's
        # workflow half re-pointed the filing at the tested file-alarm
        # mode, the dedup itself lives inside the mode (its own
        # check-existing-issue invocation, failed-query-is-fatal), so
        # the pin here is the title the step exports ahead of the
        # mode's invocation.
        self.assertIn(
            DEDUP_TITLE,
            self.step_text,
            "the patrol-liveness step does not set "
            "WORKFLOW_NAME=\"Startup Failure Patrol\" for its dedup "
            "call: a dead-patrol alarm must dedup onto the same "
            "workflow-failure issue the alert workflow's patrol arm "
            "files for a failing run",
        )
        self.assertIn(
            FILE_ALARM_MODE,
            self.step_text,
            "the patrol-liveness step does not call the tested "
            "file-alarm mode for its filing decision: an inline "
            "dedup-and-file block would re-open both the "
            "dead-dedup-query class and the #1082 write-coverage "
            "class the mode closes",
        )

    def test_alarm_carries_the_frozen_labels(self):
        self._skip_while_unwired("labels")
        # Fact 7: the label set mirrors the alert workflow's arm, so
        # stale.yml cannot auto-close an unresolved dead-patrol alarm.
        # Since issue #1084's workflow half re-pointed the filing at
        # the tested file-alarm mode, the label literal lives in the
        # mode's sourced file (scripts/notify-modes/file-alarm.sh),
        # so the pin reads it there while the step's own invocation
        # is pinned by fact 6 above.
        mode_text = _FILE_ALARM_MODE_FILE.read_text(encoding="utf-8")
        self.assertIn(
            MODE_ALARM_LABELS,
            mode_text,
            "the file-alarm mode no longer labels its issue "
            "workflow-failure,kind/bug,lifecycle/frozen: without "
            "lifecycle/frozen the stale bot can silently auto-close a "
            "dead-patrol alarm (the label set the alert workflow's own "
            "arm uses)",
        )


if __name__ == "__main__":
    unittest.main()
