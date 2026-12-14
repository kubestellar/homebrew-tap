"""Tests for scripts/check_workflow_download_digests.py (download-digest gate).

The gate exists because the class has a prior number in this repository
(#527, filed 2026-09-21: mutable tag + no integrity check on the
actionlint bootstrap; PR #528 closed it by pinning the installer
*script* URL to a commit SHA and explicitly deferring the digest check)
and then propagated into two sibling repos through porting - the exact
propagation shape per-site fixes fail to stop, which is why #1009's
ruling (option A) accepted both the site pins and this standing check.

Red-first against the real tree: on unpatched main the gate reports
exactly one violation (the actionlint bootstrap's installer-script
fetch with no verification); the pinned step (fetch the tarball
directly, verify ``${ACTIONLINT_SHA256}`` through ``sha256sum -c``)
reads clean. The synthetic cases pin the parser's contracts the
sibling gates' suites pin for theirs: comment lines contribute
nothing on either half (a fetch in a comment counts for nothing; so
does a checker named in one - the comment-evasion shape review
reproduced on the gate's first cut), a release-asset fetch and an
installer fetch both count, each of the accepted verification shapes
clears its violation, a fetch in one step verified in another still
reports (the check is same-step), and a workflow with no run-time
fetches passes clean.
"""
from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_workflow_download_digests as gate

REPO_ROOT = Path(__file__).resolve().parent.parent

WORKFLOW = """\
name: demo
on:
  push:
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@{sha} # v7.0.1
{steps}
"""

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"

# The pre-pin Download actionlint step, verbatim from main before the
# #1009 site pin (installer-script fetch, bash installer, no digest
# verification anywhere in the step). The real-repo red-first tests
# read origin/main when the checkout carries the ref and fall back to
# this fixture on CI's single-ref checkout, so the pre-pin direction
# runs everywhere without a network fetch.
PRE_PIN_ACTIONLINT_STEP = """\
name: actionlint
on:
  push:
jobs:
  actionlint:
    name: lint workflows
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1

      - name: Download actionlint
        id: get_actionlint
        env:
          ACTIONLINT_REF: '03d0035246f3e81f36aed592ffb4bebf33a03106'
          ACTIONLINT_VERSION: '1.7.7'
        run: |
          set -euo pipefail
          curl -fsSL -o download-actionlint.bash \
            "https://raw.githubusercontent.com/rhysd/actionlint/${ACTIONLINT_REF}/scripts/download-actionlint.bash"
          bash download-actionlint.bash "${ACTIONLINT_VERSION}"
          rm -f download-actionlint.bash

      - name: Run actionlint
        run: ${{ steps.get_actionlint.outputs.executable }} -color
"""

INSTALLER_STEP = """\
      - name: Download tool
        run: |
          set -euo pipefail
          curl -fsSL -o install.bash \\
            "https://raw.githubusercontent.com/rhysd/actionlint/03d0035246f3e81f36aed592ffb4bebf33a03106/scripts/download-actionlint.bash"
          bash install.bash "1.7.7"
"""

ASSET_STEP = """\
      - name: Fetch release asset
        run: |
          curl -fsSL -o tool.tar.gz \\
            "https://github.com/rhysd/actionlint/releases/download/v1.7.7/actionlint_1.7.7_linux_amd64.tar.gz"
          tar xzf tool.tar.gz
"""

PINNED_STEP = """\
      - name: Download tool
        env:
          TOOL_SHA256: '023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757'
        run: |
          set -euo pipefail
          curl -fsSL -o tool.tar.gz \\
            "https://github.com/rhysd/actionlint/releases/download/v1.7.7/actionlint_1.7.7_linux_amd64.tar.gz"
          echo "${TOOL_SHA256}  tool.tar.gz" | sha256sum -c -
          tar xzf tool.tar.gz
"""


def _workflow(steps: str) -> str:
    return WORKFLOW.format(sha=SHA, steps=steps)


