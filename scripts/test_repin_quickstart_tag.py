"""Tests for scripts/repin_quickstart_tag.py (issue #1179's repair half).

The quick-start repin tool's suites: the tag extraction the repair keys
on (single served tag, refusal on disagreement), the README pin
discovery, the rewrite itself (the Dec-20 cycle's v0.4.2 -> v0.4.3
shape, idempotence, no collateral edits outside the tag segment), the
``--check`` verdicts, and the entrypoint's exit polarity for every
status (a repair tool must never exit 0 on an edit it did not make).
Fixtures are the README and formula shapes the real 2026-12-20 cycle
produced (issue #1150, run 50600910559); no network, no ``brew``.
"""
from __future__ import annotations

import io
import unittest
from pathlib import Path

import repin_quickstart_tag as repin

# The Formula/kc-agent.rb per-arch shape the v0.4.3 bump (a4fe010)
# landed: two url lines under the on_macos arm, the release-download
# segment carrying the tag, plus the version line (which omits the
# leading ``v`` - the extraction must read the URL segment, not the
# version string).
FORMULA_V043 = """\
class KcAgent < Formula
  desc "KubeStellar Console agent"
  homepage "https://github.com/kubestellar/console"
  version "0.4.3"

  on_macos do
    url "https://github.com/kubestellar/console/releases/download/v0.4.3/kc-agent_0.4.3_darwin_amd64.tar.gz"
    sha256 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  end
  on_linux do
    url "https://github.com/kubestellar/console/releases/download/v0.4.3/kc-agent_0.4.3_linux_amd64.tar.gz"
    sha256 "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  end
end
"""

# The Dec-20 drift shape: README pins v0.4.2 (both quick-start
# examples) while the formula serves v0.4.3 - the exact state run
# 50600910559 reddened on.
README_V042 = """\
# KubeStellar Homebrew Tap

## Quick start

```bash
curl -fsSL https://raw.githubusercontent.com/kubestellar/console/v0.4.2/start.sh | bash
```

Prefer to review the script before executing it (the recommended path):

```bash
curl -fsSL https://raw.githubusercontent.com/kubestellar/console/v0.4.2/start.sh -o /tmp/kc-console-start.sh
less /tmp/kc-console-start.sh    # audit it
bash /tmp/kc-console-start.sh
```

Since `v0.3.43`, when `KC_AGENT_TOKEN` is unset the agent auto-generates
a token.
"""

# The post-repair shape: pins match the served tag. Line 233's prose
# ``v0.3.43`` mention must survive untouched (it is not a URL).
README_V043 = README_V042.replace("console/v0.4.2/", "console/v0.4.3/")

# A formula whose per-arch branches disagree: the refusal shape the
# drift test reports as a structural break (this module must refuse
# rather than pick a side).
FORMULA_DISAGREE = FORMULA_V043.replace(
    "releases/download/v0.4.3/kc-agent_0.4.3_linux_amd64.tar.gz",
    "releases/download/v0.4.2/kc-agent_0.4.2_linux_amd64.tar.gz",
)

# A README with no console quick-start URL at all: the removed-section
# refusal shape.
README_NO_PINS = "# KubeStellar Homebrew Tap\n\nInstall with brew.\n"


def _write_pair(readme_text: str, formula_text: str):
    """Write a README/formula fixture pair to a temp dir; return paths.

    The entrypoint tests all exercise ``repin._run`` against files on
    disk, so each needs the same (readme, formula) pair materialized
    somewhere temporary and cleaned up afterwards.
    """
    import tempfile

    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    readme = root / "README.md"
    formula = root / "kc-agent.rb"
    readme.write_text(readme_text, encoding="utf-8")
    formula.write_text(formula_text, encoding="utf-8")
    return tmp, readme, formula


class ServedReleaseTagTests(unittest.TestCase):
    """served_release_tag(): the single-tag extraction contract."""

    def test_extracts_the_single_served_tag(self):
        self.assertEqual(repin.served_release_tag(FORMULA_V043), "v0.4.3")

    def test_reads_the_url_segment_not_the_version_line(self):
        # The version line says 0.4.3 with no leading v; the tag must
        # come from the URL segment. A build that read the version line
        # would repin to "0.4.3" and break the URL.
        self.assertNotEqual(repin.served_release_tag(FORMULA_V043), "0.4.3")

    def test_disagreeing_per_arch_tags_refuse_as_none(self):
        self.assertIsNone(repin.served_release_tag(FORMULA_DISAGREE))

    def test_no_release_segment_refuses_as_none(self):
        self.assertIsNone(repin.served_release_tag("class X < Formula\nend\n"))


