#!/usr/bin/env python3
r"""Shared helpers for the actionlint-gate doc-drift suites.

Four regression gates run as sibling steps in ``actionlint.yml``'s
``workflow-paths`` job (the ``path filters cover invoked files``
check): the path-filter gate, the job-timeout gate, the action-pin
gate, the push-concurrency gate and the PR-filter-parity gate. Each is
described by the same two operations documents - ``docs/slo.md``'s
Workflow-lint health bullet names the gate script, its test module,
the job that runs it and its failure banner, and
``runbooks/scheduled-workflow-failure.md``'s Immediate Triage names the
same banner, job and script so a maintainer triaging the red check
knows what to do without reading the gate script's source.

The suites that pin those two documents to the gate's actual wiring
are:

- ``scripts/test_check_workflow_timeouts_doc_drift.py`` (job-timeout,
  #807 script / #812 wiring; extracted here with
  ``test_check_workflow_action_pins_doc_drift.py`` in the same change)
- ``scripts/test_check_workflow_action_pins_doc_drift.py`` (action-pin,
  #842)
- ``scripts/test_check_workflow_concurrency_doc_drift.py``
  (push-concurrency, #870 script / 366ac8d5 wiring)

The suites grew near-identical copies of the assertions, which the
jscpd ratchet (baseline 0) rejects on merge. This module is the single
home for the shared body, following the ``lib_wiring_doc_drift``
pattern (itself the ``lib_emit_summary`` pattern): a sibling module
under ``scripts/`` that the suites import directly, because
``unittest_summary.sh`` discovers them with ``-s scripts``, which puts
``scripts/`` itself on ``sys.path``. Importing a ``lib_`` module (not
a ``test_`` module) keeps it out of test discovery while keeping every
user in the same directory.

What the shared body pins, per gate (the suite passes its gate's
script path, test path, job name, banner and an optional extra
runbook-remedy needle list):

1. the gate script and its test module still exist;
2. ``actionlint.yml`` still runs ``python3 <gate script>`` (the wiring
   is a single ``run:`` line whose removal would leave both documents
   misstating CI behaviour);
3. the gate script still prints the banner the docs name (the runbook
   triage entry is keyed on it);
4. ``docs/slo.md`` still mentions the script path, test path, job
   name and banner;
5. the runbook still names the banner, job name and script path in its
   triage entry;
6. the runbook still teaches the gate's remedy (the extra needles), so
   a maintainer triaging the banner knows what change clears the gate.

A gate whose banner is assembled from a name constant plus a ``":
FAIL"`` suffix rather than one string literal (the action-pin gate)
passes its own banner needle list in place of the single literal; see
``assert_gate_banner``.
"""

from pathlib import Path

# The split runbook (issue #1047): one page per section, read as one
# document so every needle keeps matching wherever a section lives now.
from lib_runbook_pages import runbook_pages

# The split SLO document (issue #1256): the same one-document view for
# docs/slo.md's pages.
from lib_slo_pages import slo_pages

RUNBOOK = runbook_pages()
REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DOC = slo_pages()
ACTIONLINT_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "actionlint.yml"


def read_gate_docs() -> dict[str, str]:
    """Read the three documents every gate doc-drift suite asserts on.

    Returns a dict with keys ``workflow_text`` (actionlint.yml, the
    wiring source), ``slo_text`` and ``runbook_text``, read once per
    suite so the existence checks and the needle checks share one
    consistent view of the repository.
    """
    return {
        "workflow_text": ACTIONLINT_WORKFLOW.read_text(encoding="utf-8"),
        "slo_text": SLO_DOC.read_text(encoding="utf-8"),
        "runbook_text": RUNBOOK.read_text(encoding="utf-8"),
    }


def gate_doc_paths(gate_script_path: str, gate_test_path: str) -> list[Path]:
    """Return the absolute paths the existence check asserts on.

    The suite passes its gate's ``scripts/<name>.py`` and
    ``scripts/test_<name>.py`` relative paths; this converts them to
    the absolute paths under the repository root the ``is_file``
    checks need, in the same order (script first, test second).
    """
    return [REPO_ROOT / p for p in (gate_script_path, gate_test_path)]


def assert_gate_script_and_test_exist(
    case, gate_script_path: str, gate_test_path: str
) -> None:
    """Assert both files a gate's docs describe still exist."""
    for path in gate_doc_paths(gate_script_path, gate_test_path):
        with case.subTest(path=path.name):
            case.assertTrue(
                path.is_file(),
                f"{path.name} does not exist: the {gate_script_path} "
                "entries in docs/slo.md and the failure runbook "
                "describe a gate that is gone; update them together "
                "in the same PR",
            )


def assert_gate_still_runs_in_the_workflow_paths_job(
    case, docs: dict[str, str], gate_script_path: str
) -> None:
    """Assert ``actionlint.yml`` still runs the gate script.

    The docs name the ``workflow-paths`` job as the gate's home. The
    wiring is one ``run:`` step inside that job; its removal would
    leave both documents misstating CI behaviour.
    """
    case.assertIn(
        f"run: python3 {gate_script_path}",
        docs["workflow_text"],
        f"actionlint.yml no longer runs {gate_script_path}: the "
        "docs/slo.md bullet and the runbook's triage entry describe "
        "wiring that is not there; update the docs and this test in "
        "the same PR",
    )


