#!/usr/bin/env python3
r"""Drift tests pinning ``scheduled-workflow-failure-issue.yml``'s
alarm-filing step to the delegated shape issue #1092's slice C landed.

This workflow is the primary alert gate for the nine watched
scheduled/main-push workflows (``docs/slo.md`` lines 16-18), and its
filing arm was the last of the seven hand-copied dedup-then-file
blocks issue
[#1084](https://github.com/kubestellar/homebrew-tap/issues/1084)
tracks: three steps (``Comment on existing issue``, ``Ensure label
exists``, ``Open new issue``) keyed on ``steps.check.outputs.exists``,
splitting one hand-copied block whose branch bodies also differed
(``comment-body`` vs ``issue-body``) - the mismatch that made this
site the tracker's "needs a script extension first" slice. PR #1101
extended the tested ``file-alarm`` mode with optional per-branch
``COMMENT_BODY``/``ISSUE_BODY`` overrides (each defaulting to the
required ``BODY``), which is what this step now uses: both bodies
render from their tested modes and pass as the branch's override,
while the mode owns the dedup (failed-query-is-fatal, exit 1 with no
action line under the step's ``bash -e``), the label ensure, the
frozen label set and the comment/create polarity with the #1028
write-ahead rule - all pinned by
``scripts/test_workflow_failure_notify_file_alarm.sh``.

Pinned facts (each fails if the step is deleted, renamed away from
its recorded name, or reverted to an inline comment-or-create block):

1. the merged step exists under its recorded name, with no
   ``if:`` gating (the job-level gate already selected a failing
   watched run; the branch choice belongs to the mode's own dedup,
   not to step gating);
2. it invokes ``scripts/workflow_failure_notify.sh file-alarm`` on an
   executed (non-comment) line;
3. it renders BOTH tested bodies and binds them as the mode's
   per-branch overrides: ``COMMENT_BODY`` from the ``comment-body``
   mode, ``ISSUE_BODY`` from the ``issue-body`` mode;
4. ``BODY`` (the mode's required shared default) is bound;
5. the title it files under is the dedup key shape
   ``Workflow failure: ${WORKFLOW_NAME}`` - the same search title the
   ``check-existing-issue`` mode derives from ``WORKFLOW_NAME``, so
   the mode's own dedup finds the trackers the check step's
   passthrough used to;
6. no inline ``gh issue comment``/``gh issue create``/``gh label
   create`` call remains on any executed line of the step (the three
   former steps' shapes).

Standard-library ``unittest`` only, matching the wiring-state suites;
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob
from ``validate-formulae.yml``.
"""

import re
import unittest
from pathlib import Path

from lib_filing_step import step_body

REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_WORKFLOW = (
    REPO_ROOT / ".github" / "workflows" / "scheduled-workflow-failure-issue.yml"
)

STEP_NAME = "- name: File or comment on the workflow-failure issue"


def _step_body(workflow_text: str) -> str:
    """The shared step slicer (``lib_filing_step``), bound to this
    suite's step name."""
    return step_body(workflow_text, STEP_NAME)


# Fact 2: the delegation, on an executed line.
_FILE_ALARM_INVOCATION_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh file-alarm\b[^\n]*$",
    re.MULTILINE,
)

# Fact 3: both per-branch bodies render from their tested modes and
# bind as the mode's overrides.
_COMMENT_BODY_BINDING_RE = re.compile(
    r'COMMENT_BODY="\$\(scripts/workflow_failure_notify\.sh comment-body\)"'
)
_ISSUE_BODY_BINDING_RE = re.compile(
    r'ISSUE_BODY="\$\(scripts/workflow_failure_notify\.sh issue-body\)"'
)

# Fact 4: the required shared default.
_BODY_BINDING_RE = re.compile(r'^ *BODY="\$COMMENT_BODY"$', re.MULTILINE)

# Fact 5: the dedup-key title shape.
_TITLE_ASSIGNMENT = 'TITLE="Workflow failure: ${WORKFLOW_NAME}"'

