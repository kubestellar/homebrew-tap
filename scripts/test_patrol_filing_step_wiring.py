#!/usr/bin/env python3
r"""Drift tests pinning ``startup-failure-patrol.yml``'s burst-filing
step to the delegated shape issue #1092's slice B landed.

The patrol's burst-filing arm was the last hand-copied instance of the
dedup-then-file block issue
[#1084](https://github.com/kubestellar/homebrew-tap/issues/1084)
tracks: three steps (``Comment on existing issue``, ``Ensure label
exists``, ``Open new issue``) keyed on ``steps.check.outputs.exists``,
each hand-copying one arm of the ``if [ -n "$EXISTING" ]; then gh
issue comment ... else gh label create ... gh issue create ... fi``
block the five ``alert-canary.yml`` sites carried before #1091/#1095
re-pointed them at the tested ``file-alarm`` mode. The mode owns the
whole decision - its own ``check-existing-issue`` invocation keeps a
dead dedup query fatal (exit 1 with no action line, so under the
step's ``bash -e`` a dead query reds the job instead of filing a
duplicate tracker), it ensures the label, applies the frozen label
set, and prints ``action=comment``/``action=issue`` ahead of the gh
call it describes (the #1028 write-ahead rule) - all pinned by
``scripts/test_workflow_failure_notify_file_alarm.sh``.

Pinned facts (each fails if the step is deleted, renamed away from
its recorded name, or reverted to an inline comment-or-create block):

1. the merged step exists under its recorded name, gated on a burst
   window (``run_count != '0'``) alone - not on
   ``steps.check.outputs.exists``, the branch key the three former
   steps split on (the mode owns that branch now);
2. it invokes ``scripts/workflow_failure_notify.sh file-alarm`` on an
   executed (non-comment) line;
3. the title it files under is
   ``lib_burst_close_rules.BURST_TRACKER_TITLE`` verbatim, the key
   both the close audit and the workflow share (the
   ``test_burst_close_rules.py`` pin's own subject);
4. the body stays the step's own ``patrol-body`` render of the tsv,
   exported as the mode's ``BODY`` env value - not an inline rewrite
   (the body contract lives in the tested mode);
5. no inline ``gh issue comment``/``gh issue create``/``gh label
   create`` call remains on any executed line of the step (the three
   former steps' shapes - reverted wiring re-opens the #1082
   write-coverage class this delegation closes);
6. the ``check`` step STAYS: the clean-window resolution step and the
   summary step's ``PATROL_ACTION`` expression derive from
   ``steps.check.outputs.exists``, so deleting the dedup-passthrough
   step would leave both reading the empty string (the exact
   dead-hand-off class ``check_workflow_step_outputs.py`` gates).

Standard-library ``unittest`` only, matching the wiring-state suites;
discovered by ``scripts/unittest_summary.sh``'s ``test_*.py`` glob
from ``validate-formulae.yml``.
"""

import re
import unittest
from pathlib import Path

from lib_burst_close_rules import BURST_TRACKER_TITLE

REPO_ROOT = Path(__file__).resolve().parent.parent
PATROL_WORKFLOW = (
    REPO_ROOT / ".github" / "workflows" / "startup-failure-patrol.yml"
)

STEP_NAME = "- name: File or comment on the burst-tracking issue"

# The step's own step-slicing (the lib_alert_canary_step convention,
# bound to this workflow's grammar): from the step's ``- name:`` line
# to the next ``- name:`` bullet or job key at the same or lower
# indentation.
_STEP_END_RE = re.compile(r"\n(      - name: |    [a-zA-Z])")


def _step_body(workflow_text: str) -> str:
    start = workflow_text.find(STEP_NAME)
    if start == -1:
        return ""
    tail = workflow_text[start:]
    end = _STEP_END_RE.search(tail[1:])
    if end:
        return tail[: end.start() + 1]
    return tail


# Fact 2: the delegation, on an executed line (a comment-only mention
# counts for nothing).
_FILE_ALARM_INVOCATION_RE = re.compile(
    r"^[^\n#]*scripts/workflow_failure_notify\.sh file-alarm\b[^\n]*$",
    re.MULTILINE,
)

# Fact 3: the tracker title assignment the audit keys on.
_TITLE_ASSIGNMENT = f'TITLE="{BURST_TRACKER_TITLE}"'

# Fact 4: the body render delegated to the patrol's own tested mode
# and exported as the mode's BODY env value.
_BODY_RENDER_RE = re.compile(
    r'BODY="\$\(scripts/startup_failure_patrol\.sh patrol-body'
)

# Fact 1's gating pin: the `if:` line keys on the burst window
# alone (MULTILINE so the ^ anchors each line of the step body).
_STEP_IF_BURST_ONLY_RE = re.compile(
    r"^ *if: steps\.list\.outputs\.run_count != '0'$", re.MULTILINE
)
_STEP_IF_EXISTS_RE = re.compile(
    r"^ *if:.*steps\.check\.outputs\.exists", re.MULTILINE
)

