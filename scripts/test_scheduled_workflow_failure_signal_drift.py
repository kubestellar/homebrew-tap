#!/usr/bin/env python3
"""Drift gate: the failure-signal lists must derive from the workflow tree.

Implements the gate this repository accepted by ruling on
kubestellar/console-marketplace#1200 (the tap instance, issue #932):
"do it, as a warning-only gate first (one release), then enforce.
The workflow-without-test pattern has recurred; a ratchet with a grace
period is the low-risk form."

The failure-signal wiring for unattended workflows lives in three
hand-maintained places, none derived from the workflow tree and none
bound to the others by a derivation:

  1. ``scheduled-workflow-failure-issue.yml``'s
     ``on.workflow_run.workflows:`` watch list (9 names today);
  2. ``scripts/test_scheduled_workflow_failure_issue_invariants.py``'s
     hand-maintained ``EXPECTED_WATCHED_WORKFLOWS`` set plus the
     runbook's When-to-Use enumeration
     (``runbooks/scheduled-workflow-failure.md``);
  3. ``docs/slo.md``'s alert-watch paragraph, which names every watched
     workflow and carries the count claim "all nine watched workflows".

Four landed instances of the class (#441 the alert workflow watching a
hand-listed subset, #551 actionlint's weekly schedule unwatched, #620
the main-push arm narrowed to a 2-name subset, #926 the canary's red
runs unwatched until today's list entry) were each found by hand after
the gap had already shipped. This suite derives the scheduled set from
the tree so instance five fails CI instead. One PR-surface caveat
(#939): the suite runs only in ``validate-formulae.yml``'s unit-test
job, whose dorny ``detect-changes`` filter carries no
``.github/workflows/**`` entry, so a workflow-file-only PR (the
instance-five shape) skips that job and merges without seeing the
verdict; the gate reaches such a change only on the daily scheduled
run or the post-merge push. The shape is the
console-marketplace sibling's accepted Option A gate
(``tests/scheduled-workflow-failure-signal-drift.test.mjs``, #1252,
the mcp sibling's ``scheduled-workflow-doc-drift.test.sh`` before it),
ported to this repository's unittest discovery.

The PR-surface caveat itself is derived, not hard-coded: the
``covered`` verdict below reads BOTH surfaces that could make the
verdict fire on a workflow-file-only PR - the dorny filter
(validate-formulae.yml's ``detect-changes`` job) and an executed
``actionlint.yml`` step running this suite by name (the #939
recommendation, whose ``workflow-paths`` job always runs on
workflow-file PRs). The second surface is why the caveat is still
honest after a workflows-capable lane lands the step: the detector
flips with the wiring, so the wiring PR removes the caveat in the
same change instead of leaving a landed fix described as a gap
(the same both-directions rule the wiring-state doc-drift family
enforces).

The ``WARNING_ONLY`` constant is the owner-ruled grace period: while
true, a mismatch emits a ``::warning::`` annotation (written with
``os.write(2, ...)`` so it survives ``unittest discover --buffer``)
and the suite stays green; flipping it to ``false`` is the enforcement
step (one line, after one green release window). The grace period
ended 2026-12-10: the scheduled 07:48 UTC run and the 08:31 UTC
main-push run both carried the gate green, and the switch flipped. The derivation cases
themselves are written as hard checks gated on that constant, so the
enforcement flip changes no test bodies.

Standard-library ``unittest`` only; discovered by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``, whose daily scheduled run exercises this
file even on doc-only PRs the dorny path filter skips.
"""
from __future__ import annotations