class ConsolePinsTests(unittest.TestCase):
    """console_pins(): README pin discovery."""

    def test_finds_both_quickstart_pins_in_order(self):
        self.assertEqual(
            repin.console_pins(README_V042), ["v0.4.2", "v0.4.2"]
        )

    def test_ignores_non_console_raw_urls(self):
        text = (
            "curl -fsSL https://raw.githubusercontent.com/kubestellar/"
            "kubestellar-mcp/v1.2.3/start.sh | bash\n"
        )
        self.assertEqual(repin.console_pins(text), [])

    def test_ignores_github_release_urls(self):
        # github.com (not raw.githubusercontent.com) release links are
        # documentation, not install pins.
        text = "See https://github.com/kubestellar/console/releases for releases.\n"
        self.assertEqual(repin.console_pins(text), [])

    def test_no_console_urls_is_empty(self):
        self.assertEqual(repin.console_pins(README_NO_PINS), [])

    def test_prefix_with_no_following_segment_is_skipped(self):
        # A URL that ends at the prefix (no <tag>/ segment after it)
        # cannot yield a tag; the discovery skips it rather than
        # crashing or inventing one.
        text = f"x {repin.CONSOLE_STARTSH_PREFIX}"
        self.assertEqual(repin.console_pins(text), [])

    def test_multiple_pins_on_one_line_are_all_found(self):
        text = (
            "a=https://raw.githubusercontent.com/kubestellar/console/"
            "v0.1.0/start.sh b=https://raw.githubusercontent.com/"
            "kubestellar/console/v0.2.0/start.sh\n"
        )
        self.assertEqual(repin.console_pins(text), ["v0.1.0", "v0.2.0"])


class RepinReadmeTests(unittest.TestCase):
    """repin_readme(): the rewrite itself."""

    def test_dec20_cycle_repins_both_pins(self):
        rewritten, replaced = repin.repin_readme(README_V042, "v0.4.3")
        self.assertEqual(rewritten, README_V043)
        self.assertEqual(replaced, 2)

    def test_prose_version_mentions_survive_untouched(self):
        rewritten, _ = repin.repin_readme(README_V042, "v0.4.3")
        self.assertIn("Since `v0.3.43`, when `KC_AGENT_TOKEN` is unset", rewritten)

    def test_other_console_paths_survive_untouched(self):
        # A console URL whose path is not the quick-start script is
        # still a console pin by the drift test's rule 2 scope (the
        # whole <tag> segment is compared), so the repin rewrites its
        # tag too - but a non-console URL on the same line must keep
        # its own tag.
        text = (
            "one https://raw.githubusercontent.com/kubestellar/console/"
            "v0.1.0/start.sh two https://raw.githubusercontent.com/"
            "kubestellar/kubestellar-mcp/v9.9.9/start.sh\n"
        )
        rewritten, replaced = repin.repin_readme(text, "v0.4.3")
        self.assertIn(
            "https://raw.githubusercontent.com/kubestellar/console/v0.4.3/start.sh",
            rewritten,
        )
        self.assertIn(
            "https://raw.githubusercontent.com/kubestellar/"
            "kubestellar-mcp/v9.9.9/start.sh",
            rewritten,
        )
        self.assertEqual(replaced, 1)

    def test_already_matching_tag_is_a_no_op(self):
        rewritten, replaced = repin.repin_readme(README_V043, "v0.4.3")
        self.assertEqual(rewritten, README_V043)
        self.assertEqual(replaced, 0)

    def test_newline_shapes_are_preserved(self):
        text = (
            "x https://raw.githubusercontent.com/kubestellar/console/"
            "v0.4.2/start.sh\r\n"
        )
        rewritten, _ = repin.repin_readme(text, "v0.4.3")
        self.assertTrue(rewritten.endswith("start.sh\r\n"))


