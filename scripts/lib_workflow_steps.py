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
