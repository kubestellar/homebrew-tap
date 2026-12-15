#!/usr/bin/env python3
r"""Drift tests for the patrol-fix verification rules in the Scheduled
Workflow Failure Runbook's Closing the Loop section.

The rules being pinned exist because of the 2026-12-05 #842 close:

- The startup-failure patrol's only scheduled run to date (2026-12-05
  08:19 UTC, run 47498459354) failed at ``Set up job`` on a mistyped
  ``actions/checkout`` pin, so the patrol - the only detector for the
  ``pull_request_target`` ``startup_failure`` burst class - produced
  zero output during a live, two-day burst.
- The pin fix (PR #843) closed #842 via a ``Fixes #842`` closing keyword
  two seconds after merging, two seconds *before* the ``actionlint``
  push run validating the fix's own new gate had started, and with no
  successful patrol run then or since. The runbook's existing "do not
  close until a passing run is confirmed" rule was outrun by the
  closing keyword before any human could apply it.
- No ``workflow_dispatch`` run was made after the fix, so the next
  verification opportunity was the following day's 08:13 UTC cron. The
  patrol's 26-hour lookback is measured from run time, which means the
  17 in-class runs from 2026-12-04 15:39Z onward fell outside every
  future patrol window: they will never appear in any auto-filed burst
  issue.

The Closing the Loop section therefore teaches three rules, and these
tests fail if any of them is dropped or weakened:

1. no closing keyword for the auto-filed issue in the fix PR
   (``Refs`` instead; the #843/#842 close is cited as the instance);
2. a patrol fix is verified by a completed patrol run, not a green lint
   gate, and the patrol's ``workflow_dispatch`` trigger is the
   verification path (``gh workflow run startup-failure-patrol.yml``);
3. do not wait for the next cron during an active burst, because every
   patrol-less day permanently drops that day's pre-window runs - the
   17-run loss is cited as the instance.

``docs/slo.md`` records the same window-math property next to its
patrol coverage claim, so an operator reading only the SLO doc still
learns the patrol's record is only as complete as its run cadence; one
assertion pins that sentence.

Every multi-line phrase is pinned as a whitespace-flexible regex (the
``\s+``-joined style of
``scripts/test_pr_target_startup_failure_doc_drift.py``) rather than a
literal string with embedded newlines and two-space indentation: a
cosmetic re-wrap of the runbook that only changes line breaks or
list-item indentation keeps the same meaning and must not fail these
tests. Each regex still pins the full phrase, so dropping or rewording
any rule trips its assertion exactly as before.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks the
file up through ``scripts/unittest_summary.sh``'s ``test_*.py`` glob, so
no wiring edit is needed for these assertions to run in CI.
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
PATROL_WORKFLOW = (
    REPO_ROOT / ".github" / "workflows" / "startup-failure-patrol.yml"
)
CANARY_WORKFLOW = (
    REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
)

# Multi-line phrases are pinned as regexes whose line breaks are `\s+`,
# so they survive a cosmetic re-wrap of the runbook (indentation or line
# splitting) while still requiring the whole phrase, word for word.
def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Compile a phrase into a regex tolerant of whitespace reflow.

    Whitespace runs in the phrase become ``\\s+`` in the pattern, so a
    re-wrap that changes where lines break or how list items are
    indented still matches; the words themselves are pinned exactly.
    """
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The three Closing-the-Loop rules, in the phrasings the section uses.
# Rule 1's phrasing was widened on 2026-12-07 (#897) from "the fix PR's
# body or commits" to "ANY PR's body or commits - fix, record, or docs"
# after a record PR's keyword and a direct close both violated the
# contract while the burst was live; the pin follows the widened text.
NO_CLOSING_KEYWORD_RULE_RE = _reflow_safe(
    "**Never put a closing keyword (`Fixes`/`Closes`/`Resolves`) for the "
    "auto-filed issue in ANY PR's body or commits - fix, record, or "
    "docs.**"
)
CLOSING_KEYWORD_INSTANCE_RE = _reflow_safe("two seconds after merging")
DISPATCH_VERIFICATION_RULE_RE = _reflow_safe(
    "means a completed patrol run, not a green lint gate.**"
)
DISPATCH_COMMAND = "gh workflow run startup-failure-patrol.yml"
WINDOW_RULE_OPENING_RE = _reflow_safe(
    "**Do not wait for the next cron to verify a patrol fix while a "
    "burst is active.**"
)
WINDOW_PROPERTY_RE = _reflow_safe("26-hour lookback *from run time*")
WINDOW_INSTANCE_RE = _reflow_safe("17 in-class runs from 2026-12-04 15:39Z")

# docs/slo.md's companion sentence (the patrol coverage bullet).
SLO_WINDOW_SENTENCE_RE = _reflow_safe("measured **from run time**")

