#!/usr/bin/env python3
r"""Drift tests for the 2026-12-06 patrol first-run recurrence record.

The startup-failure patrol - the only detector for the
``pull_request_target`` ``startup_failure`` burst class - completed its
first successful run ever on 2026-12-06 08:19:11 UTC (run 47627256495,
``schedule`` event), 24 hours after its only prior run (2026-12-05
08:19:02Z, run 47498459354) failed at ``Set up job`` on the mistyped
``actions/checkout`` pin that #843 fixed at 12:48:51Z on 2026-12-05.

That first completed run is load-bearing for three facts the runbook and
``docs/slo.md`` now record, and these tests fail if any of them is
dropped or weakened:

1. **The run happened and was a schedule run.** The patrol's
   verification story ("passes on ``main`` means a completed patrol run")
   had zero completed runs to point at until 2026-12-06; the fix's own
   Closing-the-Loop verification rule (landed in #854, *after* the #843
   fix it retrofits) was satisfied by the cron, not by the dispatch the
   rule prescribes. The runbook and SLO doc both cite the run id and its
   outcome, so an operator reading either learns the patrol has actually
   detected a burst at least once, not only in its test suite.
2. **The burst it detected was real, current and external.** The run
   filed issue #867 listing exactly 112 in-class runs across 17 branches
   in its 26-hour window (cross-validated against the Actions API on
   2026-12-06: 96 + 16 runs between 2026-12-05T06:19:11Z and
   2026-12-06T08:19:11Z), the same zero-jobs / 404-logs signature as the
   2026-12-04 event, still correlated across all five sibling
   ``kubestellar/*`` repositories into the morning of 2026-12-06, with
   the four workflow files unchanged since ``bf2132a`` (2026-11-10) -
   the external classification, not a repo-local regression.
3. **The dispatch rule was violated a second time, and the cost is
   measured.** #843's fix landed 2026-12-05 12:48:51Z; no
   ``workflow_dispatch`` run followed; the next patrol execution was the
   2026-12-06 08:13 UTC cron. Every in-class run between the fix and
   that cron (65 in this repository between 2026-12-05T13:18:58Z and
   2026-12-06T06:34:42Z, verified 2026-12-06) stayed invisible to the
   only detector for those ~19.5 hours - the exact cost the Closing the
   Loop dispatch rule exists to prevent, incurred again one day after
   the rule landed. The record keeps the rule honest: it states the
   rule's first live test was failed by the process that landed it.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks the
file up through ``scripts/unittest_summary.sh``'s ``test_*.py`` glob, so
no wiring edit is needed for these assertions to run in CI.

Multi-line phrases are pinned as whitespace-flexible regexes (the
``\\s+``-joined ``_reflow_safe`` style documented in
``scripts/test_patrol_fix_verification_doc_drift.py``) rather than
literals with embedded newlines and indentation: a cosmetic re-wrap of
either doc that only changes line breaks keeps the meaning and must not
fail these tests, while dropping or rewording the pinned phrase still
trips the assertion.
"""

import re
import unittest
from pathlib import Path


# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DOC = REPO_ROOT / "docs" / "slo.md"


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Compile a phrase into a whitespace-flexible regex pin (the
    ``\\s+``-joined style of
    ``scripts/test_patrol_fix_verification_doc_drift.py``): whitespace
    runs become ``\\s+``, so a cosmetic re-wrap of the doc still
    matches while dropping or rewording the phrase still trips the
    assertion. Kept local (not imported) so this module stays
    standalone-runnable like its siblings."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The recurrence record subsection the 2026-12-06 event extends. The
# 2026-12-04 record it names stays intact (its own drift suite pins it);
# the new paragraph is the same record shape applied to the detected
# recurrence.
RECURRENCE_2026_12_06_HEADING = (
    "#### The burst recurred, and the patrol caught it (2026-12-06"
    " recurrence record)"
)
FIRST_RUN_ID = "47627256495"
FIRST_RUN_TIME = "2026-12-06 at 08:19:11 UTC"
BURST_ISSUE = "#867"
BURST_COUNT = "112 in-class runs"
BURST_BRANCHES = "17 branches"
SECOND_DISPATCH_GAP = "65 in-class runs"
SIBLING_STILL_FAILING = "console-marketplace` at 06:53:08Z"
# The unchanged-files half of the classification pin. The raw commit
# hash/date phrase alone is satisfied verbatim by the carried-over
# 2026-12-04 record's "Why it is not a local defect" section, so the
# unique evidence of the 2026-12-06 re-derivation - the ``f81cce8``
# affected-head example - is pinned alongside it; deleting the new
# classification bullet leaves the old text still matching, which is
# exactly the inheritance the test exists to prevent.
WORKFLOW_FILES_UNCHANGED_SINCE = "bf2132a` (2026-11-10"
AFFECTED_HEAD_EXAMPLE = "f81cce8"

# docs/slo.md's companion sentence: the patrol coverage paragraph's
# record of the first completed run and the burst issue it filed, pinned
# as a reflow-safe regex (see the module docstring) rather than a
# newline-embedded literal, so a cosmetic re-wrap of the SLO doc does
# not fail the assertion while dropping the phrase still does.
SLO_FIRST_COMPLETED_RUN_RE = _reflow_safe(
    "first completed run (2026-12-06 08:19 UTC, filing #867)"
)

# The 2026-12-07 second firing: the patrol's second live detection and
# its first filing of a fresh tracker (the Dec-6 one, #867, had been
# closed completed at 06:11:38Z, so no open tracker existed to comment
# on). Pinned so the record cannot silently regress to a single-firing
# framing, exactly the way the 2026-12-06 pins guard the first.
RECURRENCE_2026_12_07_HEADING = (
    "#### The burst's second day, and the patrol's second firing"
    " (2026-12-07 record)"
)
SECOND_FIRING_RUN_ID = "47779961955"
SECOND_FIRING_ISSUE = "#890"
SECOND_FIRING_COUNT = "92 in-window runs"
SECOND_FIRING_BRANCHES = "17 branches"

# The 2026-12-08 third firing: the patrol's third consecutive daily
# detection, and the first whose fresh filing was *caused* by a
# premature close of the prior tracker (record PR #893's `Closes #890`
# keyword closed the Dec-7 tracker at 2026-12-07T11:23:15Z while the
# burst was verifiably live, so the patrol had no open tracker to
# comment on and forked the count record into a third issue, #906).
# Pinned for the same reason as the Dec-7 constants: without them the
# firing history can silently regress to a two-day framing.
RECURRENCE_2026_12_08_HEADING = (
    "#### The burst's third day, and the patrol's third firing"
    " (2026-12-08 record)"
)
THIRD_FIRING_RUN_ID = "48018710200"
THIRD_FIRING_ISSUE = "#906"
THIRD_FIRING_COUNT = "66 in-window runs"
THIRD_FIRING_BRANCHES = "15 branches"
# The premature-close causal chain unique to this firing: the closing
# keyword, the closed tracker, and the audit verdict that flags it.
THIRD_FIRING_CLOSING_PR = "#893"
THIRD_FIRING_CLOSED_TRACKER = "#890"
THIRD_FIRING_KEYWORD = "closed at 2026-12-07T11:23:15Z by the merge of the"
# The Closing the Loop receipt line: the predicted cost realized on the
# next firing, so the ban's scope statement is anchored to the event
# that proved it, not left as an abstract warning.
CLOSE_COST_RECEIPT = "That cost was realized on the very"
CLOSE_COST_RECEIPT_ISSUE = "third fresh issue"
# The org-wide still-100% line's unique evidence: the newest success
# timestamp for this repository, which dates the zero-success streak.
THIRD_FIRING_LAST_SUCCESS = "2026-11-30T07:49:54Z"

