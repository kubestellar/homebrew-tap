#!/usr/bin/env python3
r"""Drift tests pinning the Formula currency SLI row to the detector
that serves it (issue #1128's item 4, the postmortem's pin style -
``scripts/test_nightly_channel_postmortem_drift.py`` is the model).

``docs/slo.md``'s **Formula currency** SLI row and its detector bullet
name four repository-verifiable facts, and this suite pins them so the
doc and the files it cites cannot drift apart silently:

1. the detector exists: ``scripts/check_formula_currency.py`` carries
   the classify/emit functions the bullet names, and its regression
   suite ``scripts/test_check_formula_currency.py`` exists beside it;
2. the record exists: the script emits the bounded
   ``FORMULA_CURRENCY_SUMMARY:`` line through
   ``scripts/lib_emit_summary.py`` (the shared wire contract), with
   the five fields the row names;
3. the SLI row names the script as its source and carries the
   upstream mapping the script reads (kubestellar-mcp for
   ops/deploy, console for kc-agent);
4. the wiring state is honest: the bullet's workflow half is unwired
   (no ``validate-formulae.yml`` step invokes the script), so the doc
   must carry the by-hand backstop command and the "once its workflow
   half lands" wording; the day the step lands, the same PR must drop
   the unwired wording (the both-directions rule every
   ``*_wiring_doc_drift`` suite in this repository follows - this
   suite is that family's member for this record, detected the same
   way: a non-comment ``run:`` line invoking the script).

Standard-library ``unittest`` only; discovered by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``, whose daily scheduled run exercises this
suite even on doc-only PRs the dorny paths filter skips.
"""

import re
import unittest
from pathlib import Path

from lib_slo_pages import slo_pages

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "check_formula_currency.py"
SCRIPT_SUITE = REPO_ROOT / "scripts" / "test_check_formula_currency.py"
SLO_DOC = slo_pages()
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "validate-formulae.yml"


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    """Compile ``phrase`` to a whitespace-flexible regex (the wiring
    family's standard shape): words joined with ``\\s+`` so a cosmetic
    re-wrap of the doc that keeps the wording does not fail the pin;
    any wording change still does. Kept local rather than imported
    from ``lib_wiring_doc_drift`` so this suite reads standalone, the
    same standalone-fixture discipline
    ``test_event_caller_watch_table_doc_drift.py`` follows."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


# The wiring act: a non-comment run line invoking the script. A
# comment mentioning it does not wire it (the family's
# comment-does-not-wire rule).
_WIRING_ACT_RE = re.compile(r"check_formula_currency\.py")


def _wired() -> bool:
    """True when validate-formulae.yml invokes the script on an
    executed line (issue #1128's item 2, the workflow half)."""
    if not WORKFLOW.is_file():
        return False
    return any(
        _WIRING_ACT_RE.search(line) and not line.lstrip().startswith("#")
        for line in WORKFLOW.read_text(encoding="utf-8").splitlines()
    )


class FormulaCurrencyDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script_text = SCRIPT.read_text(encoding="utf-8")
        cls.suite_text = SCRIPT_SUITE.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.wired = _wired()

    # ------------------------------------------------------------------
    # 1. The detector and its suite exist, with the named functions.
    # ------------------------------------------------------------------
    def test_detector_script_exists(self):
        self.assertTrue(
            SCRIPT.is_file(),
            "docs/slo.md's Formula currency row names "
            "scripts/check_formula_currency.py as its source; the "
            "script must exist in the same tree as the doc that "
            "cites it",
        )

    def test_detector_suite_exists(self):
        self.assertTrue(
            SCRIPT_SUITE.is_file(),
            "the Formula currency bullet names "
            "scripts/test_check_formula_currency.py; a detector "
            "whose regression suite is deleted must take its doc "
            "entry with it",
        )

    def test_classifier_and_record_functions_exist(self):
        for needle in (
            "def classify_formula_currency(",
            "def live_currency_check(",
            'SUMMARY_MARKER = "FORMULA_CURRENCY_SUMMARY"',
            "from lib_emit_summary import emit_ci_summary",
            "from formula_parser import VERSION_LINE_RE",
        ):
            self.assertIn(
                needle,
                self.script_text,
                f"check_formula_currency.py no longer carries {needle!r}; "
                "the doc bullet and this suite pin the detector's shape",
            )

    def test_upstream_mapping_covers_the_documented_repositories(self):
        # The doc names the two upstream repositories; the script's
        # mapping must carry both, or the row overstates coverage.
        for repository in (
            "kubestellar/kubestellar-mcp",
            "kubestellar/console",
        ):
            self.assertIn(
                repository,
                self.script_text,
                f"check_formula_currency.py's UPSTREAM_BY_HOMEPAGE no "
                f"longer maps {repository}; docs/slo.md's Formula "
                "currency row names it as a covered upstream",
            )

    # ------------------------------------------------------------------
    # 2. The record's name and fields are pinned on both sides.
    # ------------------------------------------------------------------
    def test_sli_row_names_the_record_fields(self):
        self.assertRegex(
            self.slo_text,
            _reflow_safe("`FORMULA_CURRENCY_SUMMARY:` record (status, formula_count, stale_count, max_behind, stale_list)"),
            "the Formula currency SLI row must name the record and its "
            "five fields; a field added to or removed from the record "
            "must update the row in the same PR",
        )

    def test_sli_row_names_the_script_as_source(self):
        self.assertRegex(
            self.slo_text,
            _reflow_safe("**Formula currency** | Time from an upstream stable release"),
            "the Formula currency SLI row's definition half must keep "
            "the upstream-release-to-commit framing the issue filed",
        )
        self.assertRegex(
            self.slo_text,
            _reflow_safe("check_formula_currency.py` (issue [#1128](https://github.com/kubestellar/homebrew-tap/issues/1128))"),
            "the Formula currency SLI row must name the detector script "
            "and the issue that filed the direction",
        )

    # ------------------------------------------------------------------
    # 3. The doc's wiring claim matches the workflow's actual state,
    #    both directions (the family's standard shape).
    # ------------------------------------------------------------------
    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                _reflow_safe("once its workflow half lands"),
                "validate-formulae.yml invokes check_formula_currency.py "
                "but docs/slo.md still carries the unwired wording; drop "
                "the by-hand-only clause in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                _reflow_safe("once its workflow half lands"),
                "the Formula currency detector's workflow half is unwired "
                "(no validate-formulae.yml step invokes it), so "
                "docs/slo.md must keep the by-hand-backstop wording; "
                "either land the wiring step or keep the honest state",
            )

    def test_unwired_state_keeps_the_by_hand_command(self):
        # The between-schedules backstop the doc teaches must be a
        # command that actually runs (the doc's own local-gates
        # discipline: every stated command is reproducible).
        if not self.wired:
            self.assertRegex(
                self.slo_text,
                _reflow_safe("python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap"),
                "while the workflow half is unwired, the doc must carry "
                "the by-hand command a maintainer runs between "
                "schedules",
            )

    def test_workflow_file_exists_for_the_wiring_detector(self):
        # The detector's stated future home must exist, or the wiring
        # state read is a failed read, not an honest unwired state.
        self.assertTrue(
            WORKFLOW.is_file(),
            "validate-formulae.yml no longer exists; the wiring "
            "detector this suite branches on cannot anchor - update "
            "scripts/test_formula_currency_doc_drift.py in the same "
            "PR",
        )


if __name__ == "__main__":
    unittest.main()