class ParseTests(unittest.TestCase):
    def test_release_asset_fetch_is_detected(self):
        self.assertEqual(gate.step_downloads(ASSET_STEP), ["release-asset"])

    def test_installer_script_fetch_is_detected(self):
        self.assertEqual(gate.step_downloads(INSTALLER_STEP), ["installer-script"])

    def test_both_kinds_in_one_step_collect_once_each(self):
        both = ASSET_STEP + "          curl -fsSL https://raw.githubusercontent.com/o/r/abc/scripts/download-x.bash\n"
        self.assertEqual(gate.step_downloads(both), ["release-asset", "installer-script"])

    def test_comment_lines_contribute_nothing(self):
        commented = (
            "      - name: s\n"
            "        run: |\n"
            "          # curl a releases/download/ url here\n"
            "          # curl raw.githubusercontent.com/o/r/a/scripts/download-x\n"
            "          echo hi\n"
        )
        self.assertEqual(gate.step_downloads(commented), [])

    def test_no_fetch_step_has_no_kinds(self):
        plain = "      - name: s\n        run: |\n          echo hi\n"
        self.assertEqual(gate.step_downloads(plain), [])

    def test_sha256sum_c_counts_as_verification(self):
        body = "          echo \"abc  f\" | sha256sum -c -\n"
        self.assertTrue(gate.step_verifies(body))

    def test_pinned_digest_variable_into_checker_counts(self):
        self.assertTrue(gate.step_verifies(PINNED_STEP))
        self.assertFalse(gate.step_verifies(ASSET_STEP))

    def test_require_hashes_counts_as_verification(self):
        self.assertTrue(gate.step_verifies("          pip install --require-hashes -r requirements-dev.txt\n"))

    def test_comment_text_does_not_count_as_verification(self):
        # The gate's promise is a digest comparison the step *performs*:
        # a checker name in a comment executes nothing, so an
        # unverified fetch alongside one still reports. This is the
        # comment-evasion shape review found on this gate's first cut
        # (VERIFY_RE ran over the whole step body including # lines
        # while step_downloads skipped them, letting a comment clear a
        # fetch the step never verified).
        unverified_fetch_plus_comment = (
            "      - name: s\n"
            "        run: |\n"
            "          curl -o tool.tar.gz https://github.com/o/r/releases/download/v1/tool.tar.gz\n"
            "          # remember to sha256sum -c sums.txt before extracting\n"
            "          tar xzf tool.tar.gz\n"
        )
        self.assertEqual(gate.step_downloads(unverified_fetch_plus_comment), ["release-asset"])
        self.assertFalse(gate.step_verifies(unverified_fetch_plus_comment))

    def test_commented_verification_shape_alone_does_not_verify(self):
        # The same comment text with no executed checker line: the
        # comment filter, not the regex's reach, is what keeps the gate
        # honest, so the comment-only shape must read unverified even
        # though the identical text appears in the pinned step.
        commented_only = (
            "      - name: s\n"
            "        run: |\n"
            "          # echo \"${TOOL_SHA256}  tool.tar.gz\" | sha256sum -c -\n"
            "          echo hi\n"
        )
        self.assertFalse(gate.step_verifies(commented_only))

    def test_verification_may_share_a_line_with_a_trailing_comment(self):
        # A trailing comment after the checker command still leaves the
        # executed line matched: the filter drops whole-line comments
        # only, never a command's own tail.
        trailing = "          echo \"abc  f\" | sha256sum -c - # checked\n"
        self.assertTrue(gate.step_verifies(trailing))