import os
import re
import sys
import unittest
from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
MONITOR_WORKFLOW = WORKFLOWS_DIR / "scheduled-workflow-failure-issue.yml"
VALIDATE_FORMULAE = WORKFLOWS_DIR / "validate-formulae.yml"
ACTIONLINT_WORKFLOW = WORKFLOWS_DIR / "actionlint.yml"
# The suite's own file name: an actionlint.yml step running it needs no
# -p pattern (a direct `python3 scripts/test_...py` invocation counts
# too), so both spellings share one alternation.
_SUITE_FILE = "test_scheduled_workflow_failure_signal_drift"
# The wiring act on the actionlint.yml surface (#939): an executed
# line invoking unittest discovery with this suite's -p pattern, or
# the suite file itself. Both the shell and the direct-python
# spellings the recommendation specs are matched; a bare mention in a
# comment does not count (the non-comment filter below).
SUITE_INVOCATION_RE = re.compile(
    r"(?:-p\s+['\"]?" + re.escape(_SUITE_FILE) + r"|python3?\s+scripts/"
    + re.escape(_SUITE_FILE) + r"\b)"
)



INVARIANTS_SUITE = (
    REPO_ROOT / "scripts" / "test_scheduled_workflow_failure_issue_invariants.py"
)
SLO_DOC = slo_pages()

# The owner-ruled grace period (kubestellar/console-marketplace#1200)
# ended 2026-12-10: the scheduled 07:48 UTC run and the 08:31 UTC
# main-push run both carried the gate green, so the switch flipped to
# enforcing. WARNING_ONLY_SWITCH_RE below pins this to a boolean
# literal so a future grace period stays a one-line change.
WARNING_ONLY = False

# Digits to words, for the SLO paragraph's "all nine watched workflows"
# count claim. Counts outside the table fall back to digits only, which
# the assertion also accepts.
_COUNT_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve"
).split()


def _count_forms(count: int) -> list[str]:
    forms = [str(count)]
    if 0 <= count < len(_COUNT_WORDS):
        forms.append(_COUNT_WORDS[count])
    return forms


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _display_name(workflow_text: str) -> str | None:
    """The workflow's ``name:`` value, or ``None`` when it has none."""
    match = re.search(r"^name:\s*(.+)$", workflow_text, re.MULTILINE)
    if match is None:
        return None
    return match.group(1).strip().strip("\"'")


def scheduled_workflows() -> list[dict]:
    """Every workflow whose ``on:`` block carries a top-level ``schedule:``.

    The two-space anchor (``^  schedule:``) keeps job-level and
    step-level ``schedule:`` keys out; a workflow without a display
    name cannot be watched by name and is skipped (the monitor's list
    keys on names). Returned sorted by file name so failure messages
    are deterministic.
    """
    scheduled = []
    for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
        text = _read(path)
        name = _display_name(text)
        if name is None:
            continue
        if re.search(r"^  schedule:", text, re.MULTILINE):
            scheduled.append({"file": path.name, "name": name})
    return scheduled


def monitor_watch_list() -> list[str]:
    """The monitor's ``workflow_run.workflows:`` list, in file order."""
    text = _read(MONITOR_WORKFLOW)
    match = re.search(r"^\s*workflows:\s*\n((?:\s*-\s*.+\n)+)", text, re.MULTILINE)
    if match is None:
        raise AssertionError(
            "could not locate the `workflows:` list under `on.workflow_run:` "
            f"in {MONITOR_WORKFLOW.relative_to(REPO_ROOT)} - the drift gate "
            "cannot anchor"
        )
    names = []
    for line in match.group(1).splitlines():
        entry = re.match(r"^\s*-\s*[\"']([^\"']+)[\"']", line)
        if entry:
            names.append(entry.group(1))
    return names


def invariants_expected_set() -> set[str]:
    """The hand-maintained ``EXPECTED_WATCHED_WORKFLOWS`` set's contents."""
    text = _read(INVARIANTS_SUITE)
    match = re.search(
        r"EXPECTED_WATCHED_WORKFLOWS\s*=\s*\{.*?\}", text, re.DOTALL
    )
    if match is None:
        raise AssertionError(
            "could not locate EXPECTED_WATCHED_WORKFLOWS in "
            f"{INVARIANTS_SUITE.relative_to(REPO_ROOT)} - the drift gate "
            "cannot anchor"
        )
    return set(re.findall(r'"([^"]+)"', match.group(0)))


