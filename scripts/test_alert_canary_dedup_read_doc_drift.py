#!/usr/bin/env python3
r"""Drift tests pinning the canary's dedup read-shape claims to
``alert-canary.yml``'s actual state, in both directions.

``scripts/workflow_failure_notify.sh``'s ``check-existing-issue`` mode
makes a failed ``gh issue list`` query fatal (exit 1 with a diagnostic,
never an ``exists=false`` line) — the failed-query-is-fatal policy it
gained on 2026-12-08. The alert workflow and the startup-failure patrol
read that mode with a plain capture into a variable, so the mode's exit
status reaches the step and a dead query reds the job. The canary's two
liveness steps (``Check alert workflow ran in last 24h`` and ``Check
startup-failure patrol ran in last 24h``) read the same mode through a
``| sed -n 's/^issue_number=//p'`` pipeline, and under a GitHub ``run:``
block's default ``bash -e`` (no pipefail) a pipeline's status is the
*last* command's, so ``sed``'s 0 swallows the mode's exit 1: a dead
dedup query reads as *no open issue* and the step files a duplicate
``workflow-failure`` issue for an alarm an open issue already tracks.
The run-count read in the same step was deliberately reworked away from
exactly this shape (PR #849's commit message: "a ``| sed`` pipeline
would return sed's status 0 under this step's default bash -e (no
pipefail) and swallow the mode's exit 1"), so the canary carries the
swallow its own sibling read was fixed of.

The read-shape flip lives under ``.github/workflows/`` (the two read
lines of ``alert-canary.yml``), which needs a workflows-capable lane or
a maintainer. This suite is the record half that flip must satisfy,
the same two-half shape the patrol-liveness (#837), weekly-liveness
(#877), PR-filter-parity (#866) and canary-watch (#926) entries took:

- while a canary step still reads the mode through a sed pipeline, the
  runbook's dead-dedup-query paragraph must state the canary's gap (a
  red canary run whose dedup query died DID file a duplicate issue —
  the inverse of the nothing-was-filed contract the alert workflow and
  the patrol carry), and the SLO doc's Alert-canary health entry must
  carry the pending clause rather than imply the mode's
  failed-query-is-fatal policy reaches the canary;
- once every ``check-existing-issue`` read in ``alert-canary.yml`` is a
  plain capture (no sed pipeline between the mode and the ``$(``),
  the pending wording must be dropped in the same PR that flips the
  reads, so neither doc keeps describing a swallow that no longer
  exists.

Detection is deliberately on the read shape — a non-comment line of
``alert-canary.yml`` whose command substitution pipes the mode into
``sed`` — not on step names or prose mentions, so any future read
shape that swallows the exit status re-arms the pending branch, and the
capture-then-strip flip arms the wired branch no matter which exact
variable names carry it.

The paragraph's triage pointer is also held to the canary's actual
step inventory (the #1055 pointer class, folded into the dedupe
tracker as issue #1096's component finding): the runbook's
dead-dedup-query paragraph opens by telling a responder to open the
``Check for existing open issue`` step log of a red run, and that
step name belongs to the alert workflow and the patrol — both still
carry a step of that name — while the canary carries no step of that
name and never did (its dedup runs inside the tested ``file-alarm``
mode each detector step invokes since the #1091/#1095 re-points, so
the diagnostic lands in the invoking detector step's log). While the
canary holds no such step, the paragraph must not present the step
name as the canary's dedup step; the canary's arm of the paragraph
names the detector-step reality and the record's ``query_error``
legs instead. A future canary step that legitimately takes the name
(or a full paragraph rewrite that stops naming steps for the canary)
re-trips the pin and forces the paragraph along in the same PR.

Only the standard library is used, matching the wiring-state suites;
``unittest_summary.sh``'s ``test_*.py`` glob discovers this module from
``validate-formulae.yml``'s PR, push and daily runs — the daily
scheduled run is what keeps a doc-only PR that skips the dorny paths
filter honest.
"""

