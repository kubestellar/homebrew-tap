#!/usr/bin/env python3
r"""Drift tests pinning the rollback runbook's brew command forms to
the forms a current Homebrew actually accepts (issue #1218).

``runbooks/formula-rollback.md`` is the tap's responder-facing rollback
procedure, and its Option B ("Manually fix the URL and SHA256")
local-verification step taught the two brew commands no current
Homebrew runs: ``brew fetch --formula Formula/<name>.rb`` and
``brew install --formula Formula/<name>.rb``. Homebrew's ``Formulary``
has refused path arguments since its "Require explicit private package
source loading" change of 2026-11-09 (a ``.rb`` path prints ``Loading
formulae from paths or URLs is not supported; use a formula name.``
and loads nothing), so a responder following the runbook verbatim hit
a refusal from both commands mid-incident. The runbook landed
2026-09-02, when the path form still worked; the restriction
postdates it, and the step went silently stale - the exact
doc-truth shape the pointer and wording pins in this family hold
against.

This suite holds the fixed state, in both directions:

- while the step teaches verification, its commands must use the
  tap-qualified name form (``kubestellar/tap/<formula-name>``) that
  every other brew command in the same runbook already uses, and the
  step must carry the one-sentence note naming the 2026-11-09
  restriction so the next reader does not "fix" the commands back to
  the path form;
- the path-form commands must be gone from the verification step. A
  revert of the doc fix trips here while the script-side guard in
  ``scripts/test_verify_release_health.sh`` (case 7, the name-form
  contract) holds the executable half to the same form;
- the step must also name the local-tap registration
  (``brew tap kubestellar/tap "$(pwd)"``, the two-argument form that
  accepts any git transport) or the in-place alternative, because the
  tap-qualified name only resolves once the checkout is registered -
  a name-form command without its registration prerequisite is the
  same trap one directory shallower.

``git log --oneline Formula/<name>.rb`` and the file-editing lines in
Options A/B are git commands, not brew commands; only brew invocations
are pinned. The "User Self-Service Recovery" Option 1 ``brew install
<raw-githubusercontent URL>`` line is out of scope here: it is a user
facing recovery for a pinned historical shape, tracked separately.

Standard-library ``unittest`` only; ``validate-formulae.yml`` picks
the file up through ``scripts/unittest_summary.sh``'s ``test_*.py``
glob, so no wiring edit is needed for these assertions to run in CI.
Multi-line phrases are pinned as whitespace-flexible regexes (the
``\s+``-joined ``reflow_safe`` helper shared by the doc-drift suites,
``scripts/lib_wiring_doc_drift.py``) so a cosmetic re-wrap of the
runbook cannot fail a test while dropping or rewording the pinned
phrase still trips it.
"""

import unittest

from lib_wiring_doc_drift import reflow_safe

REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
RUNBOOK = REPO_ROOT / "runbooks" / "formula-rollback.md"


class FormulaRollbackBrewNameFormDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runbook_text = RUNBOOK.read_text(encoding="utf-8")

    def _option_b_step(self) -> str:
        """Slice Option B's local-verification step (item 4) from the
        runbook, from the Option B heading to Option B's end (the next
        ``---`` or the next ``##`` heading after it)."""
        text = self.runbook_text
        start = text.find("### Option B: Manually fix the URL and SHA256")
        self.assertNotEqual(
            start,
            -1,
            "runbooks/formula-rollback.md no longer carries the "
            "'### Option B: Manually fix the URL and SHA256' heading; if "
            "the rollback options were reorganized, update the Option B "
            "slices in "
            "scripts/test_formula_rollback_brew_name_form_doc_drift.py "
            "in the same PR",
        )
        # The step runs to the end of Option B: the numbered step 5
        # ("Commit, push, and open a PR") or the next section marker.
        end_marker = text.find("5. Commit, push, and open a PR.", start)
        if end_marker == -1:
            end_marker = text.find("## User Self-Service Recovery", start)
        self.assertNotEqual(
            end_marker,
            -1,
            "runbooks/formula-rollback.md's Option B no longer ends with "
            "the '5. Commit, push, and open a PR.' step; if the step list "
            "was renumbered, update the Option B slices in "
            "scripts/test_formula_rollback_brew_name_form_doc_drift.py "
            "in the same PR",
        )
        return text[start:end_marker]

    def test_step_state_is_decided_not_assumed(self):
        # The rename-trip every doc-drift suite carries: the Option B
        # heading and its step-4 subject must still exist under the
        # names this suite keys on, or the suite is silently passing
        # on a tree where its subject moved.
        self.assertIn(
            "4. Verify locally",
            self._option_b_step(),
            "runbooks/formula-rollback.md's Option B no longer carries the "
            "'4. Verify locally' step; if the local-verification step was "
            "reworded or renumbered, update the pins in "
            "scripts/test_formula_rollback_brew_name_form_doc_drift.py in "
            "the same PR",
        )

    def test_step_commands_use_the_tap_name_form(self):
        # The core of issue #1218's docs half: while Option B teaches
        # local verification, its brew commands must use the
        # tap-qualified name form that works on a current Homebrew,
        # the same form the runbook's other brew commands use.
        step = self._option_b_step()
        self.assertRegex(
            step,
            reflow_safe("brew fetch --formula kubestellar/tap/<formula-name>"),
            "runbooks/formula-rollback.md's Option B verify step does not "
            "teach 'brew fetch --formula kubestellar/tap/<formula-name>'; "
            "the tap-qualified name is the form Homebrew's Formulary "
            "accepts since it refused path arguments (2026-11-09), and "
            "the same form every other brew command in the runbook "
            "already uses (issue #1218)",
        )
        self.assertRegex(
            step,
            reflow_safe("brew install --formula kubestellar/tap/<formula-name>"),
            "runbooks/formula-rollback.md's Option B verify step does not "
            "teach 'brew install --formula kubestellar/tap/<formula-name>'; "
            "the tap-qualified name is the form Homebrew's Formulary "
            "accepts since it refused path arguments (2026-11-09), and "
            "the same form every other brew command in the runbook "
            "already uses (issue #1218)",
        )

    def test_step_no_longer_teaches_the_refused_path_form(self):
        # The other direction of the doc fix: the path-form commands
        # that Homebrew refuses must be gone from the verification
        # step. Before issue #1218's fix this suite's sibling
        # assertion failed on a runbook whose verify step taught
        # 'brew fetch --formula Formula/<formula-name>.rb'.
        step = self._option_b_step()
        self.assertNotRegex(
            step,
            reflow_safe("brew fetch --formula Formula/<formula-name>.rb"),
            "runbooks/formula-rollback.md's Option B verify step teaches "
            "'brew fetch --formula Formula/<formula-name>.rb', a path "
            "form Homebrew's Formulary has refused since its 'Require "
            "explicit private package source loading' change of "
            "2026-11-09 ('Loading formulae from paths or URLs is not "
            "supported; use a formula name.'); the commands must use "
            "the tap-qualified name form (issue #1218)",
        )
        self.assertNotRegex(
            step,
            reflow_safe("brew install --formula Formula/<formula-name>.rb"),
            "runbooks/formula-rollback.md's Option B verify step teaches "
            "'brew install --formula Formula/<formula-name>.rb', a path "
            "form Homebrew's Formulary has refused since its 'Require "
            "explicit private package source loading' change of "
            "2026-11-09 ('Loading formulae from paths or URLs is not "
            "supported; use a formula name.'); the commands must use "
            "the tap-qualified name form (issue #1218)",
        )

    def test_step_names_the_restriction(self):
        # The one-sentence note naming the 2026-11-09 restriction, so
        # the next reader does not "fix" the commands back to the path
        # form (the issue's explicit recommendation).
        step = self._option_b_step()
        self.assertRegex(
            step,
            reflow_safe('since its "Require explicit private package source loading" change'),
            "runbooks/formula-rollback.md's Option B verify step does not "
            "name the Homebrew 'Require explicit private package source "
            "loading' restriction that made the path form stop working; "
            "the note is what stops the next reader from reverting the "
            "commands to the refused path form (issue #1218)",
        )

    def test_step_names_the_registration_prerequisite(self):
        # The tap-qualified name only resolves once the checkout is
        # registered as the local tap; the step must say how (the
        # two-argument brew tap form, or the in-place alternative).
        step = self._option_b_step()
        self.assertRegex(
            step,
            reflow_safe('brew tap kubestellar/tap "$(pwd)"'),
            "runbooks/formula-rollback.md's Option B verify step teaches "
            "tap-qualified name commands without naming the "
            "'brew tap kubestellar/tap \"$(pwd)\"' registration that makes "
            "the name resolve; a name-form command with no registration "
            "prerequisite is the same trap one directory shallower "
            "(issue #1218)",
        )

    def test_shortcut_documents_the_script_registration(self):
        # The script half of the same fix: verify_release_health.sh now
        # registers the checkout as the local tap itself and fetches by
        # tap-qualified name (held by scripts/test_verify_release_health.sh
        # case 7). The runbook's Shortcut paragraph must say so, or a
        # reader who pre-registers the tap by hand (or wonders why the
        # script works untapped) reads the paragraph as stale.
        self.assertRegex(
            self.runbook_text,
            reflow_safe("registers the checkout it runs from as the local tap"),
            "runbooks/formula-rollback.md's Shortcut paragraph does not "
            "say verify_release_health.sh registers the checkout as the "
            "local tap itself; the script has done its own registration "
            "since issue #1218's fix, and the paragraph must match the "
            "script it points at",
        )


if __name__ == "__main__":
    unittest.main()