# Rule 1's 2026-12-07 scope widening (#897): the keyword ban covers ANY
# PR kind (fix, record, docs), the morning's three premature closes are
# cited beside the #843/#842 instance, and the close event itself is
# audited by scripts/check_burst_tracker_closes.py.
WIDENED_RULE_RE = _reflow_safe(
    "auto-filed issue in ANY PR's body or commits - fix, record, or docs.**"
)
RECORD_PR_INSTANCE_RE = _reflow_safe(
    "A *record* PR's keyword (#893's `Closes #890`, documenting the"
)
RECORD_PR_EVIDENCE_RE = _reflow_safe(
    "with 83 in-class runs already in the window and the newest four"
)
DIRECT_CLOSE_INSTANCE_RE = _reflow_safe(
    "a direct close with no all-clear comment closed #867 again at"
)
AUDIT_SCRIPT_RULE_RE = _reflow_safe(
    "The close event itself is audited, not just trusted, one verdict"
    " per close event.**"
)
AUDIT_SCRIPT_NAME = "check_burst_tracker_closes.py"

# #937: the audit bullet's per-close-event contract (the console-kb
# #4131 port): the verdict is per close event off the events endpoint,
# and the open listing is walked beside the closed one so a reopened
# tracker's past closes stay judged.
PER_CLOSE_EVENT_RULE_RE = _reflow_safe(
    "judges **one verdict per close event** from each tracker's"
    " close-event history"
)
OPEN_LISTING_WALK_RE = _reflow_safe(
    "walks the **open listing beside the closed one**"
)

# The 2026-12-12 keyword closes (issue #993): both of that morning's
# auto-filed trackers (the canary's #983 and the patrol's #985) were
# closed by `Closes` keywords in their fix PRs (#984/#986) at merge
# time, with zero runs of either workflow at the fix SHA. The pins
# below hold the runbook's record of both closes to their measured
# facts, so the record cannot be dropped or trimmed into a harmless
# summary while the class it documents is still firing (five closes
# across four days: #843/#842, #879/#867, #893/#890 on 2026-12-07,
# then #984/#983 and #986/#985 on 2026-12-12).
DEC12_RECORD_OPENING_RE = _reflow_safe(
    "**The 2026-12-12 morning: the ban fired twice more, and both "
    "closes outran any run of the workflow they closed for.**"
)
DEC12_ZERO_RUNS_CLAIM_RE = _reflow_safe(
    "with **zero runs of either workflow at the fix SHA**"
)
DEC12_CANARY_INSTANCE_RE = _reflow_safe(
    "closed 2026-12-12T12:40:43Z, two seconds after PR #984 merged, "
    "by the `Closes #983` in its body"
)
DEC12_PATROL_INSTANCE_RE = _reflow_safe(
    "closed 2026-12-12T09:49:31Z, one second after PR #986 merged, "
    "by the `Closes #985` in its body"
)
DEC12_PATROL_DISPATCH_MISSED_RE = _reflow_safe(
    "the rule's exact command was not run - the keyword closed the "
    "tracker instead"
)
DEC12_CANARY_DISPATCH_TEACHABLE_RE = _reflow_safe(
    "the canary DOES carry a `workflow_dispatch` trigger"
)
DEC12_CANARY_DISPATCH_COMMAND_RE = _reflow_safe(
    "gh workflow run alert-canary.yml --repo kubestellar/homebrew-tap"
)
DEC12_AUDIT_SCOPE_GAP_RE = _reflow_safe(
    "the keyword ban still has no mechanical enforcement for any "
    "other `Workflow failure:` tracker"
)
DEC12_REOPEN_GUIDANCE_RE = _reflow_safe(
    "**reopen the corresponding tracker**"
)

# The audit-scope extension (#993's enforcement half): the runbook's
# paragraph for the all-titles audit and its compliance rule, the
# owner-ruling escape hatch, the unresolvable-workflow rule, and the
# verdict-line prefix.
ALL_TITLES_AUDIT_RULE_RE = _reflow_safe(
    "**Every other `Workflow failure:` tracker close is audited "
    "too, against the verifying-run rule.**"
)
VERIFYING_RUN_RULE_RE = _reflow_safe(
    "run of that workflow **concluded success at or after the fix**"
)
ALL_TITLES_OWNER_RULING_RE = _reflow_safe(
    "the same `OWNER`/`MEMBER` association evidence the burst audit "
    "accepts"
)
UNRESOLVABLE_WORKFLOW_RE = _reflow_safe(
    "reported as a violation with the resolution gap named, never "
    "silently skipped"
)
ALL_TITLES_VERDICT_PREFIX_RE = _reflow_safe(
    "its own verdict-line prefix (`tracker close audit:`) so a "
    "reader of one line knows which contract judged the close"
)
# The #998 window-bound fix: a deliberate close's verification window
# opens at the tracker's filing instant, not the close instant.
FILING_INSTANT_BOUND_RE = _reflow_safe(
    "The filing-instant bound for deliberate closes is issue #998's "
    "fix: the close instant as that bound inverted the contract"
)

