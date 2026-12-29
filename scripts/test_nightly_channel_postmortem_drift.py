#!/usr/bin/env python3
"""Drift tests for the nightly-channel clobber postmortem.

``docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md`` (filed per
[#839](https://github.com/kubestellar/homebrew-tap/issues/839)) records the
resolved incident in which every upstream nightly release overwrote this
tap's stable-channel formula files from 2026-01-29 to 2026-12-04. The
postmortem's claims lean on several repository-verifiable facts; these tests
pin them so the document and the files it cites cannot drift apart silently:

1. The tap-side detector the postmortem names — the non-fatal nightly-channel
   WARN — still exists: ``validate_formulae.py`` still imports/exports
   ``find_nightly_channel_warnings`` and still applies it in ``validate()``,
   and its regression test
   (``scripts/test_nightly_channel_warning_invariants.py``) still exists. If
   the WARN is deleted, the postmortem's "keep the WARN as the regression
   detector" action item is stale and the doc must change with it.
2. The formulae the postmortem names as the publish targets are exactly the
   formulae this tap ships, so a formula added or removed changes the
   incident's blast radius as the doc describes it.
3. The two upstream fixes and the tap-side repin the postmortem cites are
   identified by number in the document (console#25207, kubestellar-mcp#1417,
   tap #827), and the SLO record in ``docs/slo.md`` links the postmortem.
   A doc edit that drops a citation, or an slo.md edit that orphans the
   postmortem, fails here.
4. The postmortem keeps the template's required section headings, so a
   rewrite that silently drops a section (Timeline, Action Items, ...) is
   caught rather than unnoticed.

Standalone ``unittest`` module, no third-party dependencies, discovered
by ``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml`` (the discovery contract every
other ``scripts/test_*.py`` in this repository follows).
"""

import unittest
from pathlib import Path

from lib_slo_pages import slo_pages

REPO_ROOT = Path(__file__).resolve().parent.parent
POSTMORTEM = (
    REPO_ROOT / "docs" / "postmortems" / "2026-01-29-nightly-clobber-stable-channel.md"
)
SLO_DOC = slo_pages()
VALIDATOR = REPO_ROOT / "scripts" / "validate_formulae.py"
WARN_TEST = REPO_ROOT / "scripts" / "test_nightly_channel_warning_invariants.py"
FORMULA_DIR = REPO_ROOT / "Formula"

# The upstream fixes and the tap-side repin the postmortem cites. Each is a
# load-bearing citation: the Status blockquote and the Timeline both rest on
# them, and an edit that renumbers or drops one makes the record unfollowable.
UPSTREAM_FIX_REFS = (
    "kubestellar/console/pull/25207",
    "kubestellar/kubestellar-mcp/pull/1417",
    "kubestellar/kubestellar-mcp/issues/1414",
    "kubestellar/homebrew-tap/pull/827",
)

# The template's required sections (docs/postmortem-template.md). The drift
# test holds the postmortem to the template's shape, not just its existence.
REQUIRED_SECTIONS = (
    "## Summary",
    "## Impact",
    "## Root Cause",
    "## Detection",
    "## Response",
    "## Timeline",
    "## What Went Well",
    "## What Went Poorly",
    "## Where We Got Lucky",
    "## Action Items",
)

# The formulas the incident's blast radius is described over.
INCIDENT_FORMULAS = ("kc-agent.rb", "kubestellar-ops.rb", "kubestellar-deploy.rb")

# The resolved-state facts pinned in the Status blockquote. The class
# duration and the terminal-instance duration are the SLO-miss arithmetic;
# softening them (or "rounding" the budget overrun down) rewrites the
# incident's severity basis.
CLASS_START = "2026-01-29"
TERMINAL_INSTANCE_DURATION = "16h47m32s"
BUDGET_RATIO = "~8.4x"

# The detector contract the postmortem's first open action item depends on.
WARN_FUNCTION = "def find_nightly_channel_warnings("
WARN_CALLSITE = "channel_warnings = find_nightly_channel_warnings(parsed)"


class NightlyChannelPostmortemDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.postmortem_text = POSTMORTEM.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.validator_text = VALIDATOR.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. The tap-side detector the postmortem names still exists.
    # ------------------------------------------------------------------
    def test_postmortem_exists(self):
        # Every other assertion presupposes this; give the failure its own
        # message so a deleted postmortem reads as the regression it is.
        self.assertTrue(
            POSTMORTEM.is_file(),
            "docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md "
            "does not exist, but docs/slo.md records the incident's SLO miss "
            "and links this postmortem — deleting the doc without updating "
            "slo.md and this test silently drops the incident record the "
            "any-level budget rule required",
        )

    def test_validator_still_has_the_nightly_channel_warn(self):
        # The postmortem's "keep the WARN as the regression detector" action
        # item is the tap-side guard for this incident class: a recurrence
        # (an upstream withhold regressing) prints it on the next
        # Validate Formulae run. Removing the function, or unwiring it from
        # validate(), reopens the class with no detector.
        self.assertIn(
            WARN_FUNCTION,
            self.validator_text,
            "validate_formulae.py no longer defines "
            "find_nightly_channel_warnings(): the nightly-channel WARN the "
            "postmortem names as this incident class's regression detector "
            "is gone — update the postmortem and this test together, and "
            "restore the detector unless a better one replaced it",
        )
        self.assertIn(
            WARN_CALLSITE,
            self.validator_text,
            "validate_formulae.py still defines find_nightly_channel_warnings "
            "but validate() no longer calls it: a WARN that never runs is "
            "not a detector — rewire it or update the postmortem",
        )

    def test_nightly_channel_warn_regression_test_exists(self):
        self.assertTrue(
            WARN_TEST.is_file(),
            "scripts/test_nightly_channel_warning_invariants.py does not "
            "exist: the nightly-channel WARN has lost its regression "
            "coverage, and the postmortem's detector claim with it",
        )

    # ------------------------------------------------------------------
    # 2. The incident's blast radius still matches the tap's contents.
    # ------------------------------------------------------------------
    def test_incident_formulas_are_the_taps_formulas(self):
        shipped = sorted(p.name for p in FORMULA_DIR.glob("*.rb"))
        self.assertEqual(
            shipped,
            sorted(INCIDENT_FORMULAS),
            f"the tap now ships {shipped}, but the nightly-channel postmortem "
            f"describes the incident over {sorted(INCIDENT_FORMULAS)} — a "
            "formula added or removed changes the blast radius the doc "
            "records; update the postmortem's Impact section and "
            "INCIDENT_FORMULAS together",
        )

    def test_postmortem_names_each_incident_formula(self):
        for name in INCIDENT_FORMULAS:
            with self.subTest(formula=name):
                self.assertIn(
                    name,
                    self.postmortem_text,
                    f"the postmortem no longer names {name}, one of the "
                    "formulae the incident clobbered",
                )

    # ------------------------------------------------------------------
    # 3. Citations and cross-references stay intact.
    # ------------------------------------------------------------------
    def test_upstream_fix_citations_present(self):
        for ref in UPSTREAM_FIX_REFS:
            with self.subTest(ref=ref):
                self.assertIn(
                    ref,
                    self.postmortem_text,
                    f"the postmortem no longer cites {ref}: the Status "
                    "blockquote and Timeline both rest on the upstream fixes "
                    "and the repin it identifies — restore the citation or "
                    "update the record and this test together",
                )

    def test_slo_doc_links_the_postmortem(self):
        # The SLO-miss record is the postmortem's discovery path; the link
        # is also what keeps the any-level budget rule auditable.
        self.assertIn(
            "postmortems/2026-01-29-nightly-clobber-stable-channel.md",
            self.slo_text,
            "docs/slo.md no longer links the nightly-channel postmortem — "
            "its rollback-budget SLO-miss paragraph would point nowhere",
        )

    def test_slo_doc_records_both_upstream_fixes(self):
        # The resolution is two-sided (console + mcp); an slo.md that names
        # only one half understates what a recurrence would require.
        for ref in ("kubestellar/console/pull/25207",
                    "kubestellar/kubestellar-mcp/pull/1417"):
            with self.subTest(ref=ref):
                self.assertIn(
                    ref,
                    self.slo_text,
                    f"docs/slo.md's nightly-channel SLO-miss record no "
                    f"longer cites {ref}; the record would understate the "
                    "two-sided fix that resolved the incident",
                )

    # ------------------------------------------------------------------
    # 4. The record keeps its template shape and its pinned arithmetic.
    # ------------------------------------------------------------------
    def test_required_sections_present(self):
        for section in REQUIRED_SECTIONS:
            with self.subTest(section=section):
                self.assertIn(
                    section,
                    self.postmortem_text,
                    f"the postmortem lost its '{section}' section — the "
                    "template (docs/postmortem-template.md) requires it, and "
                    "dropping it silently removes the record's structure",
                )

    def test_status_blockquote_marks_resolved(self):
        self.assertIn(
            "**Status: RESOLVED",
            self.postmortem_text,
            "the postmortem's Status blockquote no longer marks the "
            "incident resolved — the upstream fixes landed 2026-12-04 and "
            "were verified on 2026-12-05; an edit that reopens the status "
            "must also update docs/slo.md's record and this test",
        )

    def test_class_start_is_pinned(self):
        # 2026-01-29 is the first nightly overwrite in tap history (dcbbb25,
        # kc-agent v0.3.6-nightly.20260129). Moving it rewrites ~10.3 months
        # of exposure.
        self.assertIn(
            CLASS_START,
            self.postmortem_text,
            "the postmortem no longer pins the 2026-01-29 class start; the "
            "exposure window it records is the incident's scale",
        )

    def test_terminal_instance_duration_is_pinned(self):
        # 2026-12-04T05:14:49Z -> 22:02:21Z = 16h47m32s. This is the number
        # the >2h budget rule was breached by; softening it re-derives the
        # postmortem's own justification.
        self.assertIn(
            TERMINAL_INSTANCE_DURATION,
            self.postmortem_text,
            "the postmortem no longer pins the 16h47m32s terminal-instance "
            "duration — the SLO-breach arithmetic in docs/slo.md (~8.4x the "
            "2-hour budget) rests on it",
        )

    def test_budget_breach_ratio_is_pinned(self):
        self.assertIn(
            BUDGET_RATIO,
            self.postmortem_text,
            "the postmortem no longer pins the ~8.4x budget-breach ratio; "
            "docs/slo.md's record cites the same figure — keep them in the "
            "same change",
        )


if __name__ == "__main__":
    unittest.main()
