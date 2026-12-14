#!/usr/bin/env python3
"""Gate: run-time release-asset downloads in workflows must verify a digest.

A CI step that downloads a tool at run time and executes it must not
trust the bytes the fetch returns. This repository pins every external
artifact it can by immutable digest - Actions by commit SHA, pip wheels
by ``--require-hashes``, kcov by commit SHA - but the release *tarball*
class crossed the wire unverified until issue #1009 (option A, ruling
2026-12-14): the actionlint bootstrap fetched the upstream installer
script (SHA-pinned) and ran it, and the installer piped the release
tarball straight into ``tar`` with no checksum anywhere on the path.
Anyone who can swap a release asset upstream, or substitute bytes on
the fetch path, gets code executed in CI with the job's ambient token.

The gate scans every ``.github/workflows/*.yml`` run block for a
release-asset or installer-script fetch (``releases/download/`` URLs,
or ``raw.githubusercontent.com/.../scripts/download-`` installer
fetches) and fails when the step performs no digest verification of the
artifact it downloads. A step counts as verified when the same step
body's executed (non-comment) lines contain a digest comparison against
the fetched artifact - a ``sha256sum -c``, a ``<algo>sum -c``,
``--digest``, or a pinned-digest variable echoed into a checker (the
fix shape #1009's site pin took:
``echo "${ACTIONLINT_SHA256}  actionlint.tar.gz" | sha256sum -c -``).
Both halves read executed lines only, the same filter: a digest check
(or a fetch) living in a comment line counts for nothing, so comment
text cannot satisfy the gate. Fetching only the installer script is
not verification: the installer itself fetches the tarball, which is
exactly the gap this gate closes (#527 filed it; #528 pinned the
script URL and deferred the digest half; #1009's ruling accepted the
standing check).

Deliberately in scope: release-asset and installer-script fetches only.
A plain ``actions/checkout``, an image pull, or a package-manager
install (apt, pip with ``--require-hashes``) is pinned or verified by
its own machinery and is not this gate's concern. Same line-based,
conservative extraction discipline as the sibling workflow gates
(timeouts, concurrency, action pins, mode env); no YAML parser.

Usage: ``python3 scripts/check_workflow_download_digests.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from lib_workflow_steps import iter_workflow_steps

# A run-time release-asset fetch: a github.com releases/download URL.
RELEASE_ASSET_RE = re.compile(r"releases/download/")

# An installer-script fetch: raw.githubusercontent.com .../scripts/download-...
INSTALLER_FETCH_RE = re.compile(r"raw\.githubusercontent\.com/\S*/scripts/download-")

# Digest verification inside the same step: a checksum-tool invocation
# (`sha256sum -c`, `sha512sum -c`, `md5sum -c`), pip's --require-hashes,
# or a pinned digest echoed into a checker pipe (the #1009 fix shape).
VERIFY_RE = re.compile(
    r"(?:sha(?:256|512|1)?sum|md5sum|b2sum)[ \t]+-[a-zA-Z]*c|--require-hashes"
    r"|[A-Z_]*SHA(?:256|512)?[A-Z_]*\s*\}?\s*\S*\s*\|?\s*(?:sha(?:256|512)?sum|md5sum)"
)


def _executed_lines(step_text: str) -> list[str]:
    """The step body's executed lines: whole-line ``#`` comments dropped.

    The same filter on both halves of the check - what the step
    downloads and what it verifies - is what makes the gate a control:
    ``step_downloads`` reads executed lines only, so a verification
    read off a comment line (``# sha256sum -c sums.txt``) would let a
    step with an unverified fetch pass clean. Nothing executes a
    comment.
    """
    return [
        line for line in step_text.splitlines() if not line.strip().startswith("#")
    ]


def step_downloads(step_text: str) -> list[str]:
    """The run-time fetch kinds this step performs (release-asset,
    installer-script), from executed (non-comment) lines only."""
    kinds: list[str] = []
    for line in _executed_lines(step_text):
        if RELEASE_ASSET_RE.search(line):
            if "release-asset" not in kinds:
                kinds.append("release-asset")
        if INSTALLER_FETCH_RE.search(line):
            if "installer-script" not in kinds:
                kinds.append("installer-script")
    return kinds


def step_verifies(step_text: str) -> bool:
    """Whether the step body carries a digest comparison of its fetch.

    Executed (non-comment) lines only, the filter ``step_downloads``
    applies to its fetch kinds: a digest check that lives in a comment
    verifies nothing, so it does not clear the step's fetch.
    """
    return any(VERIFY_RE.search(line) for line in _executed_lines(step_text))


def check_all(root: Path) -> list[str]:
    """Human-readable violations for every workflow under root (empty = clean)."""
    violations: list[str] = []
    for path, step_name, body in iter_workflow_steps(root):
        for kind in step_downloads(body):
            if not step_verifies(body):
                violations.append(
                    f"{os.path.relpath(path, root)}: step '{step_name}' "
                    f"performs a run-time {kind} fetch with no digest "
                    "verification in the same step - pin the artifact's "
                    "digest and check it (sha256sum -c) before executing "
                    "what the fetch returns"
                )
    return violations


_GATE_NAME = "workflow download-digest gate"

_FAIL_GUIDANCE = (
    "Each listed step downloads a release asset or installer script at "
    "run time and executes it without verifying a digest in the same "
    "step. Pin the artifact's digest (from the release's own checksums "
    "file) and verify it before use - `echo \"${VAR_SHA256}  file\" | "
    "sha256sum -c -` - the same immutable-digest discipline this "
    "repository applies to actions, pip wheels and kcov. See issue "
    "#1009 for the class record."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    violations = check_all(Path(parser.parse_args(argv).root).resolve())
    if violations:
        print(f"{_GATE_NAME}: FAIL", file=sys.stderr)
        print(_FAIL_GUIDANCE, file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        return 1
    print(f"{_GATE_NAME}: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
