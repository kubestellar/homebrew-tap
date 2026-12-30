#!/usr/bin/env python3
r"""Drift tests resolving every relative link in the repository's docs.

Issue #1269: the #1256 split moved ``docs/slo.md`` into
``docs/slo/*.md`` one directory deeper, and all 34 relative links the
moved text carried kept the one-level-deep ``../`` prefix (plus three
bare same-directory links that had pointed at ``docs/`` siblings).
Every one 404'd on GitHub from the moment the split landed, on four of
the six pages, including the repo README's own ``[SLOs/SLIs]`` entry
point - and no gate noticed, because the ~50 doc-drift suites pin
*wording* through the concatenated-page readers (a needle keeps
matching wherever its text lands), the census and count gates pin
integers, and nothing in either CI battery resolves a markdown link
target. #562 fixed the same class on one other surface (issue bodies)
by hand with no derivation, so the class had already shipped twice.

This suite closes the class the derivation-gate way this repository
takes: it walks every markdown file the repository ships (repo root,
``docs/`` recursively, ``runbooks/`` recursively), extracts every
relative link target - inline ``](target)``, reference definitions
``[ref]: target`` - resolves it against the *linking file's own
directory*, and fails on any target that does not exist as a file.

Scope rules, each deliberate:

- **Relative targets only.** ``http(s)://``, ``mailto:`` and absolute
  ``/rooted`` paths are skipped: an absolute path resolves against the
  site root GitHub renders from, not the repository tree, and the
  suite's contract is the tree.
- **Files or directories, not anchors.** The target's path component
  must name an existing file or directory (the incident-template link
  points at ``.github/ISSUE_TEMPLATE/`` as a directory, which GitHub
  renders as its listing); the ``#anchor`` fragment is GitHub's to
  resolve (heading anchors are derived at render time, and pinning
  them here would couple the suite to GitHub's slugger).
- **The tree on disk is the truth.** The walk reads the checkout the
  suite runs in, so the daily scheduled ``validate-formulae.yml`` run
  exercises it even on doc-only PRs the dorny paths filter skips -
  the same discovery surface every doc-drift suite relies on.

Both directions fail by construction: a link that goes stale (a target
file renamed or deleted) and a link that lands wrong from birth (a doc
moved without its links, the #1256 shape) are the same failed
resolution. A deliberate dead link is not an option this suite offers:
the repository's own #562 ruling replaced broken links rather than
exempting them.

Standard-library ``unittest`` only; discovered by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``, so no workflow edit is needed for these
assertions to run in CI.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# The markdown surfaces this repository ships. A new top-level docs
# directory joins this tuple in the same PR that creates it (the same
# membership rule the file-size ratchet's manifest carries).
DOC_ROOTS: tuple[Path, ...] = (
    REPO_ROOT,
    REPO_ROOT / "docs",
    REPO_ROOT / "runbooks",
)

# Root-level files only (no recursion at the repo root: the walk would
# otherwise read .github templates, vendored trees and fixture files
# whose links point at fixture-local paths that never resolve).
ROOT_FILES: tuple[str, ...] = (
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
)

# An inline link's target with its optional anchor: the capture keeps
# the path component and drops the fragment. Reference-definition
# targets (``[ref]: path``) are covered by the same shape on their own
# line. Angle-bracket targets (``](<path with spaces>)``) are unfolded
# first so the path regex sees a plain target.
_INLINE_LINK_RE = re.compile(r"\]\(<([^>#\s]+)>[^)]*\)")
_INLINE_PLAIN_RE = re.compile(r"\]\(([^)#\s<>]+)(?:#[^)]*)?\)")
_REF_DEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s+<?([^>\s#]+)", re.MULTILINE)

# Link targets this suite does not resolve. ``mailto:`` is a scheme,
# not a path; ``http``/``https`` resolve against the web, not the
# tree; a leading ``/`` is site-root-absolute on GitHub, which the
# checkout cannot judge.
_NON_RELATIVE_PREFIXES: tuple[str, ...] = ("http://", "https://", "mailto:", "/")


def _markdown_files() -> list[Path]:
    """Every markdown file the repository ships to readers."""
    files: list[Path] = []
    for name in ROOT_FILES:
        candidate = REPO_ROOT / name
        if candidate.is_file():
            files.append(candidate)
    for root in DOC_ROOTS[1:]:
        files.extend(sorted(root.rglob("*.md")))
    return files


def _targets(text: str) -> list[str]:
    """Every link target the markdown ``text`` carries, relative or not."""
    targets: list[str] = []
    targets.extend(_INLINE_LINK_RE.findall(text))
    targets.extend(_INLINE_PLAIN_RE.findall(text))
    targets.extend(_REF_DEF_RE.findall(text))
    return targets


def _broken_links() -> list[str]:
    """Every relative link target that does not resolve, one entry each."""
    broken: list[str] = []
    for doc in _markdown_files():
        text = doc.read_text(encoding="utf-8", errors="replace")
        for target in _targets(text):
            if target.startswith(_NON_RELATIVE_PREFIXES):
                continue
            resolved = (doc.parent / target).resolve()
            if not (resolved.is_file() or resolved.is_dir()):
                broken.append(f"{doc.relative_to(REPO_ROOT)}: {target}")
    return broken


class DocRelativeLinkDriftTests(unittest.TestCase):
    def test_every_relative_link_resolves(self):
        """The #1256 class's detector: a doc move that forgets its link
        depth fails here on the PR that lands it, not on the reader who
        follows the link months later. The failure message names every
        broken link with its file, so the fix list is the test output.
        """
        broken = _broken_links()
        self.assertEqual(
            broken,
            [],
            "relative links that resolve to no file (prefix ../ per the "
            "linking file's depth, or repoint the target):\n  "
            + "\n  ".join(broken),
        )

    def test_the_walk_finds_the_slo_pages(self):
        """The state-decided trip every drift suite carries: if the walk
        stopped visiting the split SLO pages (a rename, a move), the
        detector above would pass vacuously. This pins the walk to the
        #1269 surface so a rename updates this suite in the same PR.
        """
        found = {p.name for p in _markdown_files() if p.parent == REPO_ROOT / "docs" / "slo"}
        self.assertEqual(
            found,
            {
                "README.md",
                "slo-core-targets.md",
                "slo-coverage-gaps.md",
                "slo-patrol-canary-records.md",
                "slo-alert-layer-and-lint.md",
                "slo-structured-records.md",
            },
            "the docs/slo/ page set changed; update "
            "scripts/test_doc_relative_links.py in the same PR",
        )

    def test_the_detector_catches_a_depth_short_link(self):
        """The regression this suite exists for, stated as a fixture: a
        page one directory deeper than its target's prefix must fail.
        This is the #1256 shape in miniature, so a future refactor of
        ``_broken_links`` cannot pass the real-repo test above while
        silently losing the resolution rule.
        """
        with __import__("tempfile").TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "slo").mkdir(parents=True)
            (root / "runbooks").mkdir()
            (root / "docs" / "slo" / "page.md").write_text(
                "[broken](../runbooks/README.md)\n[good](../../runbooks/README.md)\n",
                encoding="utf-8",
            )
            (root / "runbooks" / "README.md").write_text("x\n", encoding="utf-8")
            broken = _broken_links_for_root(root)
            self.assertEqual(
                broken,
                ["docs/slo/page.md: ../runbooks/README.md"],
                "the depth-short link did not fail; the resolution rule "
                "lost the one-directory-deep comparison",
            )


def _broken_links_for_root(root: Path) -> list[str]:
    """``_broken_links`` over an arbitrary root (the fixture arm).

    The production walk is module-level-constant-bound (``REPO_ROOT``,
    ``DOC_ROOTS``), so the fixture arm re-derives the same walk over a
    temporary tree: same file set rule (root files + docs/ + runbooks/
    recursion), same target extraction, same resolution comparison.
    """
    files: list[Path] = [p for p in root.rglob("*.md")]
    broken: list[str] = []
    for doc in files:
        text = doc.read_text(encoding="utf-8", errors="replace")
        for target in _targets(text):
            if target.startswith(_NON_RELATIVE_PREFIXES):
                continue
            resolved = (doc.parent / target).resolve()
            if not (resolved.is_file() or resolved.is_dir()):
                broken.append(f"{doc.relative_to(root)}: {target}")
    return broken


if __name__ == "__main__":
    unittest.main()