import re
import unittest
from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages
from lib_wiring_doc_drift import reflow_safe

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DOC = slo_pages()
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"

# The swallowed read: a command substitution that invokes the mode and
# pipes it into sed before the status lands. The `\` line-continuation
# and free whitespace are both allowed: the live shape is
#   EXISTING=$(scripts/workflow_failure_notify.sh check-existing-issue \
#     | sed -n 's/^issue_number=//p')
_PIPED_READ_RE = re.compile(
    r"\$\(\s*scripts/workflow_failure_notify\.sh\s+check-existing-issue"
    r"(?:\s*\\\n)?[^\n]*\|\s*sed\b"
)

# The mode's non-comment invocation lines, wiring-state style: any
# executed line naming the mode (a comment-only mention counts for
# nothing). Issue #1092's rename guidance applies: the
# check-existing-issue reads the canary carried moved inside the
# file-alarm mode when issue #1084's workflow half re-pointed all five
# alert-canary filing sites at it, so the read this suite pins is the
# mode the workflow now invokes for its dedup-then-file decision.
_MODE_INVOCATION_RE = re.compile(r"workflow_failure_notify\.sh\s+file-alarm")

# The runbook's pending clause, anchored to this entry's own subject
# (the canary) so a sibling entry's pending wording cannot satisfy or
# trip either branch — the #884 lesson the family's older suites
# learned. Whitespace-flexible so a cosmetic re-wrap keeps the pin
# passing; any wording change still trips it.
RUNBOOK_PENDING_RE = re.compile(
    r"The canary is not in that contract yet", re.IGNORECASE
)

# The pre-correction claim in the runbook's dead-dedup paragraph: the
# original wording said the canary's dedup step fails the job and files
# nothing, which the piped read voids. Its reappearance while the read
# is still piped is the exact drift this suite exists to catch.
RUNBOOK_LIVE_CLAIM_RE = re.compile(
    r"red run of the alert workflow,\s+the patrol,\s+or the canary"
)

# The SLO doc's pending clause, anchored to the Alert-canary health
# entry's own subject (the dedup read).
SLO_PENDING_RE = re.compile(
    r"The canary's dedup read\s+does not yet carry the"
    r"\s+failed-query-is-fatal policy"
)

# The triage pointer's step name: the two workflows that still carry
# a dedup step (the alert workflow and the patrol) name it; the
# canary has no step of that name (its dedup runs inside the
# file-alarm mode each detector step invokes), so the paragraph must
# not present that step name as the canary's. The paragraph's
# opening clause is the shape pinned, not its whole text: the
# per-workflow split can be reworded freely as long as no clause
# binds the step name to the canary.
PARAGRAPH_STEP_NAME = "Check for existing open issue"

# The drifted binding shape: a sentence that names the canary in a
# subject list and then attributes the step name to that list's
# runs (the live drift — "A red run of the alert workflow, the
# patrol, or the canary whose `Check for existing open issue` step
# log says ..."). Whitespace-flexible between the list's commas and
# the step name so a cosmetic re-wrap keeps the pin passing while
# the binding itself still trips it. The step name is matched as a
# backtick-quoted literal so a passing mention of the words outside
# the quoted-step form does not fire.
RUNBOOK_CANARY_STEP_BINDING_RE = reflow_safe(
    "canary whose `Check for existing open issue`"
)

# The corrected canary arm's pointer (the forward pin), both halves
# as reflow-safe phrases: the diagnostic lives in the detector step
# that invoked the mode, and the record's query_error legs carry
# the dead-query state. Either order satisfies the pin (the arm may
# lead with the record legs and close with the step, or the
# reverse), so a reworded-but-complete arm keeps passing while an
# arm that drops either half trips it. The gap between the halves
# is matched with an inline-DOTALL window so the two phrases may
# sit on different lines of the wrapped paragraph.
RUNBOOK_CANARY_DETECTOR_POINTER_RE = re.compile(
    reflow_safe("the detector step that invoked it").pattern
    + r"(?s:.{0,400}?)"
    + reflow_safe("query_error").pattern
    + r"|"
    + reflow_safe("query_error").pattern
    + r"(?s:.{0,400}?)"
    + reflow_safe("the detector step that invoked it").pattern
)

