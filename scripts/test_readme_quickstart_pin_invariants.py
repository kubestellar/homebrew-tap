"""
Quick-start pin ↔ Formula/ lockstep invariants.

The README's ``kubestellar-console`` Quick start section pins a
``raw.githubusercontent.com/kubestellar/console/<tag>/start.sh`` URL on
purpose (kubestellar/homebrew-tap#625: a pinned tag keeps a push to
``console@main`` from silently changing what a ``curl | bash`` installs).
Two facts must stay true for that pin to be honest documentation rather
than a stale one:

1. **Every quick-start URL pins a tag, never a branch.** ``main`` is the
   exact hazard the pinning practice (#625) exists to prevent, and a
   nightly tag (``vX.Y.Z-nightly.<date>``) is the channel-integrity
   defect the nightly-clobber postmortem
   (``docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md``)
   records: a reader copy-pasting it installs a pre-release build
   presented as the stable install path. This is the README half of the
   same channel-integrity property ``validate_formulae.py``'s
   non-fatal nightly-channel WARN guards on the ``Formula/`` half.

2. **Every quick-start tag matches the release tag ``kc-agent.rb``
   actually serves** (the ``/releases/download/<tag>/`` segment of its
   per-arch URLs). The two are the same product: ``kc-agent`` is the
   console's agent binary and the tap's ``kc-agent.rb`` is published by
   the same console release process that publishes ``start.sh``. When a
   new console release lands, goreleaserbot repins ``kc-agent.rb``
   automatically while the README keeps naming the previous tag - the
   exact drift that made the quick-start point at the
   ``v0.3.43-nightly.20261002`` pre-release for two months (#819) and
   then at ``v0.3.43`` after ``v0.4.0`` was already published (repaired
   by hand in #834, one day late). Nothing automated updates the README,
   so this module is the guard that makes the hand-edit mandatory
   before the next release merges.

``scripts/test_readme_formula_lockstep_invariants.py`` already guards
the README's ``brew install`` lines and status table against
``Formula/`` drift, but its scope stops at those two shapes; the
postmortem's Impact section records that the quick-start pin was itself
unguarded (``"the README↔Formula lockstep invariants ... cover brew
install lines and status rows but not the quick-start curl …/vX.Y.Z/
start.sh pin, so the README/formula disagreement was itself unguarded
until the pin was repaired by hand"``). This module closes that named
gap.

Pure text scans of the checked-in ``Formula/`` and ``README.md`` - no
network, no ``brew`` execution, no Actions API access. Runs as part of
the existing ``scripts/test_*.py`` discovery
(``scripts/unittest_summary.sh`` from
``.github/workflows/validate-formulae.yml``), so a drifted README fails
the same ``Validate Formulae`` job that already runs the sibling
lockstep module.

The module is deliberately tolerant of *adding* quick-start examples
for other upstreams: only URLs under
``raw.githubusercontent.com/kubestellar/console/`` are pinned to the
``kc-agent.rb`` tag (the tag-lock and no-branch rules apply to every
``raw.githubusercontent.com`` quick-start URL regardless of upstream, so
a future ``kubestellar-mcp`` example cannot reintroduce the ``main``
hazard either).
"""
from __future__ import annotations

import pathlib
import re
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
README_PATH = REPO_ROOT / "README.md"
KC_AGENT_PATH = REPO_ROOT / "Formula" / "kc-agent.rb"

# Every raw.githubusercontent.com/<owner>/<repo>/<ref>/... quick-start
# reference in the README. <ref> is captured: it must be a release tag,
# never a branch name.
QUICKSTART_URL_RE = re.compile(
    r"raw\.githubusercontent\.com/(?P<rest>[^/\s]+/[^/\s]+/(?P<ref>[^/\s]+))/[^\s)\"\']*",
)