# Fact 5: the inline filing shapes the delegation replaced. Each of
# the three former steps carried exactly one of these on an executed
# line.
_INLINE_COMMENT_RE = re.compile(r"^[^\n#]*gh issue comment\b", re.MULTILINE)
_INLINE_CREATE_RE = re.compile(r"^[^\n#]*gh issue create\b", re.MULTILINE)
_INLINE_LABEL_RE = re.compile(r"^[^\n#]*gh label create\b", re.MULTILINE)

# Fact 6: the check step's passthrough, which the clean-window
# resolution step and the summary's PATROL_ACTION expression read.
_CHECK_STEP_NAME = "- name: Check for existing open issue"


class PatrolFilingStepWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow_text = PATROL_WORKFLOW.read_text(encoding="utf-8")
        cls.step_text = _step_body(cls.workflow_text)

    def test_step_exists(self):
        # Fact 1, existence half. The recorded name is the one the
        # slice-B merge landed; deleting the step (or renaming it away
        # from the recorded name) fails here rather than silently
        # disarming every pin below.
        self.assertTrue(
            self.step_text,
            f"{PATROL_WORKFLOW.name} no longer carries the step "
            f"'{STEP_NAME[2:]}': the burst-filing arm was deleted or "
            "renamed, and the burst window has no filing step (issue "
            "#1092's slice B landed it; a revert must update this "
            "suite in the same PR)",
        )

    def test_step_is_gated_on_the_burst_window_alone(self):
        # Fact 1, gating half. The three former steps split on
        # steps.check.outputs.exists; the merged step's `if:` must
        # not, or the mode's own dedup decides nothing and the exists
        # read is doing double duty (a crossed binding would skip the
        # filing while the summary still records an action). Only the
        # `if:` line is asserted, not the whole step text: the step's
        # explanatory comment mentions the former branch key by name.
        self.assertRegex(
            self.step_text,
            _STEP_IF_BURST_ONLY_RE,
            "the burst-filing step's `if:` no longer keys on the "
            "burst window alone: keying on steps.check.outputs.exists "
            "re-splits the filing branch the file-alarm mode owns",
        )
        self.assertNotRegex(
            self.step_text,
            _STEP_IF_EXISTS_RE,
            "the burst-filing step's `if:` reads "
            "steps.check.outputs.exists: the comment-or-create branch "
            "belongs to the file-alarm mode's own dedup, not to the "
            "step's gating",
        )

    def test_filing_is_delegated_to_the_file_alarm_mode(self):
        # Fact 2.
        self.assertRegex(
            self.step_text,
            _FILE_ALARM_INVOCATION_RE,
            "the burst-filing step no longer invokes "
            "'scripts/workflow_failure_notify.sh file-alarm'; an "
            "inline comment-or-create block re-opens the #1082 "
            "write-coverage class the mode exists to close",
        )

    def test_title_is_the_audit_key(self):
        # Fact 3. The close audit's search and the filing share this
        # title; if either drifts, the audit stops finding the
        # trackers the patrol files (test_burst_close_rules.py pins
        # the same key from the audit's side).
        self.assertIn(
            _TITLE_ASSIGNMENT,
            self.step_text,
            "the burst-filing step no longer files under "
            f"{_TITLE_ASSIGNMENT!r}: the audit and the filing key "
            "must move together",
        )

    def test_body_is_the_patrol_body_render(self):
        # Fact 4.
        self.assertRegex(
            self.step_text,
            _BODY_RENDER_RE,
            "the burst-filing step no longer renders its body via "
            "scripts/startup_failure_patrol.sh patrol-body captured "
            "into the mode's BODY env; an inline body rewrite drops "
            "the tested markdown contract",
        )

    def test_no_inline_filing_calls_remain(self):
        # Fact 5. The three former steps carried these inline; the
        # merged step must not, on any executed line.
        for pattern, name in (
            (_INLINE_COMMENT_RE, "gh issue comment"),
            (_INLINE_CREATE_RE, "gh issue create"),
            (_INLINE_LABEL_RE, "gh label create"),
        ):
            with self.subTest(call=name):
                self.assertNotRegex(
                    self.step_text,
                    pattern,
                    f"the burst-filing step carries an inline {name} "
                    "call: the filing decision is the file-alarm "
                    "mode's contract, and an inline copy re-opens "
                    "the #1082 class",
                )

    def test_the_check_step_stays(self):
        # Fact 6. The clean-window resolution step and the summary
        # step's PATROL_ACTION expression read
        # steps.check.outputs.exists; deleting the dedup-passthrough
        # step (the merge makes its OUTPUT capture look redundant)
        # leaves both reading the empty string.
        self.assertIn(
            _CHECK_STEP_NAME,
            self.workflow_text,
            "startup-failure-patrol.yml lost its "
            "'Check for existing open issue' step: the clean-window "
            "resolution step and the summary's PATROL_ACTION "
            "expression read steps.check.outputs.exists, which no "
            "step would then supply",
        )


if __name__ == "__main__":
    unittest.main()
