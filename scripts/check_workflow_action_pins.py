#!/usr/bin/env python3
"""Gate: every action is pinned to the same commit SHA repository-wide.

This repository pins third-party actions to immutable commit SHAs (see
the ``# v7.0.1`` style comments throughout ``.github/workflows/``), and
OpenSSF Scorecard flags floating tags for exactly that reason. The
2026-12-05 ``Startup Failure Patrol`` incident (#842) showed the gap in
that discipline: one of the eleven ``actions/checkout`` pins was mistyped
(``…c181275ba90b1`` where every other workflow pins ``…c181273ba90b1``)
and the runner failed before the job's first step with
``Unable to resolve action … unable to find version``, a
``startup_failure`` that carries no actionable log line. The typo was
invisible to actionlint (a 40-hex-digit string is a syntactically valid
ref) and to every gate and test in this repository.

The same action pinned to two different SHAs is always a smell: either a
typo of this class, or a genuinely mixed population of versions nobody
reconciled. This gate fails CI while any action name is pinned to more
than one distinct SHA across ``.github/workflows/*.yml`` and ``*.yaml``,
aggregated over the whole repository (the incident's typo lived in a
workflow with a single ``actions/checkout`` use, so per-file consistency
could not see it), so the next mistyped pin fails a check on the PR that
introduces it instead of a scheduled run on ``main``. It deliberately
does NOT resolve SHAs against the upstream repository (no network in CI,
and a deleted upstream ref is a different incident class); it enforces
internal consistency only, which is exactly the property the incident
broke.

Usage: ``python3 scripts/check_workflow_action_pins.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

WORKFLOW_DIR = ".github/workflows"

# `uses:` targets, including indented job-step uses and top-level
# reusable-workflow calls. Captures the action token (owner/repo[/path])
# and the ref after `@`. Local actions (`./.github/actions/...`) carry a
# leading `./`, which the action token cannot start with, so they never
# match and are skipped.
USES_RE = re.compile(
    r"^\s*(?:-\s+)?uses:\s*([\w.-]+/[\w.-]+(?:/[\w.-]+)*)@(\S+)\s*(?:#.*)?$",
    re.MULTILINE,
)

FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def action_pins(text: str) -> dict[str, set[str]]:
    """Map each action name to the set of refs it is pinned to."""
    pins: dict[str, set[str]] = {}
    for match in USES_RE.finditer(text):
        action, ref = match.group(1), match.group(2)
        if not FULL_SHA_RE.match(ref):
            # A floating tag or branch is a Scorecard finding, not this
            # gate's concern; skip it rather than mixing tags with SHAs.
            continue
        pins.setdefault(action, set()).add(ref)
    return pins


def repo_pins(root: Path) -> dict[str, set[str]]:
    """Map each action name to the SHAs it is pinned to across the repo."""
    pins: dict[str, set[str]] = {}
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        for action, refs in action_pins(path.read_text(encoding="utf-8")).items():
            pins.setdefault(action, set()).update(refs)
    return pins


def inconsistent_pins(pins: dict[str, set[str]]) -> dict[str, set[str]]:
    """Return only the actions pinned to more than one distinct SHA."""
    return {action: refs for action, refs in pins.items() if len(refs) > 1}


def check_all(root: Path) -> list[str]:
    """Human-readable violations across all workflows (empty = clean)."""
    violations: list[str] = []
    for action, refs in sorted(inconsistent_pins(repo_pins(root)).items()):
        violations.append(
            f"{action} is pinned to {len(refs)} different SHAs "
            f"({', '.join(sorted(refs))})"
        )
    return violations


_GATE_NAME = "workflow action-pin gate"
_REMEDY = (
    "Each listed action is pinned to more than one commit SHA across "
    "this repository's workflows. One of the two is a typo (the "
    "2026-12-05 patrol startup_failure class, #842) or an "
    "unreconciled version mix; re-pin every occurrence to the same "
    "SHA and keep the `# vX.Y.Z` version comment in sync."
)


def _parse_root(argv: list[str] | None) -> Path:
    """The repository root to scan, from this gate's ``--root`` flag."""
    gate = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    gate.add_argument("--root", default=".", help="repository root (default: cwd)")
    return Path(gate.parse_args(argv).root).resolve()


def main(argv: list[str] | None = None) -> int:
    violations = check_all(_parse_root(argv))
    if not violations:
        print(f"{_GATE_NAME}: OK")
        return 0
    print(f"{_GATE_NAME}: FAIL", file=sys.stderr)
    print(_REMEDY, file=sys.stderr)
    for line in violations:
        print(f"  {line}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