# The 2026-12-09 fourth firing: the patrol's fourth consecutive daily
# detection and the first to *comment* on the open tracker instead of
# filing a fresh one. The Dec-8 tracker #906 had been keyword-closed by
# record PR #909's `Fixes #906` at 2026-12-08T19:00:43Z (the third
# premature close) and reopened bare at 2026-12-09T04:31:44Z on live
# evidence; because the reopen held, the patrol's dedup step found the
# open tracker, commented the Dec-9 window on its timeline and set
# ``action: comment`` - the count record continued on one timeline for
# the first time in this burst. Pinned for the same reason as the
# Dec-7/Dec-8 constants: without them the firing history can silently
# regress to a three-day framing, and the reopen rule's positive
# control disappears.
RECURRENCE_2026_12_09_HEADING = (
    "#### The burst's fourth day, and the patrol's first"
    " comment-continuation (2026-12-09 record)"
)
FOURTH_FIRING_RUN_ID = "48260730204"
FOURTH_FIRING_COMMENT = "7545037669"
FOURTH_FIRING_COUNT = "64 in-window runs"
FOURTH_FIRING_BRANCHES = "12 branches"
FOURTH_FIRING_ACTION = '"action":"comment"'
# The close-and-reopen causal chain unique to this firing: the keyword
# close that killed the tracker, and the bare reopen that restored it.
FOURTH_FIRING_CLOSING_PR = "#909"
FOURTH_FIRING_CLOSED_AT = "2026-12-08T19:00:43Z"
FOURTH_FIRING_REOPENED_AT = "2026-12-09T04:31:44Z"
# The zero-success streak's dated anchor for this firing (unchanged
# from Dec-8: the streak held a fourth day).
FOURTH_FIRING_LAST_SUCCESS = "2026-11-30T07:49:54Z"

# The 2026-12-09 fifth-day record: the burst ended by root-cause
# remedy, not by the window drifting clean. The repository owner
# applied Actions policy 28097 (re-allowing ``pull_request_target``)
# at ~15:38Z, the owner closed the count-record tracker #906 at
# 15:40:12Z on that evidence, and the two present-tense count-record
# sentences the Dec-8/Dec-9 records carried (``#906 is the running
# count record`` / ``#906 remains the running count record``) flipped
# to the finalized form. Pinned so (a) the end-by-remedy shape stays
# recorded with its boundary runs, (b) the close-audit VIOLATION line
# for #906 has its ruling in the runbook rather than reading as an
# unexplained defect, (c) the expected fifth-tracker filing on the
# 2026-12-10 patrol and the first-clean-window date (2026-12-11) stay
# stated for the responder who reads the runbook first, and (d) the
# stale present-tense phrasing cannot return silently.
RECURRENCE_2026_12_09_END_HEADING = (
    "#### The burst's fifth day, and its end by remedy"
    " (2026-12-09 record)"
)
END_POLICY_ID = "28097"
END_FIRST_HEALTHY_RUN = "48338942930"
END_FIRST_SUCCESS_RUN = "48351494657"
END_LAST_IN_CLASS_RUN = "48329667662"
END_DAY_COUNT = "43 in-class runs"
END_TRACKER_CLOSED_AT = "2026-12-09T15:40:12Z"
END_FINALIZED_CLAUSE = "The record is finalized, not rotated"
# The audit ruling pin, updated with the audit's own owner-ruling
# recognition (the `OK - owner-ruling close` form): the record still
# rules the historical VIOLATION line expected (past tense now) and
# carries the ruling's evidence forward, so the compliant verdict a
# later audit run prints for #906 has its cause in the runbook.
END_AUDIT_RULING = _reflow_safe("that line was **expected**")
END_AUDIT_RULING_RECOGNIZED = _reflow_safe(
    "The audit has since learned to read that ruling from the evidence"
    " itself"
)
END_FIFTH_TRACKER_GUIDANCE = "fifth tracker for the burst's tail"
END_FIRST_CLEAN_WINDOW = "2026-12-11 08:13"
# The stale forms the finalized record replaced: either surviving in
# the runbook means the count-record contract is being read as live
# against a closed tracker, the exact drift this record fixes.
STALE_PRESENT_TENSE_SENTENCES = (
    "#906 is the running count",
    "#906 remains the",
)

# The 2026-12-10 sixth-firing record: the fifth tracker the fifth-day
# record predicted arrived exactly as specced (run 48504581852 at
# 08:26:11Z, ``action: issue``, 22 in-window runs across 5 branches,
# all pre-recovery tail; issue #945 filed 08:26:22Z), the post-policy
# inversion held through the patrol moment (52 runs from 15:38:49Z
# Dec 9 through 08:26:30Z Dec 10: 27 success / 25 skipped / zero
# ``startup_failure``), and the run's audit step printed the pre-#938
# verdict form because its checkout (head ``4d108cb``, 08:26:12Z)
# landed five minutes before #938 merged (08:31:43Z). Pinned so
# (a) the prediction has its receipt - the record chain cannot end at
# a prediction whose filing already exists, (b) the audit-count
# discrepancy between the Dec-10 log (3 closes) and the Dec-11 log
# (6 closes) has its cause recorded instead of reading as a script
# regression, and (c) the responder guidance against the live
# tracker (#945 open until the 2026-12-11 clean-window all-clear)
# stays stated in the chain, not only in the fifth-day record's
# forward-looking sentence.
RECURRENCE_2026_12_10_HEADING = (
    "#### The predicted fifth tracker arrived, and the audit step"
    " ran five minutes behind #938 (2026-12-10 record)"
)
SIXTH_FIRING_RUN_ID = "48504581852"
SIXTH_FIRING_TRACKER = "#945"
SIXTH_FIRING_ACTION = '"action":"issue"'
SIXTH_FIRING_COUNT = "22 in-window in-class runs across 5 branches"
SIXTH_FIRING_LAST_RUN = "14:54:44Z"
SIXTH_FIRING_INVERSION = "27 `success`, 25 `skipped`"
SIXTH_FIRING_AUDIT_RACE_CAUSE = "4d108cb"
# The two audit-verdict forms the race compares: pinned whitespace-
# flexible (the reflow_safe rule) because the record wraps both
# strings across lines - a cosmetic re-wrap must not fail the pin,
# while dropping or rewording either form still trips it.
SIXTH_FIRING_OLD_AUDIT_FORM = _reflow_safe(
    "3 closed tracker(s), 3 contract violation(s)"
)
SIXTH_FIRING_WIDENED_AUDIT_FORM = _reflow_safe(
    "3 tracker(s), 6 close(s), 6 contract violation(s)"
)
SIXTH_FIRING_FIRST_WIDENED_SLOT = "2026-12-11 08:13 UTC slot is the first"
SIXTH_FIRING_CLOSE_WINDOW = "keep #945 open until the"