def _warn_or_fail(message: str) -> None:
    """Emit a mismatch: an annotation now, an exception when enforcing.

    Written with ``os.write(2, ...)`` because the CI invocation runs
    under ``unittest discover --buffer``, which swaps ``sys.stderr`` for
    a capture object on the green path; only the raw file descriptor
    reaches the run log and GitHub's annotation surface.
    """
    # The leading newline keeps the command at the start of a line:
    # under ``unittest discover -v`` the runner prints the test's
    # `test_x (...) ... ` prefix to stderr with no trailing newline
    # before the test body runs, so without it the command glues to
    # that half-written line and GitHub refuses to parse it as a
    # workflow command (annotations must begin a line).
    # The mode word follows the switch: the owner ruling on
    # kubestellar/console-marketplace#1200 opened warning-only, and the
    # flip to WARNING_ONLY = False (tap instance #932) made the suite
    # fail on drift; the annotation must describe whichever mode it is
    # in when it fires, never tell a failing run it is warning-only.
    mode_word = "warning-only" if WARNING_ONLY else "enforcing"
    line = (
        "\n::warning file=scripts/test_scheduled_workflow_failure_signal_drift.py::"
        "scheduled-workflow failure-signal drift gate ("
        + mode_word
        + " per kubestellar/console-marketplace#1200, tap instance #932): "
        + message.replace("\n", " ")
        + "\n"
    )
    os.write(2, line.encode("utf-8", errors="replace"))
    if not WARNING_ONLY:
        raise AssertionError(message)


def _enforce(check: bool, message: str) -> None:
    if check:
        return
    _warn_or_fail(message)


