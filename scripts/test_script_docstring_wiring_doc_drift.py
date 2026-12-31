#!/usr/bin/env python3
r"""Drift tests pining each detector script's OWN header narration to
the wiring state of the workflow step it describes.

The finding this suite closes (filed by the operations lane): three
production scripts carried header comments/docstrings narrating their
workflow half as an OPEN TODO after that half had landed:

1. ``scripts/scan_summary.sh`` said its wiring "lives under
   ``.github/workflows/`` and needs a workflows-capable lane or a
   maintainer; ``scripts/test_scan_summary_wiring_doc_drift.py``
   holds the unwired state in both directions until it lands" - while
   PR #1060 (issue #1059, commit ``c5d8e92``) had already landed the
   summary steps in all three workflows (``codeql.yml``,
   ``scorecard.yml``, ``stale.yml``).
2. ``scripts/check_formula_currency.py`` said its wiring half
   "needs a workflows-capable lane or a maintainer; until it lands,
   the by-hand form ... is the between-schedules backstop" - while
   PR #1140 (issue #1139, commit ``5c07345``) had already landed the
   ``Check formula currency against upstream releases`` step in
   ``validate-formulae.yml``. The same docstring also mislabeled
   ``scan_summary.sh``'s half as "unwired".
3. ``scripts/patrol-modes/event-caller-failure-count.sh`` said its
   workflow half (the patrol/canary step reading the count and
   filing the tracker) "needs a workflows-capable lane" - while
   issue #1108's wiring had already landed the
   ``Check for event-caller startup failures`` step in
   ``alert-canary.yml``.

Why the existing family missed these: every
``*_wiring_doc_drift.py`` suite pins ``docs/slo.md`` and the
runbooks to the workflow's state - none of them reads the SCRIPT's
own header, so the wiring PRs (which correctly flipped the docs)
left the script narration stale. A reader opening the script first
(the natural entry point for "why does this exist / does it run in
CI?") was told the exact opposite of the truth.

Both directions are pinned per site, the same shape every
wiring-state suite in this family takes:

- while a site's workflow wiring is absent, the site's header must
  carry its pending wording (this suite holds the honest state);
- once the wiring lands, the same PR must rewrite the site's header
  to the wired statement, and this suite enforces that rewrite by
  rejecting the pending phrase and requiring a wired phrase that
  names the host.

Detection is deliberately the family's comment-does-not-wire rule,
applied to the WORKFLOW side only: the wiring act is a non-comment
line of the named workflow invoking the site's script/mode. The
SCRIPT side is pinned by wording (a pending phrase must disappear;
a wired phrase naming the host must appear), because a script
header cannot be "invoked" - its text is the claim under test.

Only the standard library is imported. The suite is picked up by
the ``test_*.py`` discovery ``scripts/unittest_summary.sh`` performs
for ``validate-formulae.yml``, so the daily scheduled run executes
it even when a doc-only change is skipped by the dorny path filter.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"


def _reflow_safe(phrase: str) -> re.Pattern[str]:
    r"""Compile ``phrase`` to a whitespace-flexible regex (the wiring
    family's standard shape): words joined with ``\s+`` so a cosmetic
    re-wrap that keeps the wording does not fail the pin."""
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


def _invoked(workflow: str, script_re: re.Pattern[str]) -> bool:
    """True when ``workflow`` carries a non-comment line matching
    ``script_re`` (the family's comment-does-not-wire rule)."""
    text = (WORKFLOWS_DIR / workflow).read_text(encoding="utf-8")
    return any(
        script_re.search(line) and not line.lstrip().startswith("#")
        for line in text.splitlines()
    )


# Per-site contract. Each entry names:
#   script   - the file whose header narration is the claim under test
#   workflow - the workflow whose invocation state decides the branch
#   act      - the regex recognizing the wiring act on an executed line
#   pending  - the phrase that must appear while unwired and vanish
#              once wired (anchored to this site's own subject)
#   wired    - the phrase that must appear once wired, naming the host
SITES = {
    "scan_summary.sh": {
        "script": REPO_ROOT / "scripts" / "scan_summary.sh",
        "workflow": "codeql.yml",
        "act": re.compile(r"scan_summary\.sh"),
        # The other two sibling workflows must be wired too; a partial
        # wiring keeps the pending wording (the three-member rule the
        # scan-summary suite itself applies).
        "more_workflows": ("scorecard.yml", "stale.yml"),
        "pending": _reflow_safe(
            "holds the unwired state in both directions until it lands"
        ),
        "wired": _reflow_safe(
            "test_scan_summary_wiring_doc_drift.py holds the wired state"
        ),
    },
    "check_formula_currency.py": {
        "script": REPO_ROOT / "scripts" / "check_formula_currency.py",
        "workflow": "validate-formulae.yml",
        "act": re.compile(r"check_formula_currency\.py"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "until it lands, the by-hand form"
        ),
        "wired": _reflow_safe(
            "The wiring half is landed (PR #1140, issue #1139)"
        ),
    },
    "event-caller-failure-count.sh": {
        "script": REPO_ROOT / "scripts" / "patrol-modes" / "event-caller-failure-count.sh",
        "workflow": "alert-canary.yml",
        "act": re.compile(r"event-caller-failure-count"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "needs a workflows-capable"
        ),
        "wired": _reflow_safe(
            "The workflow half is landed (issue #1108's"
        ),
    },
    "stranded-check-count.sh": {
        "script": REPO_ROOT / "scripts" / "patrol-modes" / "stranded-check-count.sh",
        "workflow": "alert-canary.yml",
        "act": re.compile(r"stranded-check-count"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "The workflow half is parked for a workflows-capable lane"
        ),
        "wired": _reflow_safe(
            "The workflow half is landed"
        ),
    },
    "stuck-inprogress-count.sh": {
        "script": REPO_ROOT / "scripts" / "patrol-modes" / "stuck-inprogress-count.sh",
        "workflow": "alert-canary.yml",
        "act": re.compile(r"stuck-inprogress-count"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "The workflow half is parked for a workflows-capable lane"
        ),
        "wired": _reflow_safe(
            "The workflow half is landed"
        ),
    },
    "cancelled-failure-count.sh": {
        "script": REPO_ROOT / "scripts" / "patrol-modes" / "cancelled-failure-count.sh",
        "workflow": "alert-canary.yml",
        "act": re.compile(r"cancelled-failure-count"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "The workflow half is parked for a workflows-capable lane"
        ),
        "wired": _reflow_safe(
            "The workflow half is landed"
        ),
    },
    "push-dispatch-failure-count.sh": {
        "script": REPO_ROOT / "scripts" / "patrol-modes" / "push-dispatch-failure-count.sh",
        "workflow": "alert-canary.yml",
        "act": re.compile(r"push-dispatch-failure-count"),
        "more_workflows": (),
        "pending": _reflow_safe(
            "The workflow half is parked for a workflows-capable lane"
        ),
        "wired": _reflow_safe(
            "The workflow half is landed"
        ),
    },
}


class ScriptDocstringWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = {}
        for name, spec in SITES.items():
            workflow = WORKFLOWS_DIR / spec["workflow"]
            wired = (
                workflow.is_file()
                and _invoked(spec["workflow"], spec["act"])
                and all(
                    (WORKFLOWS_DIR / extra).is_file()
                    and _invoked(extra, spec["act"])
                    for extra in spec["more_workflows"]
                )
            )
            cls.sites[name] = {
                "text": spec["script"].read_text(encoding="utf-8"),
                "wired": wired,
            }

    def test_every_site_and_workflow_exists(self):
        # The detector itself: every named script and workflow must
        # exist, or the wiring read is a failed read, not an honest
        # state. A rename must update this file in the same PR.
        for name, spec in SITES.items():
            self.assertTrue(
                spec["script"].is_file(),
                f"{spec['script']} no longer exists; update"
                f" scripts/test_script_docstring_wiring_doc_drift.py"
                f" in the same PR",
            )
            self.assertTrue(
                (WORKFLOWS_DIR / spec["workflow"]).is_file(),
                f"{spec['workflow']} no longer exists under"
                f" .github/workflows/; update"
                f" scripts/test_script_docstring_wiring_doc_drift.py"
                f" in the same PR",
            )

    def test_site_header_matches_wiring_state(self):
        for name, state in self.sites.items():
            spec = SITES[name]
            with self.subTest(site=name):
                if state["wired"]:
                    self.assertNotRegex(
                        state["text"],
                        spec["pending"],
                        f"{spec['workflow']} invokes the script/mode"
                        f" but {name}'s header still carries the"
                        f" pre-wiring pending wording; rewrite the"
                        f" header to the wired statement in the same"
                        f" PR as the step",
                    )
                    self.assertRegex(
                        state["text"],
                        spec["wired"],
                        f"{spec['workflow']} invokes the script/mode"
                        f" but {name}'s header does not state the"
                        f" wired host; the header must say where the"
                        f" step now runs",
                    )
                else:
                    self.assertRegex(
                        state["text"],
                        spec["pending"],
                        f"the workflow half described by {name}'s"
                        f" header is unwired (no"
                        f" {spec['workflow']} step invokes it), so"
                        f" the header must keep its honest pending"
                        f" wording; either land the wiring step or"
                        f" keep the accurate state",
                    )


if __name__ == "__main__":
    unittest.main()