# A stable release tag: vX.Y.Z (the console's tagging convention, e.g.
# v0.4.0). A nightly tag carries the `-nightly.<date>` suffix the
# nightly-clobber postmortem documents; a branch ref (main, master, a
# feature branch) matches neither.
STABLE_TAG_RE = re.compile(r"^v\d+\.\d+\.\d+$")
NIGHTLY_TAG_RE = re.compile(r"-nightly\.")

# The release tag kc-agent.rb serves, taken from the /releases/download/
# segment of its per-arch URLs (not the `version "..."` line, which omits
# the leading `v`): `.../releases/download/v0.4.0/kc-agent_...`.
RELEASE_TAG_RE = re.compile(r"/releases/download/(?P<tag>v[^/]+)/")

# Branch refs that must never appear in a quick-start URL. Kept as an
# explicit list (not just "anything not matching STABLE_TAG_RE") so the
# failure message can name the hazard each one reintroduces.
FORBIDDEN_REFS = {
    "main": "the exact hazard the pinning practice exists to prevent "
    "(kubestellar/homebrew-tap#625: a push to console@main silently "
    "changes what a curl-pipe installs)",
    "master": "same hazard as `main` under a different default-branch name",
}


def _quickstart_refs(readme_text: str) -> list[tuple[str, str]]:
    """Return ``(ref, url)`` for every raw.githubusercontent.com URL.

    The url is the full match text for the failure message; the ref is
    the captured <ref> path segment.
    """
    out: list[tuple[str, str]] = []
    for m in QUICKSTART_URL_RE.finditer(readme_text):
        out.append((m.group("ref"), m.group(0)))
    return out


def _kc_agent_release_tag(formula_text: str) -> str | None:
    """Return the (single) release tag kc-agent.rb's URLs all serve.

    ``None`` when the file has no ``/releases/download/<tag>/`` segment
    or when its per-arch branches disagree (either is a structural
    break the formula-structure suite owns; this module reports it only
    because the comparison cannot proceed).
    """
    tags = set(RELEASE_TAG_RE.findall(formula_text))
    if len(tags) != 1:
        return None
    return tags.pop()