# The canary's own step bullets, from the workflow's step headers:
# the inventory the paragraph's canary arm must not contradict.
_CANARY_STEP_RE = re.compile(r"^      - name: (.+)$", re.MULTILINE)


def _canary_step_names(workflow_text: str) -> list[str]:
    """Every step name ``alert-canary.yml`` declares."""
    return _CANARY_STEP_RE.findall(workflow_text)


def _mode_lines(workflow_text: str) -> list[str]:
    """Non-comment lines of ``workflow_text`` invoking the mode."""
    return [
        line
        for line in workflow_text.splitlines()
        if _MODE_INVOCATION_RE.search(line)
        and not line.lstrip().startswith("#")
    ]


def _piped_read_lines(workflow_text: str) -> list[str]:
    """Lines whose mode invocation is piped into sed (the swallow)."""
    hits = []
    lines = workflow_text.splitlines()
    for index, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            continue
        if not _MODE_INVOCATION_RE.search(line):
            continue
        # The pipe may sit on the same line or on the continued line
        # (the live shape breaks after the mode with a backslash).
        window = line
        if line.rstrip().endswith("\\") and index + 1 < len(lines):
            window = line + "\n" + lines[index + 1]
        if _PIPED_READ_RE.search(window):
            hits.append(line)
    return hits


class AlertCanaryDedupReadDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.mode_lines = _mode_lines(cls.canary_text)
        cls.piped_reads = _piped_read_lines(cls.canary_text)
        cls.canary_steps = _canary_step_names(cls.canary_text)

    @property
    def fixed(self) -> bool:
        """True when every canary read of the mode is a plain capture."""
        return bool(self.mode_lines) and not self.piped_reads

    def test_detector_is_decided_not_assumed(self):
        # The detector itself: the canary must invoke the mode on at
        # least one non-comment line, or this suite's branch key has
        # nothing to key on. A rename of the script or the mode trips
        # here rather than silently passing every other case through a
        # failed regex; the rename updates this file in the same PR.
        self.assertNotEqual(
            self.mode_lines,
            [],
            "alert-canary.yml no longer invokes check-existing-issue on"
            " a non-comment line; if the mode or script was renamed,"
            " update the regexes in"
            " scripts/test_alert_canary_dedup_read_doc_drift.py in the"
            " same PR",
        )

    def test_runbook_matches_read_shape(self):
        if self.fixed:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "every check-existing-issue read in alert-canary.yml is"
                " a plain capture, but the runbook still says the"
                " canary is not in the dead-dedup contract; drop the"
                " pending paragraph in the same PR that flips the"
                " reads",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "a canary step still reads check-existing-issue through"
                " a sed pipeline (which swallows the mode's fatal exit"
                " 1 under bash -e without pipefail), but the runbook's"
                " dead-dedup-query paragraph no longer states the"
                " canary's gap; a red canary run that DID file a"
                " duplicate issue is being triaged as"
                " nothing-was-filed",
            )

    def test_runbook_live_claim_absent_while_piped(self):
        # The strongest form of the drift: the original paragraph
        # claimed the canary's dedup step fails the job and files
        # nothing. While any read is still piped that claim is false
        # for the canary; once every read is a plain capture the
        # wording is free to return.
        if self.fixed:
            self.skipTest(
                "canary dedup reads are plain captures; inclusive"
                " wording allowed"
            )
        self.assertNotRegex(
            self.runbook_text,
            RUNBOOK_LIVE_CLAIM_RE,
            "the runbook's dead-dedup-query paragraph still lists the"
            " canary among the workflows whose dedup step fails the"
            " job, while a canary read still pipes the mode into sed"
            " and swallows its exit 1; the canary must be carved out"
            " until the read flip lands",
        )

    def test_slo_doc_matches_read_shape(self):
        if self.fixed:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "every check-existing-issue read in alert-canary.yml is"
                " a plain capture, but the SLO doc's Alert-canary"
                " health entry still carries the pending dedup-read"
                " clause; drop it in the same PR that flips the reads",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "a canary step still reads check-existing-issue through"
                " a sed pipeline, but the SLO doc's Alert-canary health"
                " entry no longer states that the canary's dedup read"
                    " does not carry the failed-query-is-fatal policy;"
                " the entry implies a contract the read shape voids",
            )

    def test_docs_name_the_drift_suite(self):
        # Both docs must keep pointing at this suite in either state,
        # so an applier who needs the flip's contract can find the pin
        # from either document.
        for name, text in (
            ("docs/slo.md", self.slo_text),
            ("runbook", self.runbook_text),
        ):
            with self.subTest(doc=name):
                self.assertIn(
                    "test_alert_canary_dedup_read_doc_drift",
                    text,
                    f"{name} no longer links"
                    " test_alert_canary_dedup_read_doc_drift.py; the"
                    " read-shape pin is the spec for the flip",
                )

    def test_runbook_does_not_name_a_step_the_canary_lacks(self):
        # The triage pointer, both directions (the #1055 pointer
        # class): while alert-canary.yml carries no
        # "Check for existing open issue" step, the runbook's
        # dead-dedup paragraph must not bind that step name to the
        # canary — a responder following it on a red canary run
        # finds no step of that name to open, and the diagnostic it
        # keys on lives in whichever detector step invoked the
        # file-alarm mode. The paragraph may still name the step for
        # the alert workflow and the patrol (both carry it), so the
        # pin is the canary's own binding, not the name's presence.
        if PARAGRAPH_STEP_NAME in self.canary_steps:
            self.skipTest(
                "the canary carries a 'Check for existing open"
                " issue' step; naming it for the canary is accurate"
            )
        self.assertNotRegex(
            self.runbook_text,
            RUNBOOK_CANARY_STEP_BINDING_RE,
            "the runbook's dead-dedup paragraph binds the"
            f" '{PARAGRAPH_STEP_NAME}' step name to the canary, but"
            " alert-canary.yml carries no step of that name (its"
            " dedup runs inside the file-alarm mode each detector"
            " step invokes, so the diagnostic lands in the invoking"
            " step's log); name the detector-step reality and the"
            " record's query_error legs for the canary instead, or"
            " give the canary a step of that name and keep this"
            " wording",
        )

    def test_runbook_names_the_canarys_real_triage_pointer(self):
        # The forward half of the pointer pin: the paragraph's canary
        # arm must actually carry the corrected pointer (the
        # detector-step reality plus the record's query_error legs),
        # so the fix cannot be to simply stop mentioning the canary.
        # Anchored to the dead-dedup paragraph's own opening clause
        # (the triage instruction), which the corrected arm shares
        # with its siblings.
        if PARAGRAPH_STEP_NAME in self.canary_steps:
            self.skipTest(
                "the canary carries a 'Check for existing open"
                " issue' step; the step-name pointer is the honest"
                " form"
            )
        self.assertRegex(
            self.runbook_text,
            RUNBOOK_CANARY_DETECTOR_POINTER_RE,
            "the runbook's dead-dedup paragraph no longer tells a"
            " responder reading a red CANARY run where its dedup"
            " diagnostic lives: the canary's arm must name the"
            " detector step that invoked the file-alarm mode and"
            " the CANARY_SUMMARY record's query_error legs (the"
            " #978 contract the canary section already teaches)",
        )


if __name__ == "__main__":
    unittest.main()