# The 2026-12-10 second record (the owner's detector-replay close of
# #945): eleven minutes after the sixth-day record was committed
# (``ef8cf64``, 14:24:29Z), the
# repository owner closed the fifth tracker directly with a closing
# rationale - the re-file is detector replay, the per-repo
# ``pull_request_target`` policy (28097) already fixed the root
# cause, and the patrol's 26-hour lookback still reaches pre-policy
# runs. The same owner closed the sibling burst trackers org-wide in
# the same minute. Pinned so (a) the override of the sixth-day
# responder guidance is recorded with its evidence instead of leaving
# the keep-open contract reading as live against a closed tracker,
# (b) the promised-but-unreachable 2026-12-11 clean-window artifact
# (the comment step requires an open tracker) cannot be waited for,
# (c) a future patrol re-file is triaged as replay per the ruling,
# not as a new burst cycle, and (d) the owner's named-but-untracked
# detector follow-up is visible to the next reader.
REPLAY_CLOSE_HEADING = (
    "#### The owner closed the fifth tracker as detector replay"
    " (2026-12-10 second record)"
)
REPLAY_CLOSE_TIMESTAMP = "2026-12-10T14:35:01Z"
REPLAY_CLOSE_SUPERSEDED_MARK = "superseded 2026-12-10T14:35:01Z"
REPLAY_CLOSE_POLICY_ID = (
    "(this repository's is policy 28097, applied 2026-12-09 ~15:38 UTC)"
)
REPLAY_CLOSE_SIBLING_LINE = "`kubestellar-mcp#1502` was reopened and"
REPLAY_CLOSE_EXPECTED_AUDIT = "VIOLATION` line was"
# The recognition half of both rulings: the audit's owner-ruling form
# (what a fresh `--audit` run prints for #906 and #945), the API field
# it keys on, and the self-grant guard that keeps an agent lane from
# ruling its own close compliant.
REPLAY_CLOSE_OK_FORM = "OK - owner-ruling close"
REPLAY_CLOSE_ASSOCIATION_KEY = "`OWNER`/`MEMBER`"
REPLAY_CLOSE_NO_SELF_GRANT = "cannot self-grant"
REPLAY_CLOSE_NO_ALLCLEAR_CAN_LAND = _reflow_safe(
    "a clean Dec-11 window comments on nothing"
)
REPLAY_CLOSE_REFILE_GUIDANCE = "close it as a duplicate of the resolved root cause"
REPLAY_CLOSE_UNTRACKED_FOLLOWUP = (
    "named but not yet tracked"
)
# The merge-order fact this record must not get backwards (review
# finding on kubestellar/homebrew-tap#953): ``ef8cf64``'s 14:24:29Z
# is its *commit* time; the sixth-day record reached ``main`` only
# when PR #950 merged at 14:36:41Z, roughly 100 seconds *after* the
# 14:35:01Z close. The original wording claimed the record "merged
# eleven minutes before" the close, which a responder re-deriving
# the sequence from the timeline finds to be the opposite order.
REPLAY_CLOSE_MERGE_ORDER = _reflow_safe(
    "PR #950's merge at 14:36:41Z, roughly 100 seconds after this close"
)
REPLAY_CLOSE_STALE_MERGE_CLAIM = _reflow_safe(
    "eleven minutes after the sixth-day record above merged"
)

# The 2026-12-11 cutoff record (the console #25668 canonical fix,
# ported to this repository's shell copy after kubestellar-mcp#1553
# and console-marketplace#1284 landed theirs): the owner's named
# detector follow-up ("ignore runs older than the policy's
# activation") is now implemented, and this record pins it so the
# cutoff cannot silently disappear from the runbook while the
# re-file triage guidance above still relies on it. The shared
# activation instant is pinned in BOTH this file's runbook constant
# and the script's DEFAULT_POLICY_CUTOFF_ISO (the doc-drift rule the
# mcp and mp ports established): if either side drifts, one of these
# pins fails.
CUTOFF_RECORD_HEADING = (
    "#### The detector follow-up landed: the policy-activation"
    " cutoff (2026-12-11 record)"
)
CUTOFF_RECORDED_INSTANT = "2026-12-09T15:27:20Z"
CUTOFF_FALLBACK_LOUD = "loud on stderr, never silent"
CUTOFF_MALFORMED_REFUSAL = _reflow_safe(
    "A malformed value exits 1 instead of widening the window"
)
CUTOFF_EPOCH_ZERO = "1970-01-01) legitimately disables the cutoff"
CUTOFF_SLO_SENTENCE = _reflow_safe(
    "The patrol no longer re-files settled history"
)
CUTOFF_SLO_MECHANISM = _reflow_safe(
    "window holding only pre-policy runs reads as a clean"
)


class PatrolFirstRunRecurrenceDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The first-run record exists and cites the run.
    # ------------------------------------------------------------------
    def test_recurrence_record_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_06_HEADING,
            self.runbook_text,
            "the 2026-12-06 recurrence record subsection was renamed or "
            "removed; without it the patrol's first completed run and "
            "the live burst it detected have no record in the runbook "
            "the burst issue's body points readers at",
        )

    def test_record_cites_the_run_id_and_time(self):
        for fact in (FIRST_RUN_ID, FIRST_RUN_TIME):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-06 recurrence record no longer cites "
                    f"{fact!r}; the run id and its completion time are "
                    "what make the 'first completed run' claim "
                    "checkable from the Actions API",
                )

    def test_record_says_it_was_a_schedule_run(self):
        # The dispatch rule's first live test was failed by process, not
        # by the workflow: the cron verified the fix, not a dispatch.
        # The record must say which, or the rule reads as followed.
        self.assertIn(
            "following day's cron, not a `workflow_dispatch`",
            self.runbook_text,
            "the 2026-12-06 record no longer states the patrol's first "
            "completed run was the next day's cron rather than a "
            "workflow_dispatch; without that, the Closing the Loop "
            "dispatch rule reads as having been followed",
        )

    # ------------------------------------------------------------------
    # 2. The detected burst's shape is pinned.
    # ------------------------------------------------------------------
    def test_record_cites_the_filed_issue(self):
        self.assertIn(
            BURST_ISSUE,
            self.runbook_text,
            "the recurrence record no longer cites the burst issue the "
            "patrol filed; the issue is the patrol's only user-visible "
            "output and the record's evidence",
        )

    def test_record_pins_the_window_count(self):
        self.assertIn(
            BURST_COUNT,
            self.runbook_text,
            "the 2026-12-06 record no longer pins the 112 in-class run "
            "count; if the count changed (new runs verified on a later "
            "audit), update the record and this constant together "
            "rather than dropping the count",
        )

    def test_record_pins_the_branch_count(self):
        self.assertIn(
            BURST_BRANCHES,
            self.runbook_text,
            "the 2026-12-06 record no longer pins the 17-branch spread; "
            "the branch count is what shows the burst was org-activity "
            "wide, not confined to the branch that landed the fix",
        )

    def test_record_pins_the_external_classification(self):
        # The 2026-12-04 record's classification ladder (signature +
        # sibling correlation + unchanged files) is the part an operator
        # re-runs on a recurrence; the record must show it was applied,
        # not inherited. AFFECTED_HEAD_EXAMPLE is unique to the new
        # bullet: WORKFLOW_FILES_UNCHANGED_SINCE alone also appears
        # verbatim in the carried-over 2026-12-04 record, so without the
        # unique pin deleting the new bullet leaves the suite green.
        for fact in (
            SIBLING_STILL_FAILING,
            WORKFLOW_FILES_UNCHANGED_SINCE,
            AFFECTED_HEAD_EXAMPLE,
        ):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-06 record no longer cites {fact!r}; "
                    "the external classification must be re-derived per "
                    "recurrence (sibling correlation, unchanged "
                    "workflow files), not carried over from the "
                    "2026-12-04 record",
                )

    # ------------------------------------------------------------------
    # 3. The second dispatch-rule violation is recorded with its cost.
    # ------------------------------------------------------------------
    def test_record_cites_the_second_dispatch_gap(self):
        self.assertIn(
            SECOND_DISPATCH_GAP,
            self.runbook_text,
            "the 2026-12-06 record no longer cites the 65 in-class runs "
            "that stayed invisible between the #843 fix and the next "
            "cron; that figure is the measured cost of the second "
            "dispatch-rule violation and the reason the rule stays in "
            "the Closing the Loop section",
        )

    # ------------------------------------------------------------------
    # docs/slo.md agreement.
    # ------------------------------------------------------------------
    def test_slo_doc_no_longer_claims_only_one_scheduled_run(self):
        # docs/slo.md's patrol-coverage caveat said "the patrol's only
        # scheduled run to date" as of 2026-12-05; the 2026-12-06 run
        # made that stale. The SLO doc must carry the current state:
        # the patrol has completed runs, and its record of a burst is
        # only as complete as its cadence - the property stands.
        self.assertNotIn(
            "the patrol's only scheduled run to date",
            self.slo_text,
            "docs/slo.md still claims the patrol's only scheduled run "
            "is the 2026-12-05 failure; the 2026-12-06 08:19:11Z run "
            "completed successfully and filed #867, so the claim is "
            "stale - update the coverage caveat to the current run "
            "history in the same PR as this test",
        )

    def test_slo_doc_records_the_first_completed_run(self):
        # Pinned as a reflow-safe regex so a cosmetic re-wrap of the
        # SLO doc (line breaks or list indentation only) does not fail
        # the test; the words themselves are pinned exactly.
        self.assertRegex(
            self.slo_text,
            SLO_FIRST_COMPLETED_RUN_RE,
            "docs/slo.md's patrol coverage paragraph no longer records "
            "the patrol's first completed run and the burst issue it "
            "filed; an operator reading only the SLO doc should learn "
            "the patrol has detected a real burst, not only that it "
            "exists",
        )


    # ------------------------------------------------------------------
    # 4. The 2026-12-07 second firing (kubestellar/homebrew-tap#890).
    # ------------------------------------------------------------------
    def test_second_firing_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_07_HEADING,
            self.runbook_text,
            "the 2026-12-07 second-firing record subsection was renamed "
            "or removed; without it the patrol's second live detection "
            "(and the first one filed as a fresh tracker rather than a "
            "comment) has no record in the runbook the burst issue's "
            "body points readers at",
        )

    def test_second_firing_cites_the_run_and_issue(self):
        for fact in (SECOND_FIRING_RUN_ID, SECOND_FIRING_ISSUE):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-07 record no longer cites {fact!r}; "
                    "the run id and the auto-filed tracker are what "
                    "make the second-firing claim checkable from the "
                    "Actions API and the issue tracker",
                )

    def test_second_firing_pins_the_window_counts(self):
        for fact in (SECOND_FIRING_COUNT, SECOND_FIRING_BRANCHES):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-07 record no longer pins {fact!r}; "
                    "the run count and branch spread are the firing's "
                    "sizing basis; update them only with re-verified "
                    "API counts",
                )

    # ------------------------------------------------------------------
    # 5. The 2026-12-08 third firing (kubestellar/homebrew-tap#906).
    # ------------------------------------------------------------------
    def test_third_firing_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_08_HEADING,
            self.runbook_text,
            "the 2026-12-08 third-firing record subsection was renamed "
            "or removed; without it the patrol's third consecutive "
            "daily detection has no record in the runbook the burst "
            "issue's body points readers at",
        )

    def test_third_firing_cites_the_run_and_issue(self):
        for fact in (THIRD_FIRING_RUN_ID, THIRD_FIRING_ISSUE):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-08 record no longer cites {fact!r}; "
                    "the run id and the auto-filed tracker are what "
                    "make the third-firing claim checkable from the "
                    "Actions API and the issue tracker",
                )

    def test_third_firing_pins_the_window_counts(self):
        for fact in (THIRD_FIRING_COUNT, THIRD_FIRING_BRANCHES):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-08 record no longer pins {fact!r}; "
                    "the run count and branch spread are the firing's "
                    "sizing basis; update them only with re-verified "
                    "API counts",
                )

    def test_third_firing_records_the_premature_close_cause(self):
        # This firing filed rather than commented *because* record PR
        # #893's `Closes #890` keyword closed the prior tracker while
        # the burst was live - the exact cost the Closing the Loop
        # closing-keyword ban predicts. Without this pin the third
        # filing reads like ordinary dedup behavior (no open tracker)
        # and the ban's second realized cost disappears from the
        # record.
        for fact in (
            THIRD_FIRING_CLOSING_PR,
            THIRD_FIRING_CLOSED_TRACKER,
            THIRD_FIRING_KEYWORD,
        ):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-08 record no longer cites {fact!r}; "
                    "the causal chain from #893's closing keyword to "
                    "this firing's fresh filing is the measured cost "
                    "of the second premature close and must stay "
                    "checkable against the issue timeline",
                )

    def test_third_firing_pins_the_zero_success_streak_anchor(self):
        # "Still zero `pull_request_target` successes" is checkable
        # only against a dated anchor; the newest success timestamp is
        # that anchor for this firing's record.
        self.assertIn(
            THIRD_FIRING_LAST_SUCCESS,
            self.runbook_text,
            "the 2026-12-08 record no longer dates the newest "
            "`pull_request_target` success; without the timestamp the "
            "zero-success streak claim cannot be re-verified from the "
            "Actions API",
        )

    def test_closing_the_loop_carries_the_realized_cost_receipt(self):
        # The Closing the Loop widening bullet predicted the cost of a
        # premature close (a fresh issue instead of a dated comment);
        # the Dec-8 firing realized it. The receipt line pins the
        # prediction to the event that proved it, so the ban reads as
        # evidence-backed rather than precautionary.
        for fact in (CLOSE_COST_RECEIPT, CLOSE_COST_RECEIPT_ISSUE):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the Closing the Loop section no longer carries "
                    f"{fact!r}; the predicted cost of the #893 keyword "
                    "close was realized by the Dec-8 firing and the "
                    "receipt is what keeps the ban anchored to a real "
                    "event",
                )

    # ------------------------------------------------------------------
    # 6. The 2026-12-09 fourth firing: the first comment-continuation
    #    (kubestellar/homebrew-tap#906, comment 7545037669).
    # ------------------------------------------------------------------
    def test_fourth_firing_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_09_HEADING,
            self.runbook_text,
            "the 2026-12-09 fourth-firing record subsection was renamed "
            "or removed; without it the patrol's fourth consecutive "
            "daily detection - and the first that continued an open "
            "tracker by comment instead of filing fresh - has no record "
            "in the runbook the burst issue's body points readers at",
        )

    def test_fourth_firing_cites_the_run_and_comment(self):
        for fact in (FOURTH_FIRING_RUN_ID, FOURTH_FIRING_COMMENT):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-09 record no longer cites {fact!r}; "
                    "the run id and the comment anchor are what make the "
                    "fourth-firing claim checkable from the Actions API "
                    "and the issue timeline",
                )

    def test_fourth_firing_pins_the_window_counts(self):
        for fact in (FOURTH_FIRING_COUNT, FOURTH_FIRING_BRANCHES):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-09 record no longer pins {fact!r}; "
                    "the run count and branch spread are the firing's "
                    "sizing basis; update them only with re-verified "
                    "API counts",
                )

    def test_fourth_firing_pins_the_comment_action(self):
        # The whole point of this firing is `action: comment`: every
        # prior filing forked the count record because its predecessor
        # tracker had been closed. Without this pin the fourth firing
        # reads like just another detection and the positive control
        # for the reopen rule disappears from the record.
        self.assertIn(
            FOURTH_FIRING_ACTION,
            self.runbook_text,
            "the 2026-12-09 record no longer pins the patrol's "
            "`action: comment` summary; that action is what "
            "distinguishes this firing (a continuation on the open "
            "tracker) from the three fresh filings before it, and it "
            "is the positive control for the bare-reopen rule the "
            "prior day's record states",
        )

    def test_fourth_firing_records_the_close_and_reopen_chain(self):
        # This firing commented *because* the Dec-8 keyword close
        # (#909's `Fixes #906`) was reversed by a bare reopen on live
        # evidence at 04:31:44Z. The causal chain from the third
        # premature close to the first comment-continuation is the
        # measured benefit of the reopen rule; without these pins the
        # firing reads like routine dedup and the rule's payoff
        # disappears.
        for fact in (
            FOURTH_FIRING_CLOSING_PR,
            FOURTH_FIRING_CLOSED_AT,
            FOURTH_FIRING_REOPENED_AT,
        ):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-09 record no longer cites {fact!r}; "
                    "the chain from #909's keyword close through the "
                    "bare reopen to this firing's comment is the "
                    "evidence that reopening a prematurely closed "
                    "tracker preserves the count record, and must stay "
                    "checkable against the issue timeline",
                )

    def test_fourth_firing_pins_the_zero_success_streak_anchor(self):
        # "Still zero `pull_request_target` successes" is checkable
        # only against a dated anchor; the newest success timestamp is
        # that anchor for this firing's record (unchanged from Dec-8,
        # which is itself the point: the streak held a fourth day).
        self.assertIn(
            FOURTH_FIRING_LAST_SUCCESS,
            self.runbook_text,
            "the 2026-12-09 record no longer dates the newest "
            "`pull_request_target` success; without the timestamp the "
            "zero-success streak claim cannot be re-verified from the "
            "Actions API",
        )

    # ------------------------------------------------------------------
    # 7. The 2026-12-09 fifth-day record: the burst ended by remedy,
    #    the tracker closed on the root-cause evidence, and the
    #    count-record contract flipped to the finalized form
    #    (kubestellar/homebrew-tap#906, policy 28097, issue #930).
    # ------------------------------------------------------------------
    def test_fifth_day_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_09_END_HEADING,
            self.runbook_text,
            "the fifth-day record subsection was renamed or removed; "
            "without it the burst's end by remedy has no record and "
            "the finalized count-record sentences the Dec-8/Dec-9 "
            "records now carry point at a section that does not exist",
        )

    def test_fifth_day_cites_the_boundary_runs(self):
        # The end-by-remedy claim is checkable only against the three
        # boundary runs: the first healthy start past the event gate,
        # the first success, and the last in-class run. Without these
        # ids the "burst ended 2026-12-09" claim cannot be re-verified
        # from the Actions API.
        for fact in (
            END_FIRST_HEALTHY_RUN,
            END_FIRST_SUCCESS_RUN,
            END_LAST_IN_CLASS_RUN,
        ):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the fifth-day record no longer cites {fact!r}; "
                    "the end-by-remedy boundary is what makes the "
                    "finalized record checkable, and every boundary "
                    "run id must stay in the doc",
                )

    def test_fifth_day_cites_the_policy_and_close(self):
        # The remedy and the tracker close are the two halves of the
        # end: the policy id names the fix, the close timestamp names
        # the moment the count-record tracker stopped being open.
        for fact in (END_POLICY_ID, END_TRACKER_CLOSED_AT):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the fifth-day record no longer cites {fact!r}; "
                    "the remedy (policy 28097) and the tracker close "
                    "at 15:40:12Z are the evidence pair the finalized "
                    "record rests on",
                )

    def test_fifth_day_pins_the_finalized_clause(self):
        # The finalized form is the whole point of the record: no
        # successor tracker is open, so the count record is finalized
        # rather than rotated. The marketplace sibling records the
        # same clause for its own ended burst; without the pin the
        # sentence can silently regress to a rotation framing.
        self.assertIn(
            END_FINALIZED_CLAUSE,
            self.runbook_text,
            "the fifth-day record no longer carries the "
            "'finalized, not rotated' clause; that clause is what "
            "tells a responder the next patrol filing starts a fresh "
            "count record instead of continuing a rotated one",
        )

    def test_fifth_day_pins_the_audit_ruling(self):
        # The close audit reported the owner's close as a VIOLATION
        # (no clean-window all-clear on #906's timeline); the runbook
        # must carry the ruling that says that line was expected and
        # records the deliberate non-standard close, or the audit
        # output reads as an unexplained defect. Asserted with
        # ``assertRegex`` because the pinned phrase is a
        # whitespace-flexible regex (a cosmetic re-wrap of the doc
        # must not fail it).
        self.assertRegex(
            self.runbook_text,
            END_AUDIT_RULING,
            "the fifth-day record no longer rules on the close "
            "audit's VIOLATION line for #906; without the ruling the "
            "expected verdict reads as a defect to chase or a tracker "
            "to reopen",
        )

    def test_fifth_day_records_the_owner_ruling_recognition(self):
        # The audit now reads the owner's ruling from the evidence
        # comment itself (the `OK - owner-ruling close` form), so a
        # later audit run prints a compliant verdict for #906; the
        # record must say the audit changed, or a reader comparing
        # the recorded VIOLATION line with a fresh audit run reads
        # the difference as a script regression instead of the
        # recognition landing.
        self.assertRegex(
            self.runbook_text,
            END_AUDIT_RULING_RECOGNIZED,
            "the fifth-day record no longer says the audit learned "
            "to read the owner's ruling from the evidence itself; a "
            "fresh `--audit` run printing OK for #906 needs its "
            "cause in the runbook or it reads as a regression",
        )

    def test_fifth_day_pins_the_responder_guidance(self):
        # The Dec-10 patrol files a fifth tracker for the burst's tail
        # (its 26h lookback still contains the Dec-9 pre-14:54Z runs),
        # and the first clean window is the Dec-11 08:13 run. A
        # responder reading the runbook first needs both facts, or the
        # fresh filing looks like a regression and the tracker gets
        # closed on the wrong clock.
        for fact in (END_FIFTH_TRACKER_GUIDANCE, END_FIRST_CLEAN_WINDOW):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the fifth-day record no longer states {fact!r}; "
                    "the expected fifth filing and the first clean "
                    "window date are what keep the next patrol run "
                    "from being misread as a policy failure",
                )

    def test_fifth_day_pins_the_day_count(self):
        # 43 in-class runs on Dec 9 is the fifth consecutive 100% day
        # the record sizes the burst's tail with; update only with
        # re-verified API counts.
        self.assertIn(
            END_DAY_COUNT,
            self.runbook_text,
            "the fifth-day record no longer pins the Dec-9 in-class "
            "run count; the day's sizing basis must stay checkable "
            "against the Actions API",
        )

    def test_slo_doc_carries_the_end_of_burst_sentence(self):
        # docs/slo.md's alert-coverage gap entry narrates the patrol's
        # coverage in the present tense; the end-of-burst sentence
        # dates the coverage claim so the SLO doc does not read as an
        # open-ended burst. The runbook carries the full record; the
        # SLO doc needs the one-sentence pointer.
        self.assertIn(
            "record is finalized, not rotated",
            self.slo_text,
            "docs/slo.md no longer records the burst's end; without "
            "the end-of-burst sentence the alert-coverage gap entry "
            "reads as an open-ended condition the patrol is still "
            "tracking",
        )

    def test_stale_present_tense_contract_is_gone(self):
        # The two sentences this record replaced: either surviving
        # means the runbook describes closed #906 as the live count
        # record, the exact drift the finalized record fixed. The
        # assertNotIn is the whole defense (this repository has no
        # live-fetch liveness guard on the tracker contract, so the
        # pins are the only automated red).
        for stale in STALE_PRESENT_TENSE_SENTENCES:
            with self.subTest(stale=stale):
                self.assertNotIn(
                    stale,
                    self.runbook_text,
                    f"the stale present-tense count-record phrase "
                    f"{stale!r} is back in the runbook; the tracker is "
                    "closed and the burst ended, so the count-record "
                    "contract must stay in the finalized form",
                )

    # ------------------------------------------------------------------
    # 8. The 2026-12-10 sixth-firing record: the predicted fifth
    #    tracker arrived, the inversion held through the patrol
    #    moment, and the audit step's checkout predates #938
    #    (kubestellar/homebrew-tap#949).
    # ------------------------------------------------------------------
    def test_sixth_firing_heading_exists(self):
        self.assertIn(
            RECURRENCE_2026_12_10_HEADING,
            self.runbook_text,
            "the 2026-12-10 sixth-firing record subsection was renamed "
            "or removed; without it the fifth-day record's closing "
            "prediction (the Dec-10 patrol files a fifth tracker for "
            "the burst's tail) has no receipt, and the firing history "
            "silently regresses to a five-day framing",
        )

    def test_sixth_firing_cites_the_run_and_tracker(self):
        # The filing claim is checkable only against the patrol run id
        # and the filed tracker number; without both the prediction
        # cannot be verified as fulfilled from the Actions API and the
        # issue timeline.
        for fact in (SIXTH_FIRING_RUN_ID, SIXTH_FIRING_TRACKER):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-10 record no longer cites {fact!r}; "
                    "the patrol run id and the fifth tracker number are "
                    "what make the 'predicted filing arrived' claim "
                    "checkable",
                )

    def test_sixth_firing_pins_the_summary_action(self):
        # `action: issue` is what distinguishes this filing from the
        # fourth firing's `action: comment`: the tracker line was
        # closed, so the count record forked into a fifth issue for
        # the tail. Without the pin the filing reads like routine
        # dedup and the fifth-day prediction's exact form is
        # unpinned.
        self.assertIn(
            SIXTH_FIRING_ACTION,
            self.runbook_text,
            "the 2026-12-10 record no longer pins the patrol's "
            "`action: issue` summary form; that action is the "
            "prediction's exact form (a fresh filing for the tail, "
            "not a comment on a closed tracker)",
        )

    def test_sixth_firing_pins_the_window_counts(self):
        # 22 in-window runs across 5 branches sizes the burst tail;
        # the newest-run timestamp is the boundary proof that every
        # reported run is pre-recovery (the 14:54:44Z last in-class
        # run the fifth-day record already fixed).
        for fact in (SIXTH_FIRING_COUNT, SIXTH_FIRING_LAST_RUN):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the 2026-12-10 record no longer pins {fact!r}; "
                    "the tail's sizing basis and its newest-run "
                    "boundary must stay checkable against the Actions "
                    "API",
                )

    def test_sixth_firing_pins_the_inversion_counts(self):
        # The inversion through the patrol moment is what makes the
        # filing a tail record rather than a sixth burst day: 52
        # post-policy runs, 27 success / 25 skipped / zero
        # startup_failure. Without the pin the record cannot be
        # re-derived and the 'expected, not a regression' ruling
        # loses its evidence.
        self.assertIn(
            SIXTH_FIRING_INVERSION,
            self.runbook_text,
            "the 2026-12-10 record no longer pins the post-policy "
            "inversion counts (27 success / 25 skipped / zero "
            "startup_failure through the patrol moment); without them "
            "the filing cannot be ruled a tail record rather than a "
            "sixth burst day",
        )

    def test_sixth_firing_records_the_audit_checkout_race(self):
        # The Dec-10 run's audit step printed the pre-#938 verdict
        # form (3 closes) because its checkout predates #938's merge
        # by five minutes; the Dec-11 run prints the widened form (6
        # closes). Without the cause recorded, a log diff between the
        # two days reads as a script regression.
        for fact in (
            SIXTH_FIRING_AUDIT_RACE_CAUSE,
            SIXTH_FIRING_OLD_AUDIT_FORM,
            SIXTH_FIRING_WIDENED_AUDIT_FORM,
            SIXTH_FIRING_FIRST_WIDENED_SLOT,
        ):
            with self.subTest(fact=fact):
                # The two verdict-form constants are whitespace-
                # flexible regexes (a cosmetic re-wrap of the record
                # must not fail the pin); the cause sha and the
                # first-widened-slot date are plain literals.
                if isinstance(fact, re.Pattern):
                    self.assertRegex(
                        self.runbook_text,
                        fact,
                        "the 2026-12-10 record no longer carries the "
                        "audit-verdict form; the discrepancy between "
                        "the Dec-10 and Dec-11 patrol logs needs both "
                        "forms recorded with their cause, or it reads "
                        "as a regression in the audit script",
                    )
                else:
                    self.assertIn(
                        fact,
                        self.runbook_text,
                        f"the 2026-12-10 record no longer cites {fact!r}; "
                        "the audit-count discrepancy between the Dec-10 "
                        "and Dec-11 patrol logs needs its cause (the "
                        "checkout race against #938's merge) recorded, or "
                        "it reads as a regression in the audit script",
                    )

    def test_sixth_firing_pins_the_responder_guidance(self):
        # The live tracker's contract as the sixth-day record stated
        # it: #945 stays open until the 2026-12-11 clean-window
        # all-clear, then closes on that comment. The owner's
        # 14:35:01Z close superseded this guidance eleven minutes
        # after it was written; the phrase stays pinned (now inside
        # the superseded-guidance blockquote) so the record of what the
        # sixth-day responder was told cannot silently disappear -
        # the same retention rule every dated record in this chain
        # follows.
        self.assertIn(
            SIXTH_FIRING_CLOSE_WINDOW,
            self.runbook_text,
            "the 2026-12-10 record no longer carries the responder "
            "guidance against the live tracker (#945 open until the "
            "2026-12-11 clean-window all-clear); a responder reading "
            "the runbook first needs the current state, not only the "
            "fifth-day record's forward-looking sentence",
        )

    # ------------------------------------------------------------------
    # 9. The 2026-12-10 second record: the owner's detector-replay
    #    close of #945 overrides the sixth-day responder guidance.
    # ------------------------------------------------------------------

    def test_replay_close_heading_exists(self):
        self.assertIn(
            REPLAY_CLOSE_HEADING,
            self.runbook_text,
            "the owner's 2026-12-10T14:35:01Z close of #945 has no "
            "dated record; the sixth-day guidance it overruled reads "
            "as the live contract against a tracker that is closed",
        )

    def test_replay_close_cites_the_timestamp(self):
        self.assertIn(
            REPLAY_CLOSE_TIMESTAMP,
            self.runbook_text,
            "the record of the owner's close must cite the close "
            "timestamp so the audit's expected VIOLATION line and "
            "the close it judges are one lookup apart",
        )

    def test_replay_close_marks_the_superseded_guidance(self):
        self.assertIn(
            REPLAY_CLOSE_SUPERSEDED_MARK,
            self.runbook_text,
            "the sixth-day keep-open guidance must carry its "
            "superseded marker next to the quoted text, so the "
            "blockquote cannot read as live guidance",
        )

    def test_replay_close_cites_the_policy_remedy(self):
        self.assertIn(
            REPLAY_CLOSE_POLICY_ID,
            self.runbook_text,
            "the record must name the per-repo Actions policy (28097) "
            "as the root-cause remedy the owner's replay ruling "
            "rests on",
        )

    def test_replay_close_records_the_sibling_closes(self):
        self.assertIn(
            REPLAY_CLOSE_SIBLING_LINE,
            self.runbook_text,
            "the org-wide sibling closes (and the one reopened "
            "sibling) are the evidence the ruling is "
            "repo-family-wide; without them a sibling re-file reads "
            "as unruled",
        )

    def test_replay_close_rules_the_audit_line_expected(self):
        # Past tense: the audit now recognizes the ruling evidence
        # itself, so the record rules the historical VIOLATION line
        # expected and names the OK form a fresh run prints.
        self.assertIn(
            REPLAY_CLOSE_EXPECTED_AUDIT,
            self.runbook_text,
            "the close audit's VIOLATION line for #945 needs its "
            "expected ruling in the runbook (the #906 precedent), or "
            "it reads as an unexplained defect",
        )

    def test_replay_close_records_the_owner_ruling_recognition(self):
        # The recognition half: the second record must say the audit
        # reports the owner-ruled closes as `OK - owner-ruling close`
        # with the association it keys on, so the two OK lines a
        # fresh `--audit` run prints for #906 and #945 have their
        # cause recorded (and the self-grant guard - bot and outside
        # comments never carry the ruling association - is stated
        # where a reader of the ruling looks).
        for fact in (
            REPLAY_CLOSE_OK_FORM,
            REPLAY_CLOSE_ASSOCIATION_KEY,
            REPLAY_CLOSE_NO_SELF_GRANT,
        ):
            with self.subTest(fact=fact):
                self.assertIn(
                    fact,
                    self.runbook_text,
                    f"the second record no longer carries {fact!r}; "
                    "the audit's owner-ruling recognition needs its "
                    "form, its key and its self-grant guard stated, or "
                    "the OK lines a fresh run prints read as "
                    "unexplained and the ruling looks self-grantable",
                )

    def test_replay_close_states_the_unreachable_allclear(self):
        self.assertRegex(
            self.runbook_text,
            REPLAY_CLOSE_NO_ALLCLEAR_CAN_LAND,
            "the promised 2026-12-11 clean-window artifact cannot "
            "land (the patrol's resolution step requires an open "
            "tracker); a responder must be told not to wait for it",
        )

    def test_replay_close_pins_the_refile_triage(self):
        self.assertIn(
            REPLAY_CLOSE_REFILE_GUIDANCE,
            self.runbook_text,
            "the triage rule for a future patrol re-file (close as "
            "duplicate of the resolved root cause per the owner "
            "ruling) is the operative guidance now; it must stay "
            "stated",
        )

    def test_replay_close_records_the_untracked_followup(self):
        self.assertIn(
            REPLAY_CLOSE_UNTRACKED_FOLLOWUP,
            self.runbook_text,
            "the owner named a detector follow-up as tracked "
            "separately while no open tracker existed; the record "
            "must say so or the gap is invisible to the next reader",
        )

    def test_replay_close_states_the_merge_order(self):
        # The 14:24:29Z stamp on ef8cf64 is its commit time, not its
        # merge time; PR #950 landed it on main at 14:36:41Z, after
        # the close. A responder re-deriving the sequence from the
        # timeline must find the record's ordering claim true.
        self.assertRegex(
            self.runbook_text,
            REPLAY_CLOSE_MERGE_ORDER,
            "the record must state that the sixth-day guidance "
            "reached main via PR #950's 14:36:41Z merge, roughly 100 "
            "seconds after the owner's close - not that it merged "
            "eleven minutes before the close (ef8cf64's 14:24:29Z is "
            "its commit time)",
        )

    def test_replay_close_stale_merge_claim_is_gone(self):
        # The wording this record shipped with claimed the sixth-day
        # record "merged" eleven minutes before the close, which the
        # timeline contradicts (the merge was ~100 seconds after it).
        # Reflow-safe because the original sentence wrapped across
        # three source lines.
        self.assertNotRegex(
            self.runbook_text,
            REPLAY_CLOSE_STALE_MERGE_CLAIM,
            "the stale merge-order claim ('eleven minutes after the "
            "sixth-day record above merged') is back in the runbook; "
            "ef8cf64 was committed at 14:24:29Z but reached main via "
            "PR #950's 14:36:41Z merge, roughly 100 seconds after "
            "the owner's close",
        )

    # ------------------------------------------------------------------
    # 10. The 2026-12-11 cutoff record: the owner's named detector
    #     follow-up is implemented and recorded.
    # ------------------------------------------------------------------

    def test_cutoff_record_heading_exists(self):
        self.assertIn(
            CUTOFF_RECORD_HEADING,
            self.runbook_text,
            "the 2026-12-11 cutoff record subsection was renamed or "
            "removed; without it the re-file triage guidance two "
            "sections up (close a fresh filing as detector replay) "
            "has no recorded remedy, and the next re-file reads as a "
            "new burst cycle",
        )

    def test_cutoff_record_pins_the_resolution_order(self):
        # The three arms, in order, plus the two contract sentences
        # that keep them safe: the loud fallback and the malformed
        # refusal.
        for fact in (
            CUTOFF_RECORDED_INSTANT,
            CUTOFF_FALLBACK_LOUD,
            CUTOFF_MALFORMED_REFUSAL,
            CUTOFF_EPOCH_ZERO,
        ):
            with self.subTest(fact=fact):
                if isinstance(fact, re.Pattern):
                    self.assertRegex(
                        self.runbook_text,
                        fact,
                        "the cutoff record no longer carries the "
                        "reflow-pinned contract sentence; a re-wrap "
                        "is fine but the sentence itself is the "
                        "guardrail against a silent fallback or a "
                        "widened window",
                    )
                else:
                    self.assertIn(
                        fact,
                        self.runbook_text,
                        f"the cutoff record no longer pins {fact!r}; "
                        "the shared activation instant and the "
                        "fallback contracts are what keep the "
                        "cutoff's three arms auditable from the "
                        "runbook",
                    )

    def test_cutoff_record_pins_the_live_re_filing_shape(self):
        # The record ties the mechanism to the incident it resolves:
        # the #945 filing's 22-run pre-recovery tail. Without this
        # tie a reader cannot tell the cutoff from a generic
        # lookback change.
        self.assertIn(
            "22 pre-recovery-tail runs",
            self.runbook_text,
            "the cutoff record no longer ties the mechanism to the "
            "#945 re-filing it resolves; the run count and the "
            "14:54:44Z boundary are the evidence the cutoff's "
            "live shape is the re-filing's shape",
        )

    def test_slo_doc_records_the_cutoff(self):
        # docs/slo.md's companion entry: the burst class the SLI
        # counts is now "at least one post-policy startup_failure
        # before filing".
        for fact in (CUTOFF_SLO_SENTENCE, CUTOFF_SLO_MECHANISM):
            with self.subTest(fact=fact):
                self.assertRegex(
                    self.slo_text,
                    fact,
                    "docs/slo.md no longer records the cutoff; "
                    "without it the burst-class SLI reads as "
                    "counting pre-policy history again",
                )

    def test_script_and_runbook_share_the_activation_instant(self):
        # The doc-drift rule the mcp and mp ports established: the
        # recorded activation instant must be the SAME literal in the
        # runbook record and the script's DEFAULT_POLICY_CUTOFF_ISO,
        # so the two cannot drift apart silently.
        script_text = (
            REPO_ROOT / "scripts" / "startup_failure_patrol.sh"
        ).read_text(encoding="utf-8")
        self.assertIn(
            f'DEFAULT_POLICY_CUTOFF_ISO="{CUTOFF_RECORDED_INSTANT}"',
            script_text,
            "the script's DEFAULT_POLICY_CUTOFF_ISO no longer equals "
            "the runbook's recorded activation instant "
            f"{CUTOFF_RECORDED_INSTANT!r}; the two must change "
            "together or the runbook's fallback contract describes a "
            "cutoff the script does not carry",
        )

    def test_audit_split_sums_to_the_quoted_close_count(self):
        # The Closing-the-Loop audit bullet quotes the audit's summary
        # line (`N tracker(s), M close(s), K contract violation(s)`)
        # and then splits M into its OK and violation parts. #955's
        # first cut of that split counted TRACKERS (two owner-ruled
        # ones) instead of CLOSE EVENTS (three OK closes: #945's one
        # plus #906's two, whose ruling applies to both), so the
        # recorded split said "two OK, five violations" against a live
        # audit that prints three OK lines - a responder running
        # --audit read the third OK as an unexplained deviation, the
        # exact failure the record exists to prevent. This pin is
        # structural rather than a literal: it extracts the quoted
        # numbers from whatever summary line the bullet carries and
        # the ok/violation counts from the split phrasing beside it,
        # and requires the split to sum to the quoted close count, so
        # ANY future miscount of this shape (in either direction,
        # under any numbers) fails here instead of a responder.
        summary = re.search(
            r"(\d+) tracker\(s\), (\d+) close\(s\),\s*"
            r"(\d+) contract\s*violation\(s\)",
            self.runbook_text,
        )
        self.assertIsNotNone(
            summary,
            "the runbook no longer quotes the close audit's summary "
            "line (`N tracker(s), M close(s), K contract "
            "violation(s)`); the audit bullet's measured split has "
            "nothing to be consistent with",
        )
        closes_quoted = int(summary.group(2))
        violations_quoted = int(summary.group(3))
        # The split phrasing the bullet carries beside the quoted
        # line: "the <N> owner-ruled close events report OK ...
        # the <K> collateral closes stay violations" (whitespace-
        # flexible across the runbook's ~78-column wraps).
        # The runbook spells its counts out ("three", "four"), so
        # the split phrasing is matched on the words and mapped; a
        # future record that switches to digits still matches the
        # same map's fallback branch.
        _WORD_NUMBERS = {
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        }
        ok_match = re.search(
            r"the (\w+) owner-ruled\s+close events report\s+OK",
            self.runbook_text,
        )
        violation_match = re.search(
            r"the (\w+) collateral\s+closes\s+stay violations",
            self.runbook_text,
        )
        for match, part in (
            (ok_match, "OK"),
            (violation_match, "violation"),
        ):
            self.assertIsNotNone(
                match,
                f"the audit bullet no longer splits the summary line "
                f"into its {part} count; the split is the explanation "
                "a responder reads when the audit prints an OK line "
                "the contract did not predict",
            )
        self.assertIn(
            ok_match.group(1),
            _WORD_NUMBERS,
            "the audit bullet's OK count is no longer a plain "
            f"number word ({ok_match.group(1)!r}); extend the pin's "
            "word-number map or write the count as a digit",
        )
        self.assertIn(
            violation_match.group(1),
            _WORD_NUMBERS,
            "the audit bullet's violation count is no longer a plain "
            f"number word ({violation_match.group(1)!r}); extend the "
            "pin's word-number map or write the count as a digit",
        )
        ok_recorded = _WORD_NUMBERS[ok_match.group(1)]
        violations_recorded = _WORD_NUMBERS[violation_match.group(1)]
        self.assertEqual(
            ok_recorded + violations_recorded,
            closes_quoted,
            f"the audit bullet's recorded split ({ok_recorded} OK + "
            f"{violations_recorded} violations) does not sum to the "
            f"close count it quotes ({closes_quoted}); the units are "
            "close events, not trackers - #906 carries two closes and "
            "the ruling applies to both",
        )
        self.assertEqual(
            violations_recorded,
            violations_quoted,
            f"the audit bullet's recorded violation count "
            f"({violations_recorded}) does not match the summary "
            f"line's quoted violation count ({violations_quoted})",
        )


if __name__ == "__main__":
    unittest.main()