# The #1015 completion filter: both run reads pass status=completed so
# an in-flight run (the patrol's own execution carrying the audit) is
# never counted as a failed verification, and the rule is one-sided (a
# window holding only unfinished work stays a violation).
COMPLETION_FILTER_RULE_RE = _reflow_safe(
    "Both run reads also pass `status=completed` (issue #1015): a run "
    "that has not concluded yet - the patrol's own in-flight execution "
    "carrying this audit, or a queued run - is excluded rather than "
    "counted"
)
COMPLETION_FILTER_ONE_SIDED_RE = _reflow_safe(
    "The exclusion is one-sided: a window holding only unfinished "
    "work still reads as no verifying run, so the close stays a "
    "violation until a run actually concludes"
)
COMPLETION_FILTER_INSTANCE_RE = _reflow_safe(
    "the 2026-12-13 patrol run judged #985 from inside its own "
    "execution"
)
# The #1024 verdict-semantics rule (the folded #1004 finding): the
# verdict's read instant is the audit's own, not the close's. A run
# in flight at close time is invisible to that day's audit and
# visible the next, and a keyword close whose verifying run was
# CREATED after the close (the #1001 shape) reads OK forever - the
# verdict line names the created-after-close distinction so a
# settled verification and an outrun one are distinguishable.
READ_INSTANT_RULE_RE = _reflow_safe(
    "The verdict's **read instant is the audit's own, not the "
    "close's** (issue #1024, the folded #1004 finding)"
)
READ_INSTANT_REREAD_RE = _reflow_safe(
    "a verdict line for a tracker closed within the last patrol "
    "cadence is read once more before acting on it"
)
READ_INSTANT_1001_INSTANCE_RE = _reflow_safe(
    "the #1001 shape: `Workflow failure: Validate Formulae` "
    "keyword-closed 2026-12-13T08:44:41Z on merge `ab1f069` while its "
    "verifying run 49088731100 was created at 08:44:42Z, one second "
    "later"
)
READ_INSTANT_REASON_LINE_RE = _reflow_safe(
    "A probe hit appends `- the run was created <instant>, after the "
    "close; the close outran its verifying run by <gap>`"
)
READ_INSTANT_PROBE_BOUND_RE = _reflow_safe(
    "it asks the named workflow for successful runs created in "
    "`[close, close + 60 minutes]`"
)
READ_INSTANT_PROBE_ONE_SIDED_RE = _reflow_safe(
    "a settled close whose verifying run was created before the close "
    "reads no post-close success in the window and keeps its plain reason"
)
READ_INSTANT_COMPLIANCE_KEPT_RE = _reflow_safe(
    "The verdict stays compliant (the run did conclude success at or "
    "after the fix; the #1015 one-sided polarity rule stays intact)"
)
SLO_READ_INSTANT_RE = _reflow_safe(
    "The audit's verdicts are also **read at audit time, not close "
    "time**"
)

_DISPATCH_TRIGGER_RE = re.compile(r"^\s*workflow_dispatch:\s*$", re.MULTILINE)


class PatrolFixVerificationDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.patrol_text = PATROL_WORKFLOW.read_text(encoding="utf-8")
        cls.canary_text = CANARY_WORKFLOW.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # Rule 1: no closing keyword for the auto-filed issue in the fix PR.
    # ------------------------------------------------------------------
    def test_no_closing_keyword_rule_present(self):
        self.assertRegex(
            self.runbook_text,
            NO_CLOSING_KEYWORD_RULE_RE,
            "the Closing the Loop section no longer forbids closing "
            "keywords for the auto-filed issue in fix PRs; without the "
            "rule, the next patrol fix can close its failure issue at "
            "merge time with no green run, exactly as PR #843 closed "
            "#842",
        )

    def test_no_closing_keyword_rule_cites_the_instance(self):
        # A rule without its instance reads as hypothetical; the #843
        # close (2s after merge, 2s before the validating push run
        # started, zero successful patrol runs) is what makes it real.
        self.assertRegex(
            self.runbook_text,
            CLOSING_KEYWORD_INSTANCE_RE,
            "the closing-keyword rule no longer cites the #843/#842 "
            "close timing; the instance is the evidence the rule is not "
            "theoretical - keep it with the rule",
        )

    def test_runbook_still_requires_manual_close(self):
        # The pre-existing rule the new rules reinforce; if it is
        # dropped the closing-keyword rule loses its foundation.
        self.assertIn(
            "**Do not close** the auto-filed issue until that passing run is confirmed",
            self.runbook_text,
            "the Closing the Loop section's foundational do-not-close-"
            "until-green rule is gone; every verification rule added "
            "after the #842 close builds on it",
        )

    # ------------------------------------------------------------------
    # Rule 2: a completed patrol run, not a green lint gate.
    # ------------------------------------------------------------------
    def test_dispatch_verification_rule_present(self):
        self.assertRegex(
            self.runbook_text,
            DISPATCH_VERIFICATION_RULE_RE,
            "the Closing the Loop section no longer states that a patrol "
            "fix is verified by a completed patrol run rather than a "
            "green lint gate; without it a maintainer can reasonably "
            "read the #843 close as sufficient (actionlint went green "
            "on push) and skip the end-to-end check",
        )

    def test_runbook_names_the_dispatch_command(self):
        # The rule must be actionable at 2am: the exact command, not a
        # pointer to the workflow file's trigger list.
        self.assertIn(
            DISPATCH_COMMAND,
            self.runbook_text,
            "the dispatch-verification rule no longer names the exact "
            "command; the patrol has a workflow_dispatch trigger "
            "precisely so verification does not wait for the cron",
        )

    def test_patrol_workflow_still_has_dispatch_trigger(self):
        # The verification path the runbook teaches depends on this
        # trigger existing; removing it makes the taught command fail.
        self.assertRegex(
            self.patrol_text,
            _DISPATCH_TRIGGER_RE,
            "startup-failure-patrol.yml no longer carries a "
            "workflow_dispatch trigger; the Closing the Loop dispatch-"
            "and-verify rule cannot be followed and must be re-derived",
        )

    # ------------------------------------------------------------------
    # Rule 3: do not wait for the next cron during a burst.
    # ------------------------------------------------------------------
    def test_window_rule_present(self):
        self.assertRegex(
            self.runbook_text,
            WINDOW_RULE_OPENING_RE,
            "the Closing the Loop section no longer warns against "
            "waiting for the next cron to verify a patrol fix during an "
            "active burst; each patrol-less day permanently drops that "
            "day's pre-window runs from every future window",
        )

    def test_window_rule_states_the_property(self):
        # The rule's force comes from the window being measured from
        # run time; if the phrasing loses that, the rule reads as
        # urgency rather than arithmetic.
        self.assertRegex(
            self.runbook_text,
            WINDOW_PROPERTY_RE,
            "the window rule no longer states the 26-hour lookback is "
            "measured from run time; without the property a reader "
            "cannot derive why waiting loses evidence permanently",
        )

    def test_window_rule_cites_the_loss(self):
        # The 17-run figure is the measured instance; it is what turns
        # the property into a recorded cost of the 2026-12-05 gap.
        self.assertRegex(
            self.runbook_text,
            WINDOW_INSTANCE_RE,
            "the window rule no longer cites the 17 in-class runs lost "
            "to the 2026-12-05 patrol gap; the figure is the measured "
            "cost that justifies the dispatch rule",
        )

    def test_slo_doc_states_the_window_property(self):
        # docs/slo.md's patrol coverage claim must carry the same
        # caveat, or an operator reading only the SLO doc believes the
        # patrol's burst record is complete regardless of its cadence.
        self.assertRegex(
            self.slo_text,
            SLO_WINDOW_SENTENCE_RE,
            "docs/slo.md's patrol coverage bullet no longer states the "
            "26-hour lookback is measured from run time; the SLO doc "
            "and the runbook's Closing the Loop section must agree on "
            "the window property",
        )

    # ------------------------------------------------------------------
    # Rule 1's 2026-12-07 scope widening (#897): three premature closes
    # of live burst trackers, and the close-event audit that observes
    # them. The original keyword ban read as scoped to fix PRs; two of
    # the three violations came from other PR kinds and one from a
    # direct close, so the pins below keep the widened scope and the
    # audit's existence from being quietly narrowed away.
    # ------------------------------------------------------------------
    def test_keyword_rule_covers_any_pr_kind(self):
        self.assertRegex(
            self.runbook_text,
            WIDENED_RULE_RE,
            "the closing-keyword rule was narrowed back to fix PRs; the "
            "2026-12-07 closes came from a record PR's keyword and a "
            "direct close, both outside the fix-PR reading",
        )

    def test_widened_rule_cites_the_record_pr_instance(self):
        # A record PR changes no code, so its keyword closes the
        # tracker with no run of anything to justify it; the instance
        # is what makes the widening non-hypothetical.
        self.assertRegex(self.runbook_text, RECORD_PR_INSTANCE_RE)
        self.assertRegex(
            self.runbook_text,
            RECORD_PR_EVIDENCE_RE,
            "the record-PR instance no longer carries its measured "
            "evidence (83 in-window runs, newest four minutes before "
            "the close); without the counts the instance reads as "
            "theoretical",
        )

    def test_widened_rule_cites_the_direct_close_instance(self):
        # The close kind no keyword can explain: nothing observed the
        # 06:11:38Z close of #867 at all. Keep the instance with the
        # rule so the audit's reason for existing stays grounded.
        self.assertRegex(self.runbook_text, DIRECT_CLOSE_INSTANCE_RE)

    def test_rule_names_the_close_event_audit(self):
        # The rule text now points at the audit script that observes
        # close events; if the pointer is dropped the audit becomes an
        # orphaned script nothing routes readers to.
        self.assertRegex(self.runbook_text, AUDIT_SCRIPT_RULE_RE)
        self.assertIn(
            AUDIT_SCRIPT_NAME,
            self.runbook_text,
            "the Closing the Loop section no longer names "
            "check_burst_tracker_closes.py; the close-event audit and "
            "the rule that cites it must move together",
        )

    def test_audit_rule_names_the_per_close_event_contract(self):
        # #937: the audit bullet must state the per-close-event rule
        # (both listing states walked, one verdict per close event from
        # the events endpoint) and cite the sibling lineage, so the
        # bullet cannot silently revert to the closed-only,
        # one-verdict-per-tracker walk the tap's own #867 and #906
        # proved blind.
        self.assertRegex(self.runbook_text, PER_CLOSE_EVENT_RULE_RE)
        self.assertRegex(self.runbook_text, OPEN_LISTING_WALK_RE)

    # ------------------------------------------------------------------
    # The audit's workflow half (the wiring the script's runbook
    # hand-off named for a workflows-capable lane): the patrol runs
    # the live audit on every run, so a collateral close is observed
    # automatically, not only by a lane reading the tracker by hand.
    # ------------------------------------------------------------------
    def test_patrol_workflow_wires_the_close_audit(self):
        # The "Audit closed burst trackers" step invokes the tested
        # script's live mode; dropping the step silently returns the
        # contract to honor-system between patrol runs.
        self.assertIn(
            "Audit closed burst trackers",
            self.patrol_text,
            "startup-failure-patrol.yml lost its Audit closed burst "
            "trackers step: the close-event audit no longer runs on "
            "patrol runs and the contract is observed only by hand; "
            "restore the step or flip the runbook's wired wording and "
            "this pin in the same PR",
        )
        self.assertIn(
            "check_burst_tracker_closes.py --summary --audit",
            self.patrol_text,
            "the patrol's audit step no longer invokes "
            "check_burst_tracker_closes.py --summary --audit: the "
            "step name survived but the tested script half is "
            "unwired (kubestellar/homebrew-tap#985 fixed the flag "
            "order: --summary must not sit between --audit and its "
            "repository value, argparse rejects that argv)",
        )

    def test_patrol_workflow_guards_the_audit_on_list_success(self):
        # The audit step must observe on every successful patrol run
        # (burst and clean window alike - the close it audits may have
        # landed hours before, between runs) but never run on a dead
        # query: a failed listing read must not audit, because an
        # error exit in the script's own polarity is the guard.
        self.assertRegex(
            self.patrol_text,
            r"- name: Audit closed burst trackers\n"
            r"(?:\s*#[^\n]*\n)*"
            r"\s*if: always\(\) && steps\.list\.outcome == 'success'\n",
            "the audit step's if: guard must stay "
            "always() && steps.list.outcome == 'success': keying it on "
            "run_count would skip the audit exactly when a close "
            "landed during a burst, and dropping the list-outcome "
            "check audits on a dead query",
        )

    def test_runbook_says_the_audit_is_wired(self):
        # The runbook must not regress to the pre-wiring hand-off
        # wording (the audit "is specified to run from the patrol
        # workflow after a workflows-capable lane wires it"): the
        # wiring landed, and a reader must find the step named.
        self.assertNotIn(
            "after a workflows-capable lane wires it",
            self.runbook_text,
            "the runbook still carries the pre-wiring hand-off "
            "wording for the audit; the workflow half landed, so flip "
            "the sentence to the wired step in the same PR",
        )
        self.assertIn(
            "Audit closed burst trackers",
            self.runbook_text,
            "the runbook's Closing the Loop section no longer names "
            "the wired audit step; the wired wording and the workflow "
            "step must move together",
        )

    def test_runbook_records_the_full_comment_page_refusal(self):
        # #921 (console-kb #4118's contract): the audit refuses to
        # judge a tracker whose comment page comes back exactly full,
        # because the all-clear can sit past page 1. The runbook must
        # record that refusal so a responder reading a red audit knows
        # the timeline needs a by-hand walk.
        self.assertIn(
            "refused rather than judged",
            self.runbook_text,
            "the close-audit paragraph no longer records the "
            "full-comment-page refusal (#921); flip the runbook "
            "sentence and this pin in the same PR",
        )

    # ------------------------------------------------------------------
    # The 2026-12-12 keyword closes (issue #993): both of that
    # morning's auto-filed trackers were closed by closing keywords
    # in their fix PRs at merge time, with zero runs of either
    # workflow at the fix SHA. The runbook's record is the only
    # receipt either close has - the close audit cannot see either
    # one (it judges only the burst-tracker title) - so these pins
    # are what keeps the fourth and fifth firings of the ban from
    # being forgotten the way prose-only rules forget.
    # ------------------------------------------------------------------
    def test_dec12_record_present(self):
        # The record's heading: without it the morning's two closes
        # exist nowhere except the closed issues' own timelines, and
        # the pattern reads as two isolated incidents rather than the
        # ban firing twice more within its honor-system lifetime.
        self.assertRegex(
            self.runbook_text,
            DEC12_RECORD_OPENING_RE,
            "the Closing the Loop section no longer carries the "
            "2026-12-12 keyword-close record: both of that morning's "
            "auto-filed trackers (#983, #985) were closed by closing "
            "keywords in fix PRs #984/#986 at merge time, and without "
            "the record the fourth and fifth firings of the ban have "
            "no receipt (issue #993)",
        )

    def test_dec12_record_states_the_zero_runs_fact(self):
        # The fact that makes both closes violations rather than
        # ordinary: neither fix had been executed even once when its
        # tracker closed. Trimming it turns the record into a note
        # about merge timing.
        self.assertRegex(
            self.runbook_text,
            DEC12_ZERO_RUNS_CLAIM_RE,
            "the 2026-12-12 record no longer states that both closes "
            "landed with zero runs of either workflow at the fix "
            "SHA; that fact is what makes both closes contract "
            "violations rather than quick turnarounds",
        )

    def test_dec12_record_cites_the_canary_instance(self):
        # #983 / PR #984: closed two seconds after merge, by the
        # keyword in the PR body. The tracker's own body carried the
        # do-not-close line; the keyword outran it.
        self.assertRegex(
            self.runbook_text,
            DEC12_CANARY_INSTANCE_RE,
            "the 2026-12-12 record no longer cites the #983 close's "
            "measured facts (closed 12:40:43Z, two seconds after PR "
            "#984 merged, by the `Closes #983` in its body); the "
            "instance is the record's evidence",
        )

    def test_dec12_record_cites_the_patrol_instance(self):
        # #985 / PR #986: closed one second after merge. The sharper
        # instance of the pair: the patrol has a dispatch trigger and
        # the rule's command existed, so the close was avoidable by
        # the runbook's own taught path.
        self.assertRegex(
            self.runbook_text,
            DEC12_PATROL_INSTANCE_RE,
            "the 2026-12-12 record no longer cites the #985 close's "
            "measured facts (closed 09:49:31Z, one second after PR "
            "#986 merged, by the `Closes #985` in its body)",
        )

    def test_dec12_record_states_the_dispatch_was_skipped(self):
        # The patrol fix could have been verified the same minute via
        # the dispatch rule's own command; the record must keep saying
        # it was not, or the close reads as the only option it had.
        self.assertRegex(
            self.runbook_text,
            DEC12_PATROL_DISPATCH_MISSED_RE,
            "the 2026-12-12 record no longer states that the patrol's "
            "dispatch-verify command was not run before the #985 "
            "close; the patrol has the workflow_dispatch trigger "
            "precisely so a fix can be verified without waiting for "
            "cron, and the record is the receipt that the taught path "
            "was skipped",
        )

    def test_dec12_record_states_the_canary_dispatch_rule_is_followable(self):
        # The structural half of the finding, corrected against the
        # workflow file itself: the canary DOES carry the
        # workflow_dispatch trigger (beside its schedule entry since
        # #709), so the #983 close was as avoidable as the #985 one -
        # the dispatch-and-verify rule simply was never taught for
        # the canary. The record must keep saying the rule is
        # followable, or a future responder waits for the cron again.
        self.assertRegex(
            self.runbook_text,
            DEC12_CANARY_DISPATCH_TEACHABLE_RE,
            "the 2026-12-12 record no longer states that the canary "
            "carries a workflow_dispatch trigger and the "
            "dispatch-and-verify rule is followable for a canary fix; "
            "without it a responder repeats the #983 close's wait for "
            "the cron (the original record's 'no dispatch trigger' "
            "claim was wrong - see the canary workflow pin below)",
        )

    def test_dec12_record_names_the_canary_dispatch_command(self):
        # The rule must be actionable for the canary the same way the
        # patrol rule is: the exact command, not a pointer.
        self.assertRegex(
            self.runbook_text,
            DEC12_CANARY_DISPATCH_COMMAND_RE,
            "the 2026-12-12 record no longer names the canary's "
            "dispatch command; the patrol rule's own pin holds that "
            "naming the exact command is what makes a 2am responder "
            "able to follow it",
        )

    def test_canary_workflow_still_has_dispatch_trigger(self):
        # The corrected record's claim is checked against the
        # workflow file itself, the same way the patrol's dispatch
        # pin works: the trigger the taught command depends on must
        # exist, or the record's followable-rule sentence becomes the
        # new false claim.
        self.assertRegex(
            self.canary_text,
            _DISPATCH_TRIGGER_RE,
            "alert-canary.yml no longer carries a workflow_dispatch "
            "trigger; the 2026-12-12 record's dispatch-and-verify "
            "teaching for the canary cannot be followed and must be "
            "re-derived",
        )

    def test_dec12_record_states_the_audit_scope_gap(self):
        # Why neither close has a mechanical observer: the audit
        # judges only the burst-tracker title. The sentence is the "
        # hand-off to the audit-scope extension specced on #993.
        self.assertRegex(
            self.runbook_text,
            DEC12_AUDIT_SCOPE_GAP_RE,
            "the 2026-12-12 record no longer states that the keyword "
            "ban has no mechanical enforcement for any non-burst "
            "`Workflow failure:` tracker; that sentence is what "
            "routes a responder to the audit-scope extension specced "
            "on #993",
        )

    def test_dec12_record_carries_the_reopen_guidance(self):
        # The responder instruction: if the 2026-12-13 slot reddens, "
        # reopen rather than let the next firing fork a fresh tracker.
        # It is the record's one forward-looking rule.
        self.assertRegex(
            self.runbook_text,
            DEC12_REOPEN_GUIDANCE_RE,
            "the 2026-12-12 record no longer tells a responder to "
            "reopen the corresponding tracker if the next scheduled "
            "slot reddens; without it the next firing forks a fresh "
            "issue instead of continuing the closed tracker's "
            "timeline (the #867 -> #890 -> #906 shape)",
        )

    # ------------------------------------------------------------------
    # The audit-scope extension (issue #993's enforcement half): the
    # record's audit-scope-gap sentence routes a responder to the
    # extension; these pins hold the extension to the runbook's
    # wired wording and the patrol workflow's second audit mode, so
    # the gap sentence and the mode that closes it cannot drift
    # apart (the same wiring-pair discipline the burst audit's own
    # pins carry).
    # ------------------------------------------------------------------
    def test_runbook_documents_the_all_titles_audit(self):
        self.assertRegex(
            self.runbook_text,
            ALL_TITLES_AUDIT_RULE_RE,
            "the Closing the Loop section no longer documents the "
            "all-titles audit (`--audit-all-titles`); without it the "
            "keyword ban's mechanical enforcement for non-burst "
            "trackers is an undocumented mode a responder cannot "
            "find",
        )

    def test_runbook_states_the_verifying_run_rule(self):
        self.assertRegex(
            self.runbook_text,
            VERIFYING_RUN_RULE_RE,
            "the all-titles audit's compliance rule (a run of the "
            "tracker's named workflow concluded success at or after "
            "the fix) is gone from the runbook; a responder reading "
            "a VIOLATION line cannot tell what the close was missing",
        )

    def test_runbook_states_the_owner_ruling_escape_hatch(self):
        self.assertRegex(
            self.runbook_text,
            ALL_TITLES_OWNER_RULING_RE,
            "the all-titles audit's owner-ruling escape hatch is gone "
            "from the runbook; without it the mode reads as if every "
            "ruling-shaped close is a violation",
        )

    def test_runbook_states_the_unresolvable_workflow_rule(self):
        self.assertRegex(
            self.runbook_text,
            UNRESOLVABLE_WORKFLOW_RE,
            "the all-titles audit's unresolvable-workflow rule (a "
            "tracker whose named workflow no longer resolves is "
            "reported, never skipped) is gone from the runbook; a "
            "responder reading such a VIOLATION cannot tell whether "
            "the workflow rename is the finding",
        )

    def test_patrol_workflow_wires_the_all_titles_audit(self):
        # The wiring half: the patrol's audit step runs the second
        # mode beside the burst read, guarded the same way, so every
        # successful patrol run observes both contracts.
        self.assertIn(
            "--summary --audit-all-titles",
            self.patrol_text,
            "the patrol's audit step no longer invokes "
            "check_burst_tracker_closes.py --summary "
            "--audit-all-titles: the #993 enforcement half is "
            "unwired, and the runbook's wired wording above is the "
            "only record of the mode; restore the step or flip the "
            "runbook and this pin in the same PR",
        )

    def test_runbook_names_the_all_titles_mode_verdict_prefix(self):
        # The verdict-line prefix distinguishes the two audits in a
        # shared step log; the runbook names it so a responder
        # grepping one line knows which contract judged the close.
        self.assertRegex(
            self.runbook_text,
            ALL_TITLES_VERDICT_PREFIX_RE,
            "the runbook no longer names the all-titles audit's "
            "verdict-line prefix (`tracker close audit:`); with both "
            "modes sharing one step log the prefix is the only "
            "greppable handle for which contract produced a line",
        )

    def test_runbook_states_the_filing_instant_bound_for_deliberate_closes(self):
        # Issue #998's fix: a deliberate close's verification window
        # opens at the tracker's filing instant, not the close
        # instant. Without the runbook sentence a responder reading a
        # deliberate close's verdict line cannot tell which bound
        # judged it, and the next reader of the audit could "fix" the
        # bound back to the close instant without meeting the record
        # of why that inverted the contract.
        self.assertRegex(
            self.runbook_text,
            FILING_INSTANT_BOUND_RE,
            "the runbook no longer states the filing-instant bound "
            "for deliberate closes (issue #998); the all-titles "
            "audit's window rule is half-documented and the close-"
            "instant bound it replaced can drift back in",
        )

    def test_runbook_states_the_completion_filter_rule(self):
        # Issue #1015: both run reads pass status=completed so an
        # in-flight run is excluded rather than counted as a failed
        # verification. Without the sentence a responder reading a
        # "none concluded success" line counts unfinished runs as
        # failures, and the filter can be dropped from either read
        # without any doc saying it was there.
        self.assertRegex(
            self.runbook_text,
            COMPLETION_FILTER_RULE_RE,
            "the runbook no longer states the completion filter on "
            "the all-titles audit's run reads (issue #1015); without "
            "it the audit's verdicts read as if in-flight runs were "
            "counted, and a responder cannot tell an unfinished run "
            "from a failed one",
        )

    def test_runbook_states_the_completion_filter_is_one_sided(self):
        # The polarity guard: the exclusion only removes false
        # failures, never creates a false pass. Without this sentence
        # the filter reads as if an in-flight-only window could read
        # clean, which it cannot - it stays a violation until a run
        # concludes.
        self.assertRegex(
            self.runbook_text,
            COMPLETION_FILTER_ONE_SIDED_RE,
            "the runbook no longer states that the completion filter "
            "is one-sided (issue #1015); the polarity rule is what "
            "keeps a future edit from widening the exclusion into "
            "silence on a still-unverified window",
        )

    def test_runbook_cites_the_985_inflight_instance(self):
        # The worked instance: the 2026-12-13 patrol run judged #985
        # from inside its own execution. A rule without its instance
        # reads as hypothetical; this is the evidence the filter is
        # not theoretical.
        self.assertRegex(
            self.runbook_text,
            COMPLETION_FILTER_INSTANCE_RE,
            "the runbook no longer cites the 2026-12-13 #985 in-flight "
            "instance for the completion filter (issue #1015); keep "
            "the instance with the rule so the next reader knows the "
            "class fired live",
        )

    def test_runbook_states_the_read_instant_rule(self):
        # Issue #1024: the verdict's read instant is the audit's own,
        # not the close's. Without the sentence a responder reading a
        # verdict line cannot tell which moment the conclusion was
        # read at, and the two live shapes (#1015's flicker, #1001's
        # permanent OK) read as stable facts.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_RULE_RE,
            "the runbook no longer states the verdict's read-instant "
            "rule (issue #1024); the all-titles audit's verdicts read "
            "as time-of-close facts they are not",
        )

    def test_runbook_states_the_reread_once_guidance(self):
        # The operational rule: a fresh violation on a young close is
        # re-read once before acting on it, because an in-flight run
        # at close time becomes visible the next day.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_REREAD_RE,
            "the runbook no longer teaches the re-read-once guidance "
            "for a verdict on a tracker closed within the last patrol "
            "cadence (issue #1024); a responder would act on a "
            "one-patrol-day flicker",
        )

    def test_runbook_cites_the_1001_outran_instance(self):
        # The worked instance: #1001 keyword-closed one second before
        # its verifying run existed. A rule without its instance
        # reads as hypothetical; this is the evidence the
        # under-reported class fired live.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_1001_INSTANCE_RE,
            "the runbook no longer cites the #1001 close-before-"
            "verification instance (issue #1024); keep the instance "
            "with the rule so the next reader knows the class fired "
            "live",
        )

    def test_runbook_pins_the_outran_reason_line(self):
        # The verdict line's exact appended wording: `- the run was
        # created <instant>, after the close; the close outran its
        # verifying run by <gap>`. Pinning the phrase keeps the doc
        # and the classifier's reason line from drifting apart.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_REASON_LINE_RE,
            "the runbook no longer pins the outrun-close reason "
            "line's wording (issue #1024); a responder grepping the "
            "log cannot match the documented phrase to the line the "
            "audit prints",
        )

    def test_runbook_states_the_verdict_stays_compliant(self):
        # The polarity note: the verdict does not flip on this change
        # (the run did conclude success; #1015's one-sided rule stays
        # intact), and the enforcement gap belongs to the keyword
        # ban, not the audit.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_COMPLIANCE_KEPT_RE,
            "the runbook no longer states that the outrun-close "
            "verdict stays compliant and why (issue #1024); without "
            "the sentence the distinction reads like a new violation "
            "class and a future edit could flip verdicts on it",
        )

    def test_runbook_pins_the_probe_bound(self):
        # The probe's exact bound: successes created in
        # [close, close + 60 minutes]. Pinning the number keeps the
        # doc and POST_CLOSE_PROBE_MINUTES from drifting apart.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_PROBE_BOUND_RE,
            "the runbook no longer pins the post-close probe's "
            "60-minute bound (issue #1024); a responder cannot tell "
            "how far past the close the distinction reads from, and "
            "the bound can change without the doc noticing",
        )

    def test_runbook_states_the_probe_is_one_sided(self):
        # The polarity note: the probe under-reports (a settled
        # close reads plain, a slow fix beyond the bound reads
        # plain), never fabricates a distinction.
        self.assertRegex(
            self.runbook_text,
            READ_INSTANT_PROBE_ONE_SIDED_RE,
            "the runbook no longer states that the post-close probe "
            "is one-sided (issue #1024); without the sentence the "
            "probe reads as if a plain reason proved the run "
            "predated the close, which it cannot",
        )

    def test_slo_doc_states_the_read_instant_property(self):
        # docs/slo.md carries the same property beside its audit
        # entry, so an operator reading only the SLO doc learns the
        # verdicts' read-instant semantics.
        self.assertRegex(
            self.slo_text,
            SLO_READ_INSTANT_RE,
            "docs/slo.md no longer states that the audit's verdicts "
            "are read at audit time, not close time (issue #1024); "
            "the SLO doc's audit entry reads as if verdicts were "
            "close-instant facts",
        )


if __name__ == "__main__":
    unittest.main()
