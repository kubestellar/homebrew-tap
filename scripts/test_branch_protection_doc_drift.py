#!/usr/bin/env python3
"""Drift tests for the branch-protection policy and admin-runbook state.

``.github/branch-protection-policy.md``,
``runbooks/apply-main-branch-protection.md`` and the pre-merge-gate entry
in ``docs/slo.md`` describe the branch protection applied to ``main`` on
2026-10-09 by the repo admin (recorded in the closing comment of
[#678](https://github.com/kubestellar/homebrew-tap/issues/678)). Before
that application, all three documents described *proposed* settings and
an *open* action item; after it, they were stale in three ways an
operator would act on:

1. The policy doc required "Required approving reviews: 1" and the admin
   runbook proposed ``required_approving_review_count: 1`` — the applied
   state deliberately has **no** review requirement (hive automation
   merges its own PRs with zero approvals; CI contexts gate the merge
   instead). An operator auditing merge rules from the old doc would
   expect PRs to be blocked without an approval and read the observed
   zero-approval merges as a protection regression, not the recorded
   decision.
2. Both documents pointed at #678 as an open tracker ("the
   branch-protection action item below remains open"). #678 was closed
   on 2026-10-09 with the application; the docs kept sending readers to
   a dead tracker for an already-made decision.
3. The admin runbook's Apply block scoped the goreleaserbot bypass via
   ``restrictions.users: ["goreleaserbot"]``, while the applied state
   uses ``enforce_admins: false`` as the bypass because the bot pushes
   with an admin PAT, not under its own identity. Copying the runbook's
   block verbatim would break the formula publish flow.

These tests pin the corrected facts so the documents cannot silently
regress to the pre-application (or any other) state:

- the applied date, the two required contexts, the absent review
  requirement, and the disabled force-push/deletion, as recorded in
  #678's close comment;
- the scoped-bypass explanation (admin PAT + ``enforce_admins: false``)
  in both the policy doc and the runbook;
- that neither document presents #678 or the bypass as unresolved.

Standalone ``unittest`` module, no third-party dependencies, discovered
by ``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml`` (the discovery contract
every other ``scripts/test_*.py`` in this repository follows).
"""

import re
import unittest
from pathlib import Path

from lib_slo_pages import slo_pages

REPO_ROOT = Path(__file__).resolve().parent.parent
POLICY_DOC = REPO_ROOT / ".github" / "branch-protection-policy.md"
RUNBOOK = REPO_ROOT / "runbooks" / "apply-main-branch-protection.md"
SLO_DOC = slo_pages()

# The applied state, as recorded in the admin's closing comment on #678
# (2026-10-09T15:13:47Z) and verified live (branch reports protected, the
# two contexts appear as required checks on merged PRs).
APPLIED_DATE = "2026-10-09"
REQUIRED_CONTEXTS = ("brew-ci gate", "unit tests + drift check")
TRACKER_REF = "kubestellar/homebrew-tap/issues/678"

# Pre-application wording that must not come back. Each phrase describes
# either an unapplied proposal or an open tracker; both are stale after
# the 2026-10-09 application.
STALE_PHRASES = (
    "action item below remains open",
    "Until a maintainer resolves this",
    "must have the following protection rules enabled",
)


class BranchProtectionDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy_text = POLICY_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The documents exist and name the tracker they record.
    # ------------------------------------------------------------------
    def test_policy_doc_exists(self):
        self.assertTrue(
            POLICY_DOC.is_file(),
            ".github/branch-protection-policy.md does not exist, but "
            "runbooks/apply-main-branch-protection.md and docs/slo.md "
            "both cite it as the branch-protection reference — deleting "
            "it without updating those links orphans the applied-state "
            "record",
        )

    def test_runbook_exists(self):
        self.assertTrue(
            RUNBOOK.is_file(),
            "runbooks/apply-main-branch-protection.md does not exist, but "
            ".github/branch-protection-policy.md's Applying section and "
            "docs/slo.md's pre-merge-gate entry both point at it",
        )

    def test_policy_doc_cites_the_tracker(self):
        self.assertIn(
            TRACKER_REF,
            self.policy_text,
            "the policy doc no longer cites #678, the issue whose close "
            "comment is the only in-repo record of the applied "
            "protection state — keep the citation so the decision stays "
            "traceable",
        )

    def test_runbook_cites_the_tracker(self):
        self.assertIn(
            TRACKER_REF,
            self.runbook_text,
            "the admin runbook no longer cites #678, whose closing "
            "comment records the applied settings and the deliberate "
            "omissions this runbook explains",
        )

    # ------------------------------------------------------------------
    # 2. The applied facts are pinned: date, contexts, review omission,
    #    force-push/deletion.
    # ------------------------------------------------------------------
    def test_policy_doc_pins_application_date(self):
        self.assertIn(
            APPLIED_DATE,
            self.policy_text,
            "the policy doc no longer pins the 2026-10-09 application "
            "date from #678's close comment — an operator reading it "
            "cannot tell the described state is live rather than "
            "proposed",
        )

    def test_runbook_pins_applied_status(self):
        self.assertIn(
            "APPLIED",
            self.runbook_text,
            "the admin runbook no longer marks its settings as applied — "
            "a reader would re-apply (or assume the settings are "
            "missing) instead of verifying",
        )

    def test_policy_doc_lists_both_required_contexts(self):
        for context in REQUIRED_CONTEXTS:
            with self.subTest(context=context):
                self.assertIn(
                    context,
                    self.policy_text,
                    f"the policy doc no longer lists '{context}' as a "
                    "required context — #678's close comment and the "
                    "live protection state both name exactly the two "
                    "contexts; update the doc and this test together",
                )

    def test_runbook_apply_block_lists_both_required_contexts(self):
        apply_block = self.runbook_text.split("## Apply", 1)[-1]
        for context in REQUIRED_CONTEXTS:
            with self.subTest(context=context):
                self.assertIn(
                    context,
                    apply_block,
                    f"the runbook's Apply block no longer carries "
                    f"'{context}' — the block is the re-apply reference "
                    "and must match the applied state recorded in #678",
                )

    def test_runbook_apply_block_has_no_review_requirement(self):
        apply_block = self.runbook_text.split("## Apply", 1)[-1]
        self.assertIn(
            '"required_pull_request_reviews": null',
            apply_block,
            "the runbook's Apply block no longer carries "
            "required_pull_request_reviews: null — the applied state "
            "deliberately has no review requirement (hive automation "
            "merges its own PRs with zero approvals; a requirement "
            "would deadlock it, per #678's close comment)",
        )

    def test_policy_doc_records_the_review_omission(self):
        # The header must say the review requirement is deliberately not
        # enabled, so a zero-approval merge reads as the recorded
        # decision, not a protection regression.
        self.assertIn(
            "Deliberately not enabled",
            self.policy_text,
            "the policy doc no longer records that the approving-review "
            "requirement is deliberately not enabled — without it, the "
            "zero-approval merges the hive performs look like a "
            "protection regression to an auditor",
        )

    # ------------------------------------------------------------------
    # 3. The goreleaserbot bypass is documented as applied, and the
    #    documents no longer present the tracker as open.
    # ------------------------------------------------------------------
    def test_policy_doc_documents_the_scoped_bypass(self):
        self.assertIn(
            "enforce_admins",
            self.policy_text,
            "the policy doc no longer names enforce_admins — it is the "
            "scoped bypass that admits goreleaserbot's admin-PAT "
            "formula pushes (the documented exception the Known "
            "exception section describes)",
        )
        self.assertIn(
            "admin PAT",
            self.policy_text,
            "the policy doc no longer explains that the goreleaserbot "
            "pushes are authenticated with an admin PAT — the reason "
            "the bypass is enforce_admins: false rather than a "
            "restrictions block (a restrictions entry would not match "
            "the admin-PAT identity)",
        )

    def test_runbook_documents_the_scoped_bypass(self):
        self.assertIn(
            "admin PAT",
            self.runbook_text,
            "the admin runbook no longer explains the admin-PAT basis "
            "of the goreleaserbot bypass — without it, the runbook's "
            "null restrictions block reads as an omission rather than "
            "the recorded decision",
        )

    def test_runbook_no_longer_proposes_restrictions_users(self):
        # The pre-application runbook scoped the bypass via
        # restrictions.users: ["goreleaserbot"], which does not match the
        # admin-PAT identity the bot pushes with. The corrected Apply
        # block must not carry it.
        apply_block = self.runbook_text.split("## Apply", 1)[-1]
        self.assertNotIn(
            '"restrictions": {"users"',
            apply_block,
            "the runbook's Apply block again scopes the bypass via "
            "restrictions.users — that shape was replaced by "
            "enforce_admins: false because goreleaserbot pushes with an "
            "admin PAT; re-applying the restrictions block would break "
            "the formula publish flow",
        )

    def test_no_doc_presents_the_tracker_as_open(self):
        for name, text in (
            ("policy doc", self.policy_text),
            ("runbook", self.runbook_text),
        ):
            for phrase in STALE_PHRASES:
                with self.subTest(doc=name, phrase=phrase):
                    self.assertNotIn(
                        phrase,
                        text,
                        f"the {name} still carries '{phrase}' — #678 was "
                        "closed by the 2026-10-09 application; the "
                        "documents must describe the applied state, not "
                        "an open action item",
                    )

    # ------------------------------------------------------------------
    # 4. The SLO doc's pre-merge-gate entry matches the applied state.
    # ------------------------------------------------------------------
    def test_slo_doc_no_longer_defers_to_the_closed_tracker(self):
        # The SLO entry used to say "the remaining branch-protection
        # action item is tracked in #678" — the tracker is closed with
        # the work applied, so the entry must describe the documented
        # exception instead of deferring to a dead tracker.
        self.assertNotIn(
            "remaining branch-protection action item",
            self.slo_text,
            "docs/slo.md still defers the branch-protection follow-up "
            "to an 'action item' — #678 is closed with the settings "
            "applied; the entry should describe the documented "
            "goreleaserbot exception",
        )

    def test_slo_doc_describes_the_exception_as_documented(self):
        self.assertIn(
            "documented exception",
            self.slo_text,
            "docs/slo.md's pre-merge-gate entry no longer states the "
            "goreleaserbot direct-push flow is a deliberate, documented "
            "exception — the phrase is what distinguishes the recorded "
            "decision from an unresolved gap",
        )

    def test_slo_doc_links_the_admin_runbook(self):
        self.assertIn(
            "runbooks/apply-main-branch-protection.md",
            self.slo_text,
            "docs/slo.md no longer links the admin runbook from its "
            "pre-merge-gate entry — the link is how a reader reaches "
            "the applied shape without querying the branch-protection "
            "API (a 403 for non-admins)",
        )

    # ------------------------------------------------------------------
    # 5. Cross-references between the two documents stay intact.
    # ------------------------------------------------------------------
    def test_policy_doc_links_the_admin_runbook(self):
        self.assertIn(
            "apply-main-branch-protection.md",
            self.policy_text,
            "the policy doc no longer links the admin runbook — the two "
            "documents describe the same protection state and must stay "
            "cross-referenced",
        )

    def test_runbook_links_the_policy_doc(self):
        self.assertIn(
            "branch-protection-policy.md",
            self.runbook_text,
            "the admin runbook no longer links the policy doc — the two "
            "documents describe the same protection state and must stay "
            "cross-referenced",
        )


if __name__ == "__main__":
    unittest.main()