class ScheduledWorkflowFailureSignalDriftTests(unittest.TestCase):
    # ------------------------------------------------------------------
    # List 1: the monitor's watch list vs the derived scheduled set
    # ------------------------------------------------------------------
    def test_every_scheduled_workflow_is_watched(self):
        watched = monitor_watch_list()
        missing = [
            w["name"]
            for w in scheduled_workflows()
            if w["name"] not in watched
        ]
        _enforce(
            not missing,
            "scheduled workflow(s) missing from "
            "scheduled-workflow-failure-issue.yml's watch list: "
            f"{', '.join(missing)} (scheduled: "
            f"{', '.join(w['name'] for w in scheduled_workflows())}; "
            f"watched: {', '.join(watched)}) - a scheduled workflow that "
            "fails unwatched files no issue, the pre-#441 blindness "
            "(instance of the #932 class; add the display name to the "
            "workflow_run trigger and the lockstep edits its invariants "
            "suite pins)",
        )

    def test_watch_list_names_only_real_workflows(self):
        real_names = set()
        for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
            name = _display_name(_read(path))
            if name is not None:
                real_names.add(name)
        dead = [n for n in monitor_watch_list() if n not in real_names]
        _enforce(
            not dead,
            "the watch list names workflow(s) that no longer exist: "
            f"{', '.join(dead)} - a renamed or deleted workflow leaves a "
            "dead watch arm (instance of the #932 class)",
        )

    # ------------------------------------------------------------------
    # List 2: the invariants suite's hand-maintained set vs the tree
    # ------------------------------------------------------------------
    def test_invariants_expected_set_matches_watch_list(self):
        expected = invariants_expected_set()
        watched = set(monitor_watch_list())
        _enforce(
            expected == watched,
            "test_scheduled_workflow_failure_issue_invariants.py's "
            "EXPECTED_WATCHED_WORKFLOWS drifted from the watch list: "
            f"only in the set: {sorted(expected - watched)}; only on the "
            f"list: {sorted(watched - expected)} - the suite pins the "
            "list to a hand-maintained copy, so the two can drift "
            "together while every gate stays green (instance of the "
            "#932 class)",
        )

    def test_invariants_expected_set_matches_derived_scheduled_set(self):
        expected = invariants_expected_set()
        derived = {w["name"] for w in scheduled_workflows()}
        _enforce(
            expected == derived,
            "EXPECTED_WATCHED_WORKFLOWS drifted from the workflow tree's "
            f"scheduled set: only in the set: {sorted(expected - derived)}; "
            f"scheduled but unwatched: {sorted(derived - expected)} - a "
            "new scheduled workflow landed without its watch-list edit "
            "(instance five of the #932 class)",
        )

    # ------------------------------------------------------------------
    # List 3: the SLO paragraph and the runbook enumeration
    # ------------------------------------------------------------------
    def test_slo_alert_watch_paragraph_names_every_watched_workflow(self):
        # Scoped to the alert-watch paragraph (the one opening "that
        # closes most of the alert gaps described below - it watches"),
        # not any mention anywhere in the doc: a watched name dropped
        # from the coverage paragraph while surviving in an SLI row is
        # exactly the drift this case exists to catch.
        slo = _read(SLO_DOC)
        anchor = slo.find("it watches")
        # 3000 chars covers the paragraph's full re-wrapped name list
        # ("it watches `CodeQL\nAnalysis`, ...") and the reasoning that
        # follows it; the count claim sits in the same paragraph.
        paragraph = slo[anchor : anchor + 3000] if anchor != -1 else ""
        # The paragraph's names re-wrap across lines, so collapse
        # whitespace before matching (``CodeQL\nAnalysis``).
        collapsed = re.sub(r"\s+", " ", paragraph)
        missing = [n for n in monitor_watch_list() if n not in collapsed]
        _enforce(
            not missing,
            "docs/slo.md's alert-watch paragraph does not name watched "
            f"workflow(s): {', '.join(missing)} - that paragraph is the "
            "SLO record of what the alert covers (instance of the #932 "
            "class)",
        )

    def test_slo_count_claim_matches_tree(self):
        slo = _read(SLO_DOC)
        count = len(scheduled_workflows())
        forms = _count_forms(count)
        # ``\s+`` between the words: the claim re-wraps across lines
        # ("all\nnine watched workflows" today), and a cosmetic re-flow
        # must not fail the pin (the same rule ``reflow_safe`` in
        # ``lib_wiring_doc_drift`` established for the doc-drift pins).
        patterns = [
            rf"all\s+{re.escape(form)}\s+watched\s+workflows" for form in forms
        ]
        _enforce(
            any(re.search(p, slo) for p in patterns),
            f"docs/slo.md's alert-watch paragraph must carry the count "
            f"claim matching the tree's {count} scheduled workflows "
            f"(accepted forms: {' or '.join(repr(p) for p in patterns)}) - "
            "the count claim and the tree disagree (instance of the #932 "
            "class)",
        )

    def test_runbook_when_to_use_enumerates_scheduled_set(self):
        # The enumeration is the two trigger bullets' backticked name
        # list (the scheduled/dispatch bullet "A scheduled (`cron`) or
        # manually (`workflow_dispatch`) triggered run of `...` fails,
        # or" plus the main-push bullet "`Homebrew CI` or `Validate
        # Formulae` fails on `main`."), not any prose mention later in
        # the section: a name dropped from a bullet while surviving in
        # a monitoring paragraph is exactly the drift this case exists
        # to catch.
        runbook = _read(RUNBOOK)
        section = runbook.split("## When to Use This Runbook", 1)
        when_to_use = (
            section[1].split("\n## ", 1)[0] if len(section) == 2 else ""
        )
        bullets = re.search(
            r"A scheduled \(`cron`\) or manually \(`workflow_dispatch`\) "
            r"triggered run of.*?fails on `main`\.",
            when_to_use,
            re.DOTALL,
        )
        if bullets is None:
            _enforce(
                False,
                "the runbook's When-to-Use trigger bullets could not be "
                "located - the enumeration a responder starts from is "
                "gone or reworded beyond the drift gate's anchor "
                "(instance of the #932 class)",
            )
            return
        enumerated = set(re.findall(r"`([^`]+)`", bullets.group(0)))
        missing = [
            w["name"]
            for w in scheduled_workflows()
            if w["name"] not in enumerated
        ]
        _enforce(
            not missing,
            "the runbook's When-to-Use trigger bullets never enumerate "
            f"scheduled workflow(s): {', '.join(missing)} - that "
            "enumeration is where an on-call responder starts (instance "
            "of the #932 class)",
        )

    # ------------------------------------------------------------------
    # The gate's own PR surface: where it runs must stay honestly
    # documented (the #939 finding, both directions)
    # ------------------------------------------------------------------
    def _dorny_covers_workflows(self) -> bool:
        """True when validate-formulae.yml's dorny filter matches a
        workflow-file-only diff.

        The caveat both docs carry (#939) is true exactly while this
        reads False, so the same derivation decides the docs' wording
        the way the wiring-state family derives its state: the
        detection is on what the filter actually lists, not on step
        names, so a widening edit that adds ``.github/workflows/**``
        (or the whole ``detect-changes`` job disappearing) flips this
        honestly.
        """
        text = _read(VALIDATE_FORMULAE)
        # The dorny block is the `filters: |` literal on the
        # detect-changes job; the push.paths list may legitimately
        # stay narrower (#790's accepted push-side bound), so only the
        # PR-side filter decides the caveat.
        if "dorny/paths-filter" not in text:
            return True  # no PR-side filter: every PR runs the job
        filters = text.split("filters: |", 1)
        if len(filters) == 1:
            raise AssertionError(
                "could not locate the dorny `filters: |` block in "
                f"{VALIDATE_FORMULAE.relative_to(REPO_ROOT)} - the "
                "PR-surface pin cannot anchor"
            )
        entries = re.findall(r"-\s*'([^']+)'", filters[1])
        workflow_entries = [
            e
            for e in entries
            if e.startswith(".github/workflows/")
        ]
        # An entry covers workflow-only diffs when it is the
        # catch-all glob; a single named file only covers itself
        # (which the suite's own PR already is, not the class).
        return any(e.endswith("/**") for e in workflow_entries)

    def _actionlint_runs_this_suite(
        self, workflow_text: str | None = None
    ) -> bool:
        """True when an executed ``actionlint.yml`` step runs this suite.

        The #939 recommendation is to run the two scheduled-workflow
        suites from ``actionlint.yml``'s ``workflow-paths`` job - the
        job that always runs on workflow-file PRs - so a workflow-only
        diff sees the verdict at PR time. The wiring act is a
        non-comment line invoking ``unittest discover`` (or a plain
        ``python3 -m unittest``) with this suite's ``-p`` pattern or
        its file name: the repo's wrappers delegate to the same
        discovery, so any spelling that executes the suite on that
        job counts, while a comment mentioning the step does not (the
        same comment-does-not-wire rule the wiring-state family's
        ``invocation_lines`` applies to modes).

        ``workflow_text`` overrides the file read (used by the
        flip-path tests below, which pass a synthetic wiring shape
        instead of mutating the repository tree, the same
        temp-content convention ``test_check_workflow_paths.py``'s
        RepoTests hold).
        """
        if workflow_text is None:
            if not ACTIONLINT_WORKFLOW.is_file():
                return False
            workflow_text = _read(ACTIONLINT_WORKFLOW)
        return any(
            SUITE_INVOCATION_RE.search(line)
            for line in workflow_text.splitlines()
            if not line.lstrip().startswith("#")
        )

    def _pr_verdict_reaches_workflow_only_prs(self) -> bool:
        """True when either PR-side surface runs this suite.

        Surface one is validate-formulae.yml's dorny filter widened to
        ``.github/workflows/**``; surface two is the ``actionlint.yml``
        step the #939 recommendation names. The caveat both docs carry
        is true exactly while this reads False, so the wording follows
        whichever surface lands first - and the day one does, the same
        derivation makes the wiring PR remove the caveat instead of
        leaving a landed fix described as a gap.
        """
        return self._dorny_covers_workflows() or self._actionlint_runs_this_suite()

    def test_pr_surface_caveat_matches_dorny_state(self):
        # #939: the gate runs only in validate-formulae.yml's unit-test
        # job, which the dorny detect-changes filter gates on PRs. While
        # that filter carries no .github/workflows/** entry, a
        # workflow-file-only PR (the instance-five shape) skips the job
        # and merges without seeing the verdict (a warning under
        # WARNING_ONLY = True, a failure under False) - so both docs
        # must say so instead of promising the verdict fires "in its
        # own PR".
        # Once the filter (or an actionlint.yml step) covers
        # workflow-only diffs, the caveat must come out: a landed fix
        # described as a gap is the same drift, mirrored. The covered
        # verdict reads both surfaces, so the wiring PR is what flips
        # this pin, never a doc edit alone.
        covered = self._pr_verdict_reaches_workflow_only_prs()
        slo = _read(SLO_DOC)
        runbook = _read(RUNBOOK)
        # The caveat's anchor in both docs: the #939 reference next to
        # the dorny filter's omission (whitespace-flexible so a re-flow
        # of either doc cannot fail the pin, the reflow_safe rule).
        caveat_re = re.compile(
            r"dorny\s+`detect-changes`\s+filter\s*(?:,\s*which\s+)?"
            r"carries\s+no\s+`.github/workflows/\*\*`\s+entry"
        )
        for doc_name, doc_text in (("docs/slo.md", slo), (RUNBOOK.name, runbook)):
            has_caveat = bool(caveat_re.search(doc_text))
            self.assertEqual(
                has_caveat,
                not covered,
                f"{doc_name}'s failure-signal drift-gate record must "
                + (
                    "carry the #939 PR-surface caveat while neither "
                    "PR-side surface runs the suite (the dorny filter "
                    "omits .github/workflows/** and no actionlint.yml "
                    "step invokes this suite; a workflow-only PR skips "
                    "the unit-test job, so the gate's verdict cannot "
                    "fire on that PR)"
                    if not covered
                    else "drop the #939 PR-surface caveat once a "
                    "PR-side surface runs the suite (the dorny filter "
                    "covers .github/workflows/**, or an actionlint.yml "
                    "step invokes this suite; the described gap no "
                    "longer exists)"
                ),
            )

    def test_actionlint_step_flips_the_pr_surface_verdict(self):
        # Red-first pin for the #939 second surface: with the
        # recommended step's text (the exact wiring the issue specs
        # for the workflow-paths job), the detector must read True
        # even though the dorny filter is untouched - so the day a
        # workflows-capable lane lands the step, this suite (running
        # in that very step) demands the caveat's removal from both
        # docs instead of silently keeping a landed fix described as
        # a gap. Without the _actionlint_runs_this_suite arm, the
        # detector reads False here and this test fails.
        wiring_step = (
            "jobs:\n  workflow-paths:\n    steps:\n"
            "      - name: Check the failure-signal lists against the workflow tree\n"
            "        run: |\n"
            "          python3 -m unittest discover -v --buffer \\\n"
            "            -s scripts -p 'test_scheduled_workflow_failure_signal_drift.py'\n"
        )
        self.assertTrue(
            self._actionlint_runs_this_suite(wiring_step),
            "an actionlint.yml step running this suite by -p pattern "
            "must flip the PR-surface verdict to covered (the #939 "
            "recommendation's wiring act)",
        )
        # The same wiring must decide the combined verdict through the
        # OR: the actionlint surface covers workflow-only PRs even
        # while the dorny filter omits .github/workflows/** (the real
        # tree's dorny state, which this test does not mutate).
        self.assertTrue(
            self._dorny_covers_workflows()
            or self._actionlint_runs_this_suite(wiring_step),
            "the covered verdict must read both surfaces: the actionlint "
            "step alone covers workflow-only PRs even while the dorny "
            "filter omits .github/workflows/**",
        )

    def test_actionlint_step_direct_invocation_flips_the_verdict(self):
        # The second spelling the #939 recommendation allows: a direct
        # `python3 scripts/test_...py` run (no -p pattern). The repo's
        # CI wraps discovery, but a maintainer may paste the direct
        # form; both spellings are the wiring act.
        wiring_step = (
            "jobs:\n  workflow-paths:\n    steps:\n"
            "      - run: python3 scripts/"
            + _SUITE_FILE
            + ".py\n"
        )
        self.assertTrue(
            self._actionlint_runs_this_suite(wiring_step),
            "a direct python3 scripts/test_...py invocation in "
            "actionlint.yml must flip the PR-surface verdict (the "
            "second spelling of the #939 wiring act)",
        )

    def test_actionlint_comment_only_mention_does_not_flip(self):
        # The comment-does-not-wire rule (the same one
        # lib_wiring_doc_drift.invocation_lines applies to modes): a
        # TODO comment naming the step is not a wiring act, so the
        # detector must stay False on a comment-only text. This is the
        # guard against the regex being satisfied by the comment this
        # repo's own docs carry while the step is pending.
        comment_only = (
            "jobs:\n  workflow-paths:\n    steps:\n"
            "      # TODO #939: run python3 -m unittest discover -s scripts\n"
            "      # -p 'test_scheduled_workflow_failure_signal_drift.py' one day.\n"
            "      - run: python3 scripts/check_workflow_paths.py\n"
        )
        self.assertFalse(
            self._actionlint_runs_this_suite(comment_only),
            "a comment-only mention of the suite in actionlint.yml "
            "must not flip the PR-surface verdict; only an executed "
            "line wires the #939 step",
        )

    def test_real_actionlint_today_carries_no_wiring_step(self):
        # The repository-tree read on current main: actionlint.yml
        # runs five Python gates but not this suite, so the detector
        # must read False there (the state both docs' caveat
        # describes). The day the wiring lands this test flips to
        # True and is updated in the same PR - it is the guard
        # against the wiring landing in a renamed job with the suite
        # still unwired, or vice versa.
        self.assertFalse(
            self._actionlint_runs_this_suite(),
            "actionlint.yml appears to run this suite while both docs "
            "still carry the #939 caveat - if the wiring landed, drop "
            "the caveat from both docs in the same PR; if not, the "
            "detector matched a line it should not (a comment or an "
            "unrelated mention): check SUITE_INVOCATION_RE",
        )

    # ------------------------------------------------------------------
    # The gate itself: the grace-period switch stays honest
    # ------------------------------------------------------------------
    def test_warning_only_switch_is_a_pinned_boolean(self):
        # The owner ruling on console-marketplace#1200: warning-only for
        # one release, then enforce. This pin keeps the switch present
        # and boolean so the enforcement step is a one-line change with
        # no test-body edits, and the grace period cannot silently
        # become a truthy non-boolean or disappear.
        own_source = _read(Path(__file__))
        self.assertIsNotNone(
            re.search(r"^WARNING_ONLY = (True|False)$", own_source, re.MULTILINE),
            "the WARNING_ONLY grace-period switch must stay a pinned "
            "boolean literal (owner ruling on console-marketplace#1200: "
            "warning-only first, then enforce)",
        )

    def test_annotation_mode_word_matches_the_switch(self):
        # The enforcement flip (#932) made the annotation self-describe
        # the mode it fires in: "enforcing" under WARNING_ONLY = False,
        # "warning-only" under True. Before this, a failing run's
        # annotation told the triager the gate was warning-only at the
        # exact moment it failed them (the reviewer's nit on the flip
        # PR). This pin reads only the _warn_or_fail function's own
        # body (sliced from this file's source, so this test's needles
        # cannot match themselves) and requires the mode word to be
        # derived from the switch with the canonical ternary, so a flip
        # of WARNING_ONLY changes the annotation's word with it.
        own_source = _read(Path(__file__))
        start = own_source.find("def _warn_or_fail(")
        end = own_source.find("\ndef ", start + 1)
        self.assertNotEqual(
            start,
            -1,
            "the drift gate's _warn_or_fail function must exist so its "
            "annotation mode word can be pinned",
        )
        gate_body = own_source[start : end if end != -1 else len(own_source)]
        self.assertIn(
            'mode_word = "warning-only" if WARNING_ONLY else "enforcing"',
            gate_body,
            "the annotation's mode word must be derived from "
            "WARNING_ONLY with this canonical ternary (a failing run "
            "must never be told the gate is warning-only while it "
            "enforces)",
        )
        self.assertNotIn(
            "warning-only per ",
            gate_body,
            "the annotation must not carry a hard-coded mode word",
        )
        self.assertNotIn(
            "enforcing per ",
            gate_body,
            "the annotation must not carry a hard-coded mode word",
        )


if __name__ == "__main__":
    unittest.main()