class EntrypointTests(unittest.TestCase):
    """_run(): verdicts, records and exit polarity on temp files."""

    def _pair(self, readme_text: str, formula_text: str):
        tmp, readme, formula = _write_pair(readme_text, formula_text)
        self.addCleanup(tmp.cleanup)
        return readme, formula

    def test_check_mode_reports_drift_without_editing(self):
        readme, formula = self._pair(README_V042, FORMULA_V043)
        code = repin._run(check=True, readme_path=readme, formula_path=formula)
        self.assertEqual(code, 1)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V042)

    def test_check_mode_green_when_current(self):
        readme, formula = self._pair(README_V043, FORMULA_V043)
        code = repin._run(check=True, readme_path=readme, formula_path=formula)
        self.assertEqual(code, 0)

    def test_repair_mode_rewrites_the_readme(self):
        readme, formula = self._pair(README_V042, FORMULA_V043)
        code = repin._run(check=False, readme_path=readme, formula_path=formula)
        self.assertEqual(code, 0)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V043)

    def test_repair_mode_is_idempotent(self):
        readme, formula = self._pair(README_V042, FORMULA_V043)
        self.assertEqual(
            repin._run(check=False, readme_path=readme, formula_path=formula), 0
        )
        self.assertEqual(
            repin._run(check=False, readme_path=readme, formula_path=formula), 0
        )
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V043)

    def test_disagreeing_formula_refuses_without_editing(self):
        readme, formula = self._pair(README_V042, FORMULA_DISAGREE)
        code = repin._run(check=False, readme_path=readme, formula_path=formula)
        self.assertEqual(code, 1)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V042)

    def test_missing_readme_pins_refuse_without_editing(self):
        readme, formula = self._pair(README_NO_PINS, FORMULA_V043)
        code = repin._run(check=False, readme_path=readme, formula_path=formula)
        self.assertEqual(code, 1)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_NO_PINS)

    def test_summary_record_lines_are_emitted(self):
        # The REPIN_SUMMARY record contract: every verdict emits exactly
        # one line, and the drift verdicts carry the measured legs.
        import contextlib

        readme, formula = self._pair(README_V042, FORMULA_V043)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            repin._run(check=True, readme_path=readme, formula_path=formula)
        lines = [
            ln
            for ln in buf.getvalue().splitlines()
            if ln.startswith("REPIN_SUMMARY:")
        ]
        self.assertEqual(len(lines), 1)
        self.assertIn('"status":"drift"', lines[0])
        self.assertIn('"served_tag":"v0.4.3"', lines[0])
        self.assertIn('"pin_count":2', lines[0])

    def test_repair_summary_carries_replaced_count(self):
        import contextlib

        readme, formula = self._pair(README_V042, FORMULA_V043)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            repin._run(check=False, readme_path=readme, formula_path=formula)
        lines = [
            ln
            for ln in buf.getvalue().splitlines()
            if ln.startswith("REPIN_SUMMARY:")
        ]
        self.assertEqual(len(lines), 1)
        self.assertIn('"status":"ok"', lines[0])
        self.assertIn('"replaced_count":2', lines[0])


class MainCliTests(unittest.TestCase):
    """main(): the --check / --readme / --formula CLI contract."""

    def _pair(self, readme_text: str, formula_text: str):
        tmp, readme, formula = _write_pair(readme_text, formula_text)
        self.addCleanup(tmp.cleanup)
        return readme, formula

    def test_check_flag_maps_to_check_mode(self):
        readme, formula = self._pair(README_V042, FORMULA_V043)
        code = repin.main(["--check", "--readme", str(readme), "--formula", str(formula)])
        self.assertEqual(code, 1)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V042)

    def test_default_mode_repairs(self):
        readme, formula = self._pair(README_V042, FORMULA_V043)
        code = repin.main(["--readme", str(readme), "--formula", str(formula)])
        self.assertEqual(code, 0)
        self.assertEqual(readme.read_text(encoding="utf-8"), README_V043)

    def test_defaults_point_at_the_repository_root_pair(self):
        # The by-hand form a responder types takes no flags: the
        # defaults must resolve to the repository's own README.md and
        # Formula/kc-agent.rb (verified through the real-repo current
        # verdict, so the test stays green on a synced main).
        code = repin.main(["--check"])
        self.assertEqual(code, 0)


class RealRepoTests(unittest.TestCase):
    """The checked-in pair: the tool must agree with the drift test."""

    REPO_ROOT = Path(__file__).resolve().parent.parent

    def test_check_mode_matches_the_drift_tests_verdict(self):
        # On a green main (post-#1151), both the drift test and this
        # tool's --check report current. The day the next console
        # release lands, both flip red together - the agreement this
        # test pins.
        code = repin._run(
            check=True,
            readme_path=self.REPO_ROOT / "README.md",
            formula_path=self.REPO_ROOT / "Formula" / "kc-agent.rb",
        )
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
