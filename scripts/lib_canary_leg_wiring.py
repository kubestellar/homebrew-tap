#!/usr/bin/env python3
r"""Shared helpers for the per-leg-family canary-summary wiring suites.

``scripts/test_canary_summary_<family>_wiring_doc_drift.py`` (one per
leg family: ``stranded`` for STRANDED_CHECK_*, ``stuck_inprogress``
for STUCK_INPROGRESS_*) hold the summary step's env bindings and the
measuring step's mode invocation to each family's recorded wiring
state, the #25697 recorded-broken-state convention. The suites share
their plumbing - the same file paths, the same env-key set walk over
the summary step's body, the same executed-line mode-invocation test
(the comment-does-not-wire rule ``lib_wiring_doc_drift`` applies to
modes) - and the jscpd ratchet (baseline 0) rejects the byte-identical
copies the second member's landing would otherwise grow, the same
shape that produced this module's parent ``lib_wiring_doc_drift``
(the #884 class's shared-factory move) and the spec-table move
``test_alarm_pointer_stub_resolution_doc_drift`` made when its family
grew its third member.

This module follows the ``lib_`` prefix convention: ``unittest``'s
discovery (``-s scripts``, which puts ``scripts/`` on ``sys.path``)
never collects a non-``test_`` module, so the helpers live beside
their users with no ``sys.path`` manipulation in the suites.
"""

import re
import unittest
from pathlib import Path

from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

from lib_alert_canary_step import step_body

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"
SLO_DOC = slo_pages()

_SUMMARY_STEP_NAME = "- name: Emit canary CI-observability summary"


def summary_bindings(bind_re: re.Pattern[str], canary_text: str) -> set[str]:
    """The env keys ``bind_re`` finds in the summary step's body.

    The walk is the family's standard shape: slice the summary step
    out of the workflow, then collect every named group the family's
    ``_SUMMARY_BIND_RE`` matches in it. A partial binding (one leg
    bound while its siblings are not) surfaces as a short set, the
    half-wired record shape every family refuses.
    """
    summary_step = step_body(canary_text, _SUMMARY_STEP_NAME)
    found: set[str] = set()
    for match in bind_re.finditer(summary_step):
        found.add(match.group(1))
    return found


def step_invokes_mode(mode_re: re.Pattern[str], canary_text: str) -> bool:
    """Whether any executed line of the workflow invokes the mode.

    The comment-does-not-wire rule the wiring family carries: a
    comment naming the mode satisfies the naive regex but wires
    nothing, so only lines that are not YAML/bash comments count.
    """
    return any(
        mode_re.search(line)
        and not line.lstrip().startswith("#")
        for line in canary_text.splitlines()
    )


def record_side_regex(leg_names: str) -> re.Pattern[str]:
    r"""The docs' record-side-only wording, anchored to one family.

    ``leg_names`` is the family's leg list as the docs write it (the
    backtick-quoted env names), so a sibling family's near-identical
    pending clause cannot satisfy this pin (#892's rule). The phrase
    is a whitespace-flexible join (``reflow_safe`` style): a cosmetic
    re-wrap of a doc keeps matching while a rewording still trips.
    """
    words = f"The {leg_names} legs are record-side only".split()
    return re.compile(
        r"\s+".join(re.escape(word) for word in words),
        re.IGNORECASE,
    )


class CanaryLegWiringTestCase(unittest.TestCase):
    """The shared setUpClass for the per-family wiring suites.

    Each family's suite subclasses this and defines its own class
    attributes: ``STEP_NAME`` (the measuring step's ``- name:`` line),
    ``WIRED`` (the #25697 recorded-state constant) and the regexes it
    reads. The subclass keeps its own tests; only the file reads and
    the sliced step bodies are shared.
    """

    STEP_NAME: str = ""

    @classmethod
    def setUpClass(cls):
        cls.canary_text = ALERT_CANARY.read_text(encoding="utf-8")
        cls.slo_text = SLO_DOC.read_text(encoding="utf-8")
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")
        cls.summary_step = step_body(cls.canary_text, _SUMMARY_STEP_NAME)
        cls.family_step = step_body(cls.canary_text, cls.STEP_NAME)