class CheckAllTests(unittest.TestCase):
    """The gate's violations, on synthetic trees and the real one."""

    def test_unverified_installer_fetch_reports(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/lint.yml").write_text(_workflow(INSTALLER_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1)
        self.assertIn("lint.yml", violations[0])
        self.assertIn("installer-script", violations[0])
        self.assertIn("no digest verification", violations[0])

    def test_unverified_release_asset_fetch_reports(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/lint.yml").write_text(_workflow(ASSET_STEP))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1)
        self.assertIn("release-asset", violations[0])

    def test_pinned_step_passes_clean(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/lint.yml").write_text(_workflow(PINNED_STEP))
            self.assertEqual(gate.check_all(root), [])

    def test_verification_must_be_in_the_same_step(self):
        # A digest check in a later step does not clear an earlier
        # unverified fetch: the artifact was already on disk (and in
        # the curl|tar shape, already executed) before the check ran.
        import tempfile

        two_steps = PINNED_STEP + "      - name: Later\n        run: |\n          sha256sum -c sums.txt\n"
        broken = INSTALLER_STEP + "      - name: Later\n        run: |\n          sha256sum -c sums.txt\n"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/a.yml").write_text(_workflow(two_steps))
            (root / ".github/workflows/b.yml").write_text(_workflow(broken))
            violations = gate.check_all(root)
        # a.yml: the fetching step itself verifies (the check sits in
        # the same run block); b.yml: the verification lives in a
        # different step than the fetch.
        self.assertEqual(len(violations), 1)
        self.assertIn("b.yml", violations[0])

    def test_unverified_fetch_with_commented_verification_reports(self):
        # The comment-evasion shape review reproduced on the first cut:
        # a release-asset fetch plus a comment naming sha256sum -c
        # passed clean, because the verification regex read the whole
        # step body while the fetch regex skipped comment lines. Both
        # halves now read executed lines only, so the fetch reports.
        import tempfile

        evasive = (
            "      - name: Fetch tool\n"
            "        run: |\n"
            "          curl -fsSL -o tool.tar.gz \\\n"
            "            \"https://github.com/rhysd/actionlint/releases/download/v1.7.7/actionlint_1.7.7_linux_amd64.tar.gz\"\n"
            "          # verify the tarball: sha256sum -c sums.txt\n"
            "          tar xzf tool.tar.gz\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/lint.yml").write_text(_workflow(evasive))
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("release-asset", violations[0])
        self.assertIn("no digest verification", violations[0])

    def test_empty_workflow_dir_is_clean(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(gate.check_all(Path(td) / "no-such-root"), [])


class RealRepoTests(unittest.TestCase):
    """The real tree: the gate's coverage statement, both directions."""

    def test_real_tree_is_clean(self):
        # The #1009 site pin landed in the same change as this gate:
        # the actionlint bootstrap fetches the tarball directly and
        # verifies ${ACTIONLINT_SHA256} through sha256sum -c in the
        # same step. A future workflow that fetches a release asset or
        # installer unverified re-reddens this test until its pin
        # lands.
        self.assertEqual(gate.check_all(REPO_ROOT), [])

    def _pristine_main_workflow(self) -> str:
        """The workflow as it sat on main before the pin, when the
        ref is reachable.

        CI checks out the PR head (often a shallow, single-ref
        checkout) with no ``origin/main`` ref, so the pre-pin
        direction falls back to a committed copy of the pre-pin step:
        the fixed string the gate reported red-first against. The
        fallback is not a git fetch (a network dependency in a unit
        test); it pins the same pre-pin shape the red-first run
        verified live.
        """
        import subprocess

        run = subprocess.run(
            ["git", "show", "origin/main:.github/workflows/actionlint.yml"],
            capture_output=True,
            text=True,
            cwd=REPO_ROOT,
        )
        if run.returncode == 0 and "bash download-actionlint.bash" in run.stdout:
            return run.stdout
        return PRE_PIN_ACTIONLINT_STEP

    def test_pristine_main_tree_reports_the_actionlint_step(self):
        # The other direction of the statement: the workflow as it sat
        # on main before the pin (installer-script fetch, bash
        # installer, no verification anywhere in the step) reports
        # exactly one violation naming the Download actionlint step,
        # so the zero above is the pin doing its job rather than the
        # gate being blind to the tree's only fetch step. On CI's
        # single-ref checkout the pre-pin tree comes from the
        # committed PRE_PIN_ACTIONLINT_STEP fixture instead of the
        # unreachable origin/main ref (same shape, same red-first
        # evidence).
        import tempfile

        orig = self._pristine_main_workflow()
        self.assertIn("bash download-actionlint.bash", orig, "pristine step shape must match")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/actionlint.yml").write_text(orig)
            violations = gate.check_all(root)
        self.assertEqual(len(violations), 1, violations)
        self.assertIn("Download actionlint", violations[0])

    def test_main_ok_path_on_real_tree(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(REPO_ROOT)]), 0)
        self.assertIn("workflow download-digest gate: OK", out.getvalue())

    def test_main_fail_path_prints_the_violation(self):
        import tempfile

        orig = self._pristine_main_workflow()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/actionlint.yml").write_text(orig)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gate.main(["--root", str(root)]), 1)
        self.assertIn("workflow download-digest gate: FAIL", err.getvalue())
        self.assertIn("#1009", err.getvalue())


if __name__ == "__main__":
    unittest.main()

class BranchCoverageTests(unittest.TestCase):
    """The dedup guards' False sides: a second release-asset line and a
    second installer line in one step each collect their kind once."""

    def test_second_release_asset_line_does_not_duplicate_the_kind(self):
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          curl -o a https://github.com/o/r/releases/download/v1/a.tgz\n"
            "          curl -o b https://github.com/o/r/releases/download/v1/b.tgz\n"
        )
        self.assertEqual(gate.step_downloads(step), ["release-asset"])

    def test_second_installer_line_does_not_duplicate_the_kind(self):
        step = (
            "      - name: s\n"
            "        run: |\n"
            "          curl -o a https://raw.githubusercontent.com/o/r/x/scripts/download-a.bash\n"
            "          curl -o b https://raw.githubusercontent.com/o/r/x/scripts/download-b.bash\n"
        )
        self.assertEqual(gate.step_downloads(step), ["installer-script"])