# Fact 6: the inline filing shapes the delegation replaced.
_INLINE_COMMENT_RE = re.compile(r"^[^\n#]*gh issue comment\b", re.MULTILINE)
_INLINE_CREATE_RE = re.compile(r"^[^\n#]*gh issue create\b", re.MULTILINE)
_INLINE_LABEL_RE = re.compile(r"^[^\n#]*gh label create\b", re.MULTILINE)

# Fact 1's ungated pin: the step carries no ``if:`` line of its own
# (the job-level gate selected the failing run; the branch choice is
# the mode's).
_STEP_IF_RE = re.compile(r"^ *if:", re.MULTILINE)


class AlertWorkflowFilingStepWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow_text = ALERT_WORKFLOW.read_text(encoding="utf-8")
        cls.step_text = _step_body(cls.workflow_text)

    def test_step_exists(self):
        # Fact 1, existence half.
        self.assertTrue(
            self.step_text,
            f"{ALERT_WORKFLOW.name} no longer carries the step "
            f"'{STEP_NAME[2:]}': the alert workflow's filing arm was "
            "deleted or renamed, and a failing watched run files "
            "nothing (issue #1092's slice C landed it; a revert must "
            "update this suite in the same PR)",
        )

    def test_step_is_not_branch_gated(self):
        # Fact 1, gating half. The three former steps split on
        # steps.check.outputs.exists; the merged step must not gate on
        # anything, or the mode's own dedup decides nothing.
        self.assertNotRegex(
            self.step_text,
            _STEP_IF_RE,
            "the filing step carries an `if:` gate: the "
            "comment-or-create branch belongs to the file-alarm "
            "mode's own dedup, not to step gating (the job-level "
            "gate already selected the failing watched run)",
        )

    def test_filing_is_delegated_to_the_file_alarm_mode(self):
        # Fact 2.
        self.assertRegex(
            self.step_text,
            _FILE_ALARM_INVOCATION_RE,
            "the filing step no longer invokes "
            "'scripts/workflow_failure_notify.sh file-alarm'; an "
            "inline comment-or-create block re-opens the #1082 "
            "write-coverage class the mode exists to close",
        )

    def test_both_branch_bodies_render_from_their_tested_modes(self):
        # Fact 3.
        self.assertRegex(
            self.step_text,
            _COMMENT_BODY_BINDING_RE,
            "the filing step no longer renders COMMENT_BODY via "
            "scripts/workflow_failure_notify.sh comment-body; an "
            "inline body rewrite drops the tested markdown contract",
        )
        self.assertRegex(
            self.step_text,
            _ISSUE_BODY_BINDING_RE,
            "the filing step no longer renders ISSUE_BODY via "
            "scripts/workflow_failure_notify.sh issue-body; an "
            "inline body rewrite drops the tested markdown contract",
        )

    def test_the_shared_default_body_is_bound(self):
        # Fact 4.
        self.assertRegex(
            self.step_text,
            _BODY_BINDING_RE,
            "the filing step does not bind BODY (the file-alarm "
            "mode's required shared default); the mode would refuse "
            "with 'missing required env var BODY' on every run",
        )

    def test_title_is_the_dedup_key(self):
        # Fact 5. The mode's own check-existing-issue invocation
        # derives the same search title from WORKFLOW_NAME, so the
        # filing and the dedup must agree on the shape.
        self.assertIn(
            _TITLE_ASSIGNMENT,
            self.step_text,
            "the filing step no longer assigns "
            f"{_TITLE_ASSIGNMENT!r}: the mode's dedup searches for "
            "'Workflow failure: ${WORKFLOW_NAME}' and a different "
            "filing title breaks the dedup the delegation relies on",
        )

    def test_no_inline_filing_calls_remain(self):
        # Fact 6.
        for pattern, name in (
            (_INLINE_COMMENT_RE, "gh issue comment"),
            (_INLINE_CREATE_RE, "gh issue create"),
            (_INLINE_LABEL_RE, "gh label create"),
        ):
            with self.subTest(call=name):
                self.assertNotRegex(
                    self.step_text,
                    pattern,
                    f"the filing step carries an inline {name} "
                    "call: the filing decision is the file-alarm "
                    "mode's contract, and an inline copy re-opens "
                    "the #1082 class",
                )


if __name__ == "__main__":
    unittest.main()