def assert_gate_banner_text_is_unchanged(
    case, gate_script: Path, banner_needles: tuple[str, ...]
) -> None:
    """Assert the gate script still prints the banner the docs name.

    Both documents name the exact banner the gate prints on failure;
    the runbook's triage entry is keyed on it. A gate that assembles
    the banner from a name constant plus a ``": FAIL"`` literal (the
    action-pin gate) passes both halves as ``banner_needles``; a gate
    that prints one string literal passes the banner alone.
    """
    gate_text = gate_script.read_text(encoding="utf-8")
    for needle in banner_needles:
        with case.subTest(needle=needle):
            case.assertIn(
                needle,
                gate_text,
                "the gate no longer prints the banner the docs name: "
                f"keep {gate_script.as_posix().replace(str(REPO_ROOT) + '/', '')}"
                ", docs/slo.md and the runbook's triage entry in sync "
                "in the same PR",
            )


def assert_slo_doc_mentions_the_gate(
    case,
    docs: dict[str, str],
    needles: tuple[str, ...],
) -> None:
    """Assert ``docs/slo.md`` still carries the gate's bullet needles."""
    for needle in needles:
        with case.subTest(needle=needle):
            case.assertIn(
                needle,
                docs["slo_text"],
                f"docs/slo.md no longer mentions {needle!r}: its "
                "workflow-lint bullet would misstate the gate's signal "
                "surface",
            )


def assert_runbook_triage_entry_names_the_gate(
    case,
    docs: dict[str, str],
    needles: tuple[str, ...],
) -> None:
    """Assert the runbook's triage entry still names the gate."""
    for needle in needles:
        with case.subTest(needle=needle):
            case.assertIn(
                needle,
                docs["runbook_text"],
                f"the failure runbook no longer mentions {needle!r} "
                "in its gate triage entry: a maintainer triaging this "
                "failure would have to read the gate script's source",
            )


def assert_runbook_triage_entry_teaches_the_remedy(
    case,
    docs: dict[str, str],
    remedy_needles: tuple[str, ...],
) -> None:
    """Assert the triage entry still teaches the gate's remedy.

    The entry must keep teaching the remedy, not just naming the
    banner, so a maintainer triaging the failure knows what change
    clears the gate. Each gate passes the remedy phrases its entry is
    expected to carry (the concurrency gate's ``cancel-in-progress:
    true`` and its ``pull_request`` scope note, the action-pin gate's
    re-pin-to-the-same-SHA wording).
    """
    for needle in remedy_needles:
        with case.subTest(needle=needle):
            case.assertIn(
                needle,
                docs["runbook_text"],
                "the failure runbook's gate triage entry no longer "
                f"teaches the remedy ({needle!r} missing): a "
                "maintainer triaging the banner would not know what "
                "change clears the gate",
            )


def make_gate_doc_drift_tests(
    *,
    gate_label: str,
    gate_script_path: str,
    gate_test_path: str,
    gate_job_name: str,
    gate_banner: str,
    banner_needles: tuple[str, ...],
    remedy_needles: tuple[str, ...] = (),
    run_remedy_check: bool = True,
) -> type:
    """Build the doc-drift ``TestCase`` for one actionlint gate.

    Each gate suite module (``test_check_workflow_<gate>_doc_drift``)
    calls this factory with its gate's constants and gets back the
    complete ``TestCase`` class the module then assigns to a module
    attribute for unittest discovery. The six (or five, without the
    remedy check) tests pin the two operations documents to the gate's
    actual wiring; the assertion bodies are the module-level
    ``assert_*`` helpers above, so the suites themselves are
    per-gate constants only - the shape that keeps the jscpd ratchet
    (baseline 0) green while each gate keeps an independently named,
    independently runnable suite (the same per-entry independence the
    wiring suites' #891 anchoring preserves).

    ``gate_label`` names the gate in failure messages ("the
    push-concurrency-gate entries ..."), ``banner_needles`` carries the
    needle(s) the gate script must print (one literal banner, or a
    name-constant half plus an f-string half for gates that assemble
    the banner), and ``remedy_needles`` carries the phrases the
    runbook's triage entry must keep teaching; pass
    ``run_remedy_check=False`` for a gate whose entry teaches the
    remedy inline with the banner paragraph (no separate remedy pin).
    """
    import unittest

    gate_script = REPO_ROOT / gate_script_path
    class_name = f"{gate_label}DocDriftTests"

    class _GateDocDriftTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.docs = read_gate_docs()

        def test_gate_script_and_test_exist(self):
            assert_gate_script_and_test_exist(self, gate_script_path, gate_test_path)

        def test_gate_still_runs_in_the_workflow_paths_job(self):
            assert_gate_still_runs_in_the_workflow_paths_job(
                self, self.docs, gate_script_path
            )

        def test_gate_banner_text_is_unchanged(self):
            assert_gate_banner_text_is_unchanged(self, gate_script, banner_needles)

        def test_slo_doc_mentions_the_gate(self):
            assert_slo_doc_mentions_the_gate(
                self,
                self.docs,
                (gate_script_path, gate_test_path, gate_job_name, gate_banner),
            )

        def test_runbook_triage_entry_names_the_gate(self):
            assert_runbook_triage_entry_names_the_gate(
                self, self.docs, (gate_banner, gate_job_name, gate_script_path)
            )

        if run_remedy_check:

            def test_runbook_triage_entry_teaches_the_remedy(self):
                assert_runbook_triage_entry_teaches_the_remedy(
                    self, self.docs, remedy_needles
                )

    _GateDocDriftTests.__name__ = class_name
    _GateDocDriftTests.__qualname__ = class_name
    # unittest spells each test's textual id through the class's
    # __module__, which for a class defined here reads
    # ``lib_gate_doc_drift`` even though discovery loaded it through
    # the importing suite module. The suite module resets this to its
    # own name right after the assignment (``__module__ = __name__``),
    # the one-line idiom the timeout suite (the family's first member,
    # still hand-written) gets for free by defining its class inline;
    # a factory cannot know its caller's module name, so the caller
    # supplies it. The factory also cannot set it to a constant: two
    # suites built by one process would disagree with their files.
    return _GateDocDriftTests
