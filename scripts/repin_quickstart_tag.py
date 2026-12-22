#!/usr/bin/env python3
r"""Repair: repin the README quick-start tag to the one kc-agent.rb serves.

Issue kubestellar/homebrew-tap#1179: every console stable release makes
goreleaserbot push a formula bump to ``main`` while ``README.md``'s
quick-start keeps naming the previous tag, so
``scripts/test_readme_quickstart_pin_invariants.py``'s
``test_console_quickstart_tag_matches_kc_agent_formula_tag`` reddens
``Validate Formulae``'s ``unit tests + drift check`` on ``main``. Four
cycles of the class have now run (#819, #834 on the postmortem's
record, #1001, #1150/#1151); detection is solved - the drift test is
the guard that makes the hand-edit mandatory, per the nightly-clobber
postmortem's own action-item wording - but the repair itself was
always a hand edit of the two
``raw.githubusercontent.com/kubestellar/console/<tag>/start.sh``
lines, so every cycle cost a red-main window, an auto-filed
``Workflow failure: Validate Formulae`` issue and a diagnosis pass
before the mechanical two-line edit happened.

This script is the missing repair half, the
``check_formula_currency.py`` (#1128) shape: a hand-runnable,
one-command repin a responder runs from the runbook row the same PR
adds. It reads the tag ``Formula/kc-agent.rb`` serves (the
``/releases/download/<tag>/`` segment of its per-arch URLs, the same
extraction contract the drift test's ``_kc_agent_release_tag`` helper
carries), rewrites every
``raw.githubusercontent.com/kubestellar/console/<old>/start.sh`` pin
in ``README.md`` to that tag, and refuses on any shape it does not
fully recognize so a partial or malformed edit can never land
silently (a formula whose per-arch tags disagree, a README whose
console pins already match, a README with no console pins at all: each
is a distinct verdict, never a best-effort rewrite).

Modes:

- default: perform the repin (write ``README.md`` in place).
- ``--check``: report drift without writing (exit 1 while the README
  pin disagrees with the formula, exit 0 while it matches) - the same
  verdict ``scripts/test_readme_quickstart_pin_invariants.py`` owns,
  kept here as the between-schedules backstop the way
  ``check_formula_currency.py``'s by-hand form carries its wired
  half's contract.

Output: one bounded ``REPIN_SUMMARY:`` record line via
``scripts/lib_emit_summary.py``'s ``emit_ci_summary`` (the Python
owner of the shared ``'<PREFIX>: {json}'`` wire contract), flat fields
only. Exit polarity: ``ok`` and ``current`` exit 0, ``drift`` exits 1
(the repair is wanted), and any refusal (``no_pins``, ``parse_error``)
exits 1 naming the refused shape - a repair tool must never exit 0 on
an edit it did not make.

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite
(``scripts/test_repin_quickstart_tag.py``).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Bare sibling imports, the coverage_gate.py convention for a
# workflow-invoked script: unittest discovery and the by-hand
# ``python3 scripts/repin_quickstart_tag.py`` form both resolve them
# (discovery inserts scripts/ on sys.path; a directly-run script puts
# its own directory at sys.path[0]).
from lib_emit_summary import emit_ci_summary

# The record's marker (the '<PREFIX>:' every *_SUMMARY line carries).
SUMMARY_MARKER = "REPIN_SUMMARY"

# The release tag the formula serves, taken from the
# /releases/download/<tag>/ segment of its per-arch URLs (not the
# ``version "..."`` line, which omits the leading ``v``). Byte-equal in
# intent to test_readme_quickstart_pin_invariants.py's RELEASE_TAG_RE:
# formula_parser.py's RELEASE_URL_RE cannot serve here because its
# ``$`` anchor matches only the bare-URL CLI form
# (``--triples`` extracts full lines), never a ``url "..."`` line with
# trailing content.
RELEASE_TAG_RE = re.compile(r"/releases/download/(?P<tag>v[^/]+)/")

# The URL prefix a repin rewrites. Anchored on the full
# owner/repo/<tag>/start.sh path the README documents, so a future
# quick-start URL for a different upstream or a different script is
# left untouched (the drift test's own scope rule: only console URLs
# are pinned to the kc-agent tag).
CONSOLE_STARTSH_PREFIX = "https://raw.githubusercontent.com/kubestellar/console/"


def served_release_tag(formula_text: str) -> str | None:
    """Return the single release tag the formula's URLs all serve.

    ``None`` when the formula has no ``/releases/download/<tag>/``
    segment or when its per-arch branches disagree - either is a
    structural break the formula-structure suite owns; this module
    refuses rather than guessing, the same contract the drift test's
    ``_kc_agent_release_tag`` helper carries.
    """
    tags = {m.group("tag") for m in RELEASE_TAG_RE.finditer(formula_text)}
    if len(tags) != 1:
        return None
    return tags.pop()


def console_pins(readme_text: str) -> list[str]:
    """Return every console quick-start pin tag in ``readme_text``, in order.

    A pin is the ``<tag>`` path segment of a
    ``raw.githubusercontent.com/kubestellar/console/<tag>/...`` URL.
    Duplicates are kept (the README carries the same tag on both its
    curl-pipe and review-first examples); the caller decides whether a
    repeated tag is drift or already-current.
    """
    pins: list[str] = []
    for line in readme_text.splitlines():
        start = 0
        while True:
            idx = line.find(CONSOLE_STARTSH_PREFIX, start)
            if idx == -1:
                break
            rest = line[idx + len(CONSOLE_STARTSH_PREFIX) :]
            tag = rest.split("/", 1)[0]
            if tag:
                pins.append(tag)
            start = idx + len(CONSOLE_STARTSH_PREFIX)
    return pins


def repin_readme(readme_text: str, new_tag: str) -> tuple[str, int]:
    """Return ``(rewritten_text, replaced_count)`` for the tag repin.

    Every ``.../console/<old>/...`` segment of a console quick-start
    URL becomes ``.../console/<new_tag>/...``. The rewrite is a plain
    prefix-segment substitution (never a regex over the whole line), so
    nothing outside the URL's tag segment can change.
    """
    replaced = 0
    out_lines: list[str] = []
    for line in readme_text.splitlines(keepends=True):
        if CONSOLE_STARTSH_PREFIX in line:
            pieces = line.split(CONSOLE_STARTSH_PREFIX)
            rebuilt = pieces[0]
            for piece in pieces[1:]:
                old_tag = piece.split("/", 1)[0]
                if old_tag and old_tag != new_tag:
                    piece = new_tag + piece[len(old_tag) :]
                    replaced += 1
                rebuilt += CONSOLE_STARTSH_PREFIX + piece
            line = rebuilt
        out_lines.append(line)
    return "".join(out_lines), replaced


def _run(check: bool, readme_path: Path, formula_path: Path) -> int:
    """The entrypoint: measure, report, and (unless ``check``) repair."""
    formula_text = formula_path.read_text(encoding="utf-8")
    readme_text = readme_path.read_text(encoding="utf-8")

    tag = served_release_tag(formula_text)
    if tag is None:
        emit_ci_summary(
            SUMMARY_MARKER,
            {
                "status": "parse_error",
                "served_tag": None,
                "pin_count": None,
                "replaced_count": None,
            },
        )
        print(
            f"repin_quickstart_tag: {formula_path} has no single "
            "/releases/download/<tag>/ segment (missing, or per-arch "
            "branches disagree); refusing to edit "
            f"{readme_path}. Fix the formula first.",
            file=sys.stderr,
        )
        return 1

    pins = console_pins(readme_text)
    if not pins:
        emit_ci_summary(
            SUMMARY_MARKER,
            {
                "status": "no_pins",
                "served_tag": tag,
                "pin_count": 0,
                "replaced_count": None,
            },
        )
        print(
            "repin_quickstart_tag: README.md contains no "
            f"{CONSOLE_STARTSH_PREFIX}<tag>/... quick-start URL to repin. "
            "Either the quick-start section was removed (this tool should "
            "be deleted with it) or the URL shape changed (update "
            "CONSOLE_STARTSH_PREFIX).",
            file=sys.stderr,
        )
        return 1

    drift = sorted({p for p in pins if p != tag})
    if not drift:
        emit_ci_summary(
            SUMMARY_MARKER,
            {
                "status": "current",
                "served_tag": tag,
                "pin_count": len(pins),
                "replaced_count": 0,
            },
        )
        return 0

    if check:
        emit_ci_summary(
            SUMMARY_MARKER,
            {
                "status": "drift",
                "served_tag": tag,
                "pin_count": len(pins),
                "replaced_count": None,
            },
        )
        print(
            f"repin_quickstart_tag: README quick-start pins {drift} but "
            f"{formula_path} serves {tag} (--check: no edit made).",
            file=sys.stderr,
        )
        return 1

    rewritten, replaced = repin_readme(readme_text, tag)
    readme_path.write_text(rewritten, encoding="utf-8")
    emit_ci_summary(
        SUMMARY_MARKER,
        {
            "status": "ok",
            "served_tag": tag,
            "pin_count": len(pins),
            "replaced_count": replaced,
        },
    )
    print(
        f"repin_quickstart_tag: repinned {replaced} console quick-start "
        f"pin(s) {drift} -> {tag} in {readme_path}."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Repin README.md's console quick-start tag(s) to the release "
            "tag Formula/kc-agent.rb serves (issue #1179)."
        )
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help=(
            "report drift without editing (exit 1 while the README pin "
            "disagrees with the formula)"
        ),
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "README.md",
        help="path to README.md (default: the repository root copy)",
    )
    parser.add_argument(
        "--formula",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "Formula" / "kc-agent.rb",
        help="path to the kc-agent formula (default: Formula/kc-agent.rb)",
    )
    args = parser.parse_args(argv)
    return _run(check=args.check, readme_path=args.readme, formula_path=args.formula)


if __name__ == "__main__":
    sys.exit(main())
