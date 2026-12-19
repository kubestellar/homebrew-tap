#!/usr/bin/env python3
"""Shared iteration over every workflow step (the gate-family extractor).

The mode-env gate (``check_workflow_mode_env.py``) and the
download-digest gate (``check_workflow_download_digests.py``) both walk
``.github/workflows/*.yml`` the same way: split each file on its
``- name:`` step headers (the six-space bullet), then pair each header
with its body and build the display name from the header plus the
body's first line. The walk lives here once - the mode-env gate's
inline ``STEP_SPLIT_RE`` copy was migrated onto this module (the
download-digest gate was born on it), the same ``lib_*`` pattern
``lib_gate_doc_drift.py`` set (a sibling module under ``scripts/``
imported directly, because ``unittest_summary.sh`` discovers suites
with ``-s scripts``, which puts ``scripts/`` on ``sys.path``; the
``lib_`` prefix keeps it out of test discovery).

Line-based and deliberately conservative, like every gate in the
family: no YAML parser, and the caller owns what it extracts from each
step body.
"""
from __future__ import annotations

import re
from pathlib import Path

WORKFLOW_DIR = ".github/workflows"

# A step header: six-space `- name: ...` bullet.
STEP_SPLIT_RE = re.compile(r"\n(      - name: )")


# A per-mode split dispatcher's delegation line, `. "${MODES_DIR}/<mode>.sh"`
# (homebrew-tap #1077, the console-marketplace #1386 shape): the arm body
# with its `require` calls lives in the sourced file.
_DELEGATION_RE = re.compile(
    r'^\s*\.\s+"\$\{MODES_DIR\}/([a-z0-9-]+)\.sh"', re.M
)

# A dispatcher's MODES_DIR assignment: the value is resolved from the
# dispatch script's own directory at run time, and its literal ends with
# the per-mode directory name (notify-modes, patrol-modes, ...). The
# suffix is read per script so a second split dispatcher can point at
# its own directory without editing the gates that follow it.
_MODES_DIR_ASSIGN_RE = re.compile(
    r'^MODES_DIR="\$\(cd "\$\(dirname "\$\{BASH_SOURCE\[0\]\}"\)" && pwd\)/([a-z0-9-]+)"',
    re.M,
)

def iter_workflow_steps(root: Path):
    """Yield ``(workflow_path, step_name, step_body)`` for every step.

    ``step_name`` is the header text plus the body's first line
    (e.g. ``- name: Download actionlint set -euo pipefail``), the
    display shape the mode-env gate established; ``workflow_path`` is
    the ``.yml``/``.yaml`` file the step lives in.
    """
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        chunks = STEP_SPLIT_RE.split(text)
        # chunks: [before-first-step, header, body, header, body, ...]
        for i in range(1, len(chunks), 2):
            header, body = chunks[i], chunks[i + 1]
            first_body_line = body.splitlines()[0].strip() if body.splitlines() else ""
            step_name = f"{header.strip()} {first_body_line}".strip()
            yield path, step_name, body

def resolve_modes_dir(script_text: str, rel: str) -> Path | None:
    """The per-mode directory a split dispatcher's MODES_DIR points at.

    A split dispatcher (the notify-modes shape, #1077) delegates each mode
    arm to ``. "${MODES_DIR}/<mode>.sh"`` and resolves MODES_DIR from its
    own directory at run time; the assignment literal ends with the
    directory name (``notify-modes``, ``patrol-modes``, ...). Returns
    ``None`` when the dispatcher has no delegation lines (the monolith
    arm walk); raises FileNotFoundError when it delegates but declares no
    resolvable MODES_DIR assignment, so a renamed directory cannot read
    as a vacuous pass.
    """
    if not _DELEGATION_RE.search(script_text):
        return None
    assign = _MODES_DIR_ASSIGN_RE.search(script_text)
    if assign is None:
        raise FileNotFoundError(
            f"{rel} delegates via ${{MODES_DIR}} but declares no "
            "resolvable MODES_DIR assignment (the literal "
            '`MODES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/<name>"` '
            "shape this gate follows)"
        )
    return Path(rel).parent / assign.group(1)