class TestReadmeQuickstartPin(unittest.TestCase):
    """README quick-start URLs must pin the tag kc-agent.rb serves."""

    @classmethod
    def setUpClass(cls):
        cls.assertTrue = unittest.TestCase().assertTrue  # for static tooling
        cls.assertTrue(
            README_PATH.is_file(), "README.md is missing from the repository root"
        )
        cls.readme = README_PATH.read_text(encoding="utf-8")
        cls.assertTrue(
            KC_AGENT_PATH.is_file(),
            "Formula/kc-agent.rb is missing; the quick-start pin comparison "
            "cannot run",
        )
        cls.formula_text = KC_AGENT_PATH.read_text(encoding="utf-8")
        cls.refs = _quickstart_refs(cls.readme)
        cls.assertTrue(
            cls.refs,
            "README.md contains no raw.githubusercontent.com quick-start "
            "URL the QUICKSTART_URL_RE recognises. Either the quick-start "
            "section was removed (delete this module with it) or the URL "
            "shape changed (update QUICKSTART_URL_RE).",
        )

    # ------------------------------------------------------------------
    # Rule 1a: never a branch ref.
    # ------------------------------------------------------------------
    def test_no_quickstart_url_pins_a_branch(self):
        offenders = [
            url for ref, url in self.refs if ref in FORBIDDEN_REFS
        ]
        self.assertEqual(
            offenders,
            [],
            "README quick-start URL(s) pin a branch instead of a release "
            f"tag: {offenders}. Pinning a branch is "
            + "; ".join(
                f"`{ref}` is {why}" for ref, why in sorted(FORBIDDEN_REFS.items())
            ),
        )

    # ------------------------------------------------------------------
    # Rule 1b: never a nightly tag (channel integrity).
    # ------------------------------------------------------------------
    def test_no_quickstart_url_pins_a_nightly_tag(self):
        offenders = [
            url
            for ref, url in self.refs
            if NIGHTLY_TAG_RE.search(ref) or ref.startswith("nightly")
        ]
        self.assertEqual(
            offenders,
            [],
            "README quick-start URL(s) pin a nightly pre-release tag "
            f"({offenders}). A nightly tag under the quick-start presents "
            "an untested pre-release build as the stable install path - "
            "the channel-integrity defect the nightly-clobber postmortem "
            "records (docs/postmortems/"
            "2026-01-29-nightly-clobber-stable-channel.md). Point the pin "
            "at the stable release tag kc-agent.rb serves.",
        )

    # ------------------------------------------------------------------
    # Rule 1c: console tags must be plain stable tags (vX.Y.Z).
    # ------------------------------------------------------------------
    def test_console_quickstart_tags_are_stable_tags(self):
        offenders = [
            (ref, url)
            for ref, url in self.refs
            if ref.startswith("v")
            and not STABLE_TAG_RE.match(ref)
            and not NIGHTLY_TAG_RE.search(ref)
        ]
        self.assertEqual(
            offenders,
            [],
            "README quick-start URL(s) pin a console ref that is neither a "
            f"plain stable tag (vX.Y.Z) nor a recognised nightly form: "
            f"{offenders}. Either rename the pin to the stable release tag "
            "kc-agent.rb serves or extend STABLE_TAG_RE for the new "
            "tagging convention.",
        )

    # ------------------------------------------------------------------
    # Rule 2: console quick-start tag == kc-agent.rb's release tag.
    # ------------------------------------------------------------------
    def test_console_quickstart_tag_matches_kc_agent_formula_tag(self):
        formula_tag = _kc_agent_release_tag(self.formula_text)
        self.assertIsNotNone(
            formula_tag,
            "Formula/kc-agent.rb has no single /releases/download/<tag>/ "
            "segment to compare against (missing, or per-arch branches "
            "disagree) - fix the formula first; this comparison cannot "
            "run",
        )
        console_tags = {
            ref
            for ref, url in self.refs
            if url.startswith("raw.githubusercontent.com/kubestellar/console/")
        }
        self.assertTrue(
            console_tags,
            "README.md has no raw.githubusercontent.com/kubestellar/console/ "
            "quick-start URL, but Formula/kc-agent.rb exists - the "
            "quick-start section that documents the console install path "
            "was removed while its formula still ships",
        )
        offenders = sorted(console_tags - {formula_tag})
        self.assertEqual(
            offenders,
            [],
            f"README quick-start pins {offenders} but Formula/kc-agent.rb "
            f"serves release tag {formula_tag}. The two are the same "
            "product: goreleaserbot repins the formula on every console "
            "release while the README keeps naming the previous tag (the "
            "drift that left the pin on the v0.3.43-nightly.20261002 "
            "pre-release for two months, kubestellar/homebrew-tap#819, "
            "and on v0.3.43 after v0.4.0 published, repaired by hand in "
            "#834). Update the README quick-start tag(s) to "
            f"{formula_tag} in the same change that ships the new "
            "release.",
        )

    # ------------------------------------------------------------------
    # Trip-wire: the comparison's own inputs must stay parseable.
    # ------------------------------------------------------------------
    def test_kc_agent_formula_release_tag_is_extractable(self):
        # If the formula's URL shape ever stops matching RELEASE_TAG_RE,
        # rule 2's assertIsNotNone above fails with its own message; this
        # test pins the happy path explicitly so the extraction contract
        # has a green-first assertion of its own (a silent None-return
        # would otherwise only be exercised on a broken formula).
        tag = _kc_agent_release_tag(self.formula_text)
        self.assertRegex(
            tag or "",
            STABLE_TAG_RE,
            f"Formula/kc-agent.rb release tag {tag!r} is not a plain "
            "vX.Y.Z stable tag; the README/formula comparison assumes the "
            "console's stable-tagging convention",
        )


if __name__ == "__main__":
    unittest.main()
