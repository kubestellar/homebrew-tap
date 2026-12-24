#!/usr/bin/env python3
"""Parity test: the bash and Python owners of the clean-window all-clear
heading must agree, byte for byte.

scripts/startup_failure_patrol.sh's ``clean-window-body`` mode (bash)
renders the comment the burst-tracking issue's close condition treats as
the all-clear evidence, and scripts/check_burst_tracker_closes.py's
``CLEAN_WINDOW_HEADING`` (Python) is the byte-exact key its
``classify_close`` accepts as that evidence (kubestellar/homebrew-tap
#897). Each side has its own unit tests, but until this module nothing
asserted the two agreed: the bash suite pins the heading the renderer
prints, the Python suite pins the constant the audit matches, and a
wording change that updates the bash renderer and its own shell test in
the same PR leaves every suite green while the audit silently classifies
every genuinely-compliant close as a contract violation (verified
red-first: with both files edited together, 36/36 shell tests and all
python tests passed on a broken contract).

This mirrors the existing bash/Python parity tests for the CI-summary
contract (scripts/test_emit_summary_parity.py) and the release-triple
extraction (scripts/test_verify_release_artifacts_parser_parity.py).

The contract's other half - the tracker TITLE the audit filters on and
the patrol workflow's filing step writes - is already pinned across
modules by test_check_burst_tracker_closes.py's
test_tracker_title_is_the_stable_filing_key; the heading was the one
hand-synced string of the same contract left unpinned.

Two assertions:

  1. the rendered clean-window-body output's first line is exactly the
     Python ``CLEAN_WINDOW_HEADING`` (the audit's ``startswith`` match
     means the heading must lead the comment body, so the first line is
     the compared unit); and
  2. the bash renderer's own heading printf line carries the same
     string, so a drift caught by assertion 1 can always be located by
     grepping for the heading in the bash source (the printf is the
     single source of the rendered text).

Runs the real script with the same env-var discipline
test_startup_failure_patrol.clean-window.sh uses (NOW/LOOKBACK_HOURS/REPOSITORY
pinned, no network: the mode only renders text).
"""

import os
import subprocess
import unittest
from pathlib import Path

import check_burst_tracker_closes as gate

SCRIPTS_DIR = Path(__file__).resolve().parent
PATROL_SCRIPT = SCRIPTS_DIR / "startup_failure_patrol.sh"
REPO_ROOT = SCRIPTS_DIR.parent


def _render_clean_window_body() -> str:
    """Run the real clean-window-body mode and capture its stdout."""
    env = {
        **os.environ,
        "NOW": "2026-12-07 04:00 UTC",
        "LOOKBACK_HOURS": "26",
        "REPOSITORY": "kubestellar/homebrew-tap",
    }
    env.pop("PATROL_RUN_URL", None)
    run = subprocess.run(
        ["bash", str(PATROL_SCRIPT), "clean-window-body"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=str(REPO_ROOT),
    )
    if run.returncode != 0:
        raise AssertionError(
            "startup_failure_patrol.sh clean-window-body failed "
            "(exit {}): {}".format(run.returncode, run.stderr.strip()[:200])
        )
    return run.stdout


class CleanWindowHeadingParityTests(unittest.TestCase):
    def test_rendered_first_line_equals_the_audit_heading(self):
        # The audit's classify_close accepts a comment only when its
        # body startswith CLEAN_WINDOW_HEADING, so the patrol's rendered
        # comment must lead with exactly that string. A rendered first
        # line that differs by so much as an underscore or a word order
        # makes every compliant close read as a violation (and, before
        # the live mode is wired, nothing would notice).
        body = _render_clean_window_body()
        first_line = body.splitlines()[0] if body.splitlines() else ""
        self.assertEqual(
            first_line,
            gate.CLEAN_WINDOW_HEADING,
            "the patrol's clean-window-body heading and the close "
            "audit's CLEAN_WINDOW_HEADING have drifted apart: the "
            "renderer prints {!r} but the audit matches {!r}. Fix the "
            "two together - the audit's all-clear detection and the "
            "patrol's rendered evidence must stay byte-identical "
            "(kubestellar/homebrew-tap#897's contract)".format(
                first_line, gate.CLEAN_WINDOW_HEADING
            ),
        )

    def test_audit_heading_appears_in_the_patrol_source(self):
        # The rendered comparison above catches any drift, but this
        # source-level pin is the greppable pointer: when the parity
        # assertion fails, the bash side's printf line is where the
        # fix lands, and this assertion names that line directly. It
        # also fails early if the renderer ever stops printing the
        # heading via a literal (e.g. assembles it from parts), which
        # would make the heading contract invisible to grep.
        # The per-mode split moved the renderer body into
        # scripts/patrol-modes/clean-window-body.sh; the pin follows
        # the body.
        patrol_text = (
            SCRIPTS_DIR / "patrol-modes" / "clean-window-body.sh"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "printf '%s\\n" % gate.CLEAN_WINDOW_HEADING,
            patrol_text,
            "startup_failure_patrol.sh no longer renders the "
            "clean-window heading from a single literal printf line; "
            "check_burst_tracker_closes.py's CLEAN_WINDOW_HEADING and "
            "the renderer must move together",
        )


if __name__ == "__main__":
    unittest.main()
