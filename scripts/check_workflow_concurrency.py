#!/usr/bin/env python3
"""Gate: every push-triggered workflow declares a cancel-in-progress group.

``scorecard.yml`` is the only workflow in this repository with a ``push``
trigger and no ``concurrency:`` block: #403 added groups to
``brew-ci.yml`` / ``validate-formulae.yml`` / ``fuzz.yml``, #626 added one
to ``codeql.yml``, and ``actionlint.yml`` already had one, but every one of
those issues scoped the push-burst waste problem to ``pull_request``
triggered workflows and left ``scorecard.yml`` out. Push bursts are real
here: goreleaserbot pushes two formula commits seconds apart (one per
formula in a release, for example 1c27197 and 6231b65 on 2026-12-06),
and merge trains land back-to-back commits the same way. While a burst
runs, two OpenSSF Scorecard analyses execute simultaneously on heads where
only the newest matters, duplicating runner work every time it happens
(seven overlapping scorecard pairs in the 30 push runs before
2026-12-06T09:00Z).

The gate fails CI when any workflow triggered by ``push`` omits a
top-level ``concurrency:`` block, or declares one without
``cancel-in-progress: true``, so the next workflow added with a ``push``
trigger cannot quietly reopen the gap - same discipline as
``scripts/check_workflow_timeouts.py`` for job timeouts and
``scripts/check_workflow_paths.py`` for path filters.

Scope is deliberately ``push`` only, not ``pull_request``: a
``pull_request``-triggered workflow keyed on ``github.ref`` sees one ref
per PR branch, and event classes like ``feedback.yml``'s
``pull_request`` ``types: [closed]`` fire once per merge, where a
cancel-in-progress group buys nothing and a wrong-shaped one could cancel
a run that matters. Rapid pushes to the same branch - the case the
concurrency group exists for - are what this gate pins.

No third-party YAML parser is needed: the extraction is line-based and
deliberately conservative. A top-level key is a line that starts at
column 0, and a trigger is a two-space-indented key under ``on:``. The
``concurrency:`` block's properties are indented two spaces under it,
matching the style every workflow in this repository already uses.

Usage: ``python3 scripts/check_workflow_concurrency.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

WORKFLOW_DIR = ".github/workflows"

ON_LINE_RE = re.compile(r"^on:\s*(?:#.*)?$")
TRIGGER_RE = re.compile(r"^  ([A-Za-z_][\w-]*):\s*(?:#.*)?$")
TOP_LEVEL_RE = re.compile(r"^([A-Za-z_][\w-]*):\s*(?:#.*)?$")
CONCURRENCY_PROP_RE = re.compile(r"^  ([A-Za-z_][\w-]*):")


def push_triggers(text: str) -> bool:
    """True when the workflow's ``on:`` block lists a ``push`` trigger."""
    lines = text.splitlines()
    try:
        on_idx = next(i for i, line in enumerate(lines) if ON_LINE_RE.match(line))
    except StopIteration:
        return False
    for line in lines[on_idx + 1 :]:
        if TOP_LEVEL_RE.match(line):
            break  # the `on:` block ended at the next top-level key
        trigger = TRIGGER_RE.match(line)
        if trigger and trigger.group(1) == "push":
            return True
    return False


def concurrency_violations(text: str) -> list[str]:
    """Describe how the workflow's concurrency block fails the gate.

    Returns one entry per problem: a missing block, a block without
    ``cancel-in-progress``, or a ``cancel-in-progress`` whose value is
    not ``true``. An empty list means the workflow satisfies the gate.
    """
    lines = text.splitlines()
    try:
        conc_idx = next(i for i, line in enumerate(lines) if re.match(r"^concurrency:", line))
    except StopIteration:
        return ["no concurrency group"]
    saw_cancel = False
    for line in lines[conc_idx + 1 :]:
        if TOP_LEVEL_RE.match(line):
            break  # the block ended at the next top-level key
        prop = CONCURRENCY_PROP_RE.match(line)
        if prop and prop.group(1) == "cancel-in-progress":
            saw_cancel = True
            value = line.split(":", 1)[1].strip()
            if value not in ("true", '"true"'):
                return ["cancel-in-progress is not true"]
    if not saw_cancel:
        return ["no cancel-in-progress"]
    return []


def check_all(root: Path) -> list[str]:
    """Human-readable violations for every workflow under root (empty = clean)."""
    violations: list[str] = []
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        if not push_triggers(text):
            continue
        rel = os.path.relpath(path, root)
        for problem in concurrency_violations(text):
            violations.append(f"{rel}: {problem} (push-triggered workflows must cancel superseded runs)")
    return violations


BANNER = (
    "Each listed workflow runs on `push`, so a burst of pushes to the "
    "same branch starts duplicate runs and only the newest matters. "
    "Give it a top-level `concurrency:` block with "
    "`cancel-in-progress: true`, matching the group style used in "
    "actionlint.yml and brew-ci.yml."
)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    return parser.parse_args(argv)


def run_cli(argv: list[str] | None = None) -> int:
    """Parse args, print the gate verdict, and return a shell exit code."""
    problems = check_all(Path(_parse_args(argv).root).resolve())
    if not problems:
        print("workflow push-concurrency gate: OK")
        return 0
    print("workflow push-concurrency gate: FAIL", file=sys.stderr)
    print(BANNER, file=sys.stderr)
    print("\n".join(f"  {v}" for v in problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(run_cli())
