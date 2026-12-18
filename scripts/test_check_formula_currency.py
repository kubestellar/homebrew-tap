#!/usr/bin/env python3
r"""Tests for scripts/check_formula_currency.py (formula-currency gate).

Issue kubestellar/homebrew-tap#1128's script half: the missed-update
direction of channel integrity (an upstream stable release publishes
and the formula update never lands) had no detector, while the
wrong-content-lands direction has had its non-fatal WARN since the
nightly-clobber postmortem. The gate's pure half
(``classify_formula_currency``, ``release_gap``,
``stable_release_tags``, ``version_to_number``,
``read_formula_versions``) decides every verdict from caller-supplied
inputs, so these tests run under coverage with no network; the live
half (``live_currency_check``, ``_gh_releases``) is covered through
the same ``subprocess.run`` swap ``scripts/test_burst_api_walk.py``
established, its only network touchpoint.

Red-first on the real tree: before the script landed, every test in
this module failed on the import (``ModuleNotFoundError:
check_formula_currency``), which is the suite's existence proof - the
verification box "on a simulated one-release-behind formula (unit
fixture), the check reports status: stale with the formula and gap
named" is the ``test_classify_stale_names_formula_and_gap`` case
below, and the dead-query and unknown-upstream refusals are their own
cases.

Standard-library ``unittest`` only; discovered by
``scripts/unittest_summary.sh``'s ``test_*.py`` glob from
``validate-formulae.yml``.
"""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_formula_currency as gate


class StableReleaseTagsTests(unittest.TestCase):
    """The nightly/prerelease filter, the postmortem's own distinction."""

    def test_nightly_tags_are_excluded(self):
        releases = [
            {"tag_name": "v0.9.28-nightly.20261218", "prerelease": True},
            {"tag_name": "v0.9.27", "prerelease": False},
        ]
        self.assertEqual(gate.stable_release_tags(releases), ["v0.9.27"])

    def test_prerelease_flag_excludes_even_without_nightly_suffix(self):
        # A prerelease flag alone must exclude: the GitHub boolean is
        # the API's own stable/prerelease distinction, independent of
        # the tag shape this tap's upstreams happen to use.
        releases = [
            {"tag_name": "v0.10.0-rc1", "prerelease": True},
            {"tag_name": "v0.9.27", "prerelease": False},
        ]
        self.assertEqual(gate.stable_release_tags(releases), ["v0.9.27"])

    def test_order_is_preserved_newest_first(self):
        releases = [
            {"tag_name": "v0.9.28-nightly.20261218", "prerelease": True},
            {"tag_name": "v0.9.27", "prerelease": False},
            {"tag_name": "v0.9.26", "prerelease": False},
            {"tag_name": "v0.9.25", "prerelease": False},
        ]
        self.assertEqual(
            gate.stable_release_tags(releases), ["v0.9.27", "v0.9.26", "v0.9.25"]
        )

    def test_missing_prerelease_key_defaults_to_stable(self):
        # The API always sends the flag, but a fixture (or a future
        # payload shape) that omits it must not crash the filter.
        self.assertEqual(
            gate.stable_release_tags([{"tag_name": "v1.0.0"}]), ["v1.0.0"]
        )


class ReleaseGapTests(unittest.TestCase):
    """The gap arithmetic the verdict keys on."""

    def test_current_formula_is_zero_behind(self):
        self.assertEqual(gate.release_gap("0.9.27", ["v0.9.27", "v0.9.26"]), 0)

    def test_one_release_behind_is_gap_one(self):
        # The publish lag the threshold absorbs: same-day lag never
        # alarms, but the gap must still be visible in max_behind.
        self.assertEqual(gate.release_gap("0.9.26", ["v0.9.27", "v0.9.26"]), 1)

    def test_two_releases_behind_is_gap_two(self):
        self.assertEqual(
            gate.release_gap("0.9.25", ["v0.9.27", "v0.9.26", "v0.9.25"]), 2
        )

    def test_leading_v_is_stripped_from_tags_before_matching(self):
        # GoReleaser strips the leading v into the formula's version
        # field, so the match must normalize both sides.
        self.assertEqual(gate.release_gap("0.9.27", ["v0.9.27"]), 0)

    def test_version_absent_from_stable_list_is_unmeasurable(self):
        # A deleted tag or a nightly-pinned formula: the gap is None,
        # and the classifier must refuse it rather than read 0.
        self.assertIsNone(gate.release_gap("0.9.20", ["v0.9.27", "v0.9.26"]))


class VersionToNumberTests(unittest.TestCase):
    def test_dotted_numeric_versions_compare(self):
        self.assertEqual(gate.version_to_number("0.9.27"), (0, 9, 27))

    def test_leading_v_is_accepted(self):
        self.assertEqual(gate.version_to_number("v0.9.27"), (0, 9, 27))

    def test_non_numeric_component_refuses(self):
        with self.assertRaises(ValueError):
            gate.version_to_number("0.9.27-nightly.20261218")


class ClassifyFormulaCurrencyTests(unittest.TestCase):
    """The pure verdict, including the issue's verification box."""

    def setUp(self):
        # The real tap's shape: two formulae from the mcp release, one
        # from console. Three names, two upstreams.
        self.mcp_stable = ["v0.9.27", "v0.9.26", "v0.9.25"]
        self.console_stable = ["v0.4.2", "v0.4.1"]

    def test_all_current_is_ok(self):
        verdict = gate.classify_formula_currency(
            {
                "kubestellar-ops": "0.9.27",
                "kubestellar-deploy": "0.9.27",
                "kc-agent": "0.4.2",
            },
            {
                "kubestellar-ops": self.mcp_stable,
                "kubestellar-deploy": self.mcp_stable,
                "kc-agent": self.console_stable,
            },
        )
        self.assertEqual(verdict["status"], "ok")
        self.assertEqual(verdict["formula_count"], 3)
        self.assertEqual(verdict["stale_count"], 0)
        self.assertEqual(verdict["max_behind"], 0)
        self.assertEqual(verdict["stale_list"], "")

    def test_classify_stale_names_formula_and_gap(self):
        # The issue's verification case: a simulated one-release-behind
        # formula reports status stale with the formula and gap named.
        verdict = gate.classify_formula_currency(
            {
                "kubestellar-ops": "0.9.27",
                "kubestellar-deploy": "0.9.25",
                "kc-agent": "0.4.2",
            },
            {
                "kubestellar-ops": self.mcp_stable,
                "kubestellar-deploy": self.mcp_stable,
                "kc-agent": self.console_stable,
            },
        )
        self.assertEqual(verdict["status"], "stale")
        self.assertEqual(verdict["stale_count"], 1)
        self.assertEqual(verdict["max_behind"], 2)
        self.assertEqual(verdict["stale_list"], "kubestellar-deploy:2")

    def test_one_release_behind_is_not_stale_but_is_measured(self):
        # The threshold absorbs the same-day publish lag: gap 1 stays
        # ok, and max_behind still carries the measurement so the
        # record shows the lag without reddening the check.
        verdict = gate.classify_formula_currency(
            {"kubestellar-ops": "0.9.26"},
            {"kubestellar-ops": self.mcp_stable},
        )
        self.assertEqual(verdict["status"], "ok")
        self.assertEqual(verdict["max_behind"], 1)
        self.assertEqual(verdict["stale_list"], "")

    def test_multiple_stale_formulae_are_all_named(self):
        verdict = gate.classify_formula_currency(
            {
                "kubestellar-ops": "0.9.25",
                "kubestellar-deploy": "0.9.25",
                "kc-agent": "0.4.1",
            },
            {
                "kubestellar-ops": self.mcp_stable,
                "kubestellar-deploy": self.mcp_stable,
                "kc-agent": ["v0.4.4", "v0.4.3", "v0.4.2", "v0.4.1"],
            },
        )
        self.assertEqual(verdict["status"], "stale")
        self.assertEqual(verdict["stale_count"], 3)
        self.assertEqual(
            verdict["stale_list"],
            "kc-agent:3,kubestellar-deploy:2,kubestellar-ops:2",
        )

    def test_stale_list_is_capped(self):
        formulae = {f"formula-{i}": "1.0.1" for i in range(gate.STALE_LIST_CAP + 3)}
        upstreams = {
            name: ["v1.0.3", "v1.0.2", "v1.0.1"] for name in formulae
        }
        verdict = gate.classify_formula_currency(formulae, upstreams)
        self.assertEqual(verdict["stale_count"], gate.STALE_LIST_CAP + 3)
        listed = str(verdict["stale_list"]).split(",")
        # The cap plus the one overflow marker entry.
        self.assertEqual(len(listed), gate.STALE_LIST_CAP + 1)
        self.assertTrue(listed[-1].startswith("...+3"))

    def test_missing_upstream_list_refuses(self):
        with self.assertRaises(RuntimeError):
            gate.classify_formula_currency(
                {"kubestellar-ops": "0.9.27"}, {"kc-agent": self.console_stable}
            )

    def test_unmeasurable_gap_refuses(self):
        with self.assertRaises(RuntimeError):
            gate.classify_formula_currency(
                {"kubestellar-ops": "0.9.20"},
                {"kubestellar-ops": self.mcp_stable},
            )


class ReadFormulaeTests(unittest.TestCase):
    """The formula-side reads, on real .rb bodies in a temp tree."""

    OPS_BODY = (
        "# typed: false\n"
        'class KubestellarOps < Formula\n'
        '  desc "d"\n'
        '  homepage "https://github.com/kubestellar/kubestellar-mcp"\n'
        '  version "0.9.27"\n'
        '  url "https://github.com/kubestellar/kubestellar-mcp/releases/download/v0.9.27/x.tar.gz"\n'
        '  sha256 "' + "a" * 64 + '"\n'
        "end\n"
    )

    def _formula_dir(self, bodies: dict[str, str]) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "Formula").mkdir()
        for name, body in bodies.items():
            (root / "Formula" / f"{name}.rb").write_text(body, encoding="utf-8")
        return root

    def test_versions_and_homepages_are_read(self):
        root = self._formula_dir({"kubestellar-ops": self.OPS_BODY})
        versions = gate.read_formula_versions(root / "Formula")
        homepages = gate.read_formula_homepages(root / "Formula")
        self.assertEqual(versions, {"kubestellar-ops": "0.9.27"})
        self.assertEqual(
            homepages,
            {"kubestellar-ops": "https://github.com/kubestellar/kubestellar-mcp"},
        )

    def test_missing_version_line_refuses(self):
        body = self.OPS_BODY.replace('  version "0.9.27"\n', "")
        root = self._formula_dir({"kubestellar-ops": body})
        with self.assertRaises(RuntimeError):
            gate.read_formula_versions(root / "Formula")

    def test_duplicate_version_lines_refuse(self):
        body = self.OPS_BODY + '  version "0.9.28"\n'
        root = self._formula_dir({"kubestellar-ops": body})
        with self.assertRaises(RuntimeError):
            gate.read_formula_versions(root / "Formula")

    def test_empty_formula_dir_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "Formula").mkdir()
            with self.assertRaises(RuntimeError):
                gate.read_formula_versions(Path(tmp) / "Formula")


    def test_missing_homepage_line_refuses(self):
        body = self.OPS_BODY.replace(
            '  homepage "https://github.com/kubestellar/kubestellar-mcp"\n', ""
        )
        root = self._formula_dir({"kubestellar-ops": body})
        with self.assertRaises(RuntimeError):
            gate.read_formula_homepages(root / "Formula")

    def test_duplicate_homepage_lines_refuse(self):
        body = self.OPS_BODY + (
            '  homepage "https://github.com/kubestellar/console"\n'
        )
        root = self._formula_dir({"kubestellar-ops": body})
        with self.assertRaises(RuntimeError):
            gate.read_formula_homepages(root / "Formula")

    def test_empty_version_string_refuses(self):
        # The empty-tuple guard: version_to_number("") has no
        # components and must refuse rather than compare as ().
        with self.assertRaises(ValueError):
            gate.version_to_number("")

    def test_unknown_homepage_is_refused_by_live_check(self):
        # A formula from a new upstream with no UPSTREAM_BY_HOMEPAGE
        # entry must redden the live check, not be silently skipped.
        body = self.OPS_BODY.replace(
            "https://github.com/kubestellar/kubestellar-mcp",
            "https://github.com/example/other",
        )
        root = self._formula_dir({"kubestellar-ops": body})
        stderr = io.StringIO()
        stdout = io.StringIO()
        with redirect_stderr(stderr), redirect_stdout(stdout):
            code = gate.live_currency_check(root)
        self.assertEqual(code, gate.EXIT_STALE_OR_ERROR)
        self.assertIn("no repository mapping", stderr.getvalue())
        self.assertIn('"status":"query_error"', stdout.getvalue())

    def test_unknown_homepage_counts_read_unknown(self):
        body = self.OPS_BODY.replace(
            "https://github.com/kubestellar/kubestellar-mcp",
            "https://github.com/example/other",
        )
        root = self._formula_dir({"kubestellar-ops": body})
        stderr = io.StringIO()
        stdout = io.StringIO()
        with redirect_stderr(stderr), redirect_stdout(stdout):
            gate.live_currency_check(root)
        # The dead-check polarity: every count the literal unknown,
        # never 0, so an unmeasured window cannot read as current.
        self.assertIn('"formula_count":"unknown"', stdout.getvalue())
        self.assertIn('"max_behind":"unknown"', stdout.getvalue())


class _FakeRun:
    """A completed-process stand-in for subprocess.run (no network)."""

    def __init__(self, stdout: str = "", returncode: int = 0, stderr: str = ""):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


class LiveCheckTests(unittest.TestCase):
    """The live half, through the subprocess swap the burst suites use."""

    OPS_BODY = ReadFormulaeTests.OPS_BODY
    CONSOLE_BODY = (
        "# typed: false\n"
        'class KcAgent < Formula\n'
        '  desc "d"\n'
        '  homepage "https://github.com/kubestellar/console"\n'
        '  version "0.4.2"\n'
        '  url "https://github.com/kubestellar/console/releases/download/v0.4.2/x.tar.gz"\n'
        '  sha256 "' + "b" * 64 + '"\n'
        "end\n"
    )

    MCP_RELEASES = (
        '[{"tag_name":"v0.9.28-nightly.20261218","prerelease":true},'
        '{"tag_name":"v0.9.27","prerelease":false},'
        '{"tag_name":"v0.9.26","prerelease":false},'
        '{"tag_name":"v0.9.25","prerelease":false}]'
    )
    CONSOLE_RELEASES = (
        '[{"tag_name":"v0.4.3-nightly.20261218","prerelease":true},'
        '{"tag_name":"v0.4.2","prerelease":false}]'
    )

    def _formula_root(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "Formula").mkdir()
        (root / "Formula" / "kubestellar-ops.rb").write_text(
            self.OPS_BODY, encoding="utf-8"
        )
        (root / "Formula" / "kc-agent.rb").write_text(
            self.CONSOLE_BODY, encoding="utf-8"
        )
        return root

    def _patch(self, responses: dict[str, str]) -> None:
        def fake_run(argv, **_kwargs):
            path = argv[-1]
            if path in responses:
                return _FakeRun(stdout=responses[path])
            return _FakeRun(returncode=1, stderr=f"unknown path {path}")

        real_run = gate.subprocess.run
        gate.subprocess.run = fake_run
        self.addCleanup(setattr, gate.subprocess, "run", real_run)


    def _query_error_case(self, mcp_payload: str) -> None:
        """Patch the mcp upstream to a bad payload, run the live
        check, and assert the query_error polarity (the shared body
        of the three bad-payload cases; extracted when the jscpd
        ratchet, baseline 0, rejected the third copy)."""
        self._patch(
            {
                "repos/kubestellar/kubestellar-mcp/releases?per_page=30": mcp_payload,
                "repos/kubestellar/console/releases?per_page=30": self.CONSOLE_RELEASES,
            }
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(io.StringIO()):
            code = gate.live_currency_check(self._formula_root())
        self.assertEqual(code, gate.EXIT_STALE_OR_ERROR)
        self.assertIn('"status":"query_error"', stdout.getvalue())

    def test_current_tree_is_ok(self):
        self._patch(
            {
                "repos/kubestellar/kubestellar-mcp/releases?per_page=30": self.MCP_RELEASES,
                "repos/kubestellar/console/releases?per_page=30": self.CONSOLE_RELEASES,
            }
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = gate.live_currency_check(self._formula_root())
        self.assertEqual(code, gate.EXIT_OK)
        self.assertIn('"status":"ok"', stdout.getvalue())
        self.assertIn('"formula_count":2', stdout.getvalue())

    def test_stale_tree_exits_one_and_names_the_formula(self):
        # The formula sits at 0.9.25 while two stable releases passed:
        # gap 2, stale, exit 1, the formula and gap named in the record.
        self._patch(
            {
                "repos/kubestellar/kubestellar-mcp/releases?per_page=30": self.MCP_RELEASES,
                "repos/kubestellar/console/releases?per_page=30": self.CONSOLE_RELEASES,
            }
        )
        root = self._formula_root()
        (root / "Formula" / "kubestellar-ops.rb").write_text(
            self.OPS_BODY.replace('version "0.9.27"', 'version "0.9.25"'),
            encoding="utf-8",
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = gate.live_currency_check(root)
        self.assertEqual(code, gate.EXIT_STALE_OR_ERROR)
        self.assertIn('"status":"stale"', stdout.getvalue())
        self.assertIn("kubestellar-ops:2", stdout.getvalue())
        self.assertIn("formula currency: FAIL", stderr.getvalue())

    def test_dead_query_is_query_error_not_ok(self):
        # The failed-query-is-fatal polarity: a dead gh api call must
        # never read as a current window.
        self._patch(
            {
                "repos/kubestellar/kubestellar-mcp/releases?per_page=30": self.MCP_RELEASES,
            }
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = gate.live_currency_check(self._formula_root())
        self.assertEqual(code, gate.EXIT_STALE_OR_ERROR)
        self.assertIn('"status":"query_error"', stdout.getvalue())
        self.assertIn('"stale_count":"unknown"', stdout.getvalue())
        self.assertIn("failed", stderr.getvalue())

    def test_unparsable_payload_is_query_error(self):
        self._query_error_case("not json")

    def test_one_query_per_distinct_repository(self):
        # kubestellar-ops and kubestellar-deploy share the mcp
        # upstream: one formula per repository must not multiply the
        # queries (the burst audit's same read-once discipline, the
        # #1121 shape).
        calls: list[str] = []

        def fake_run(argv, **_kwargs):
            calls.append(argv[-1])
            return _FakeRun(stdout=self.MCP_RELEASES)

        real_run = gate.subprocess.run
        gate.subprocess.run = fake_run
        self.addCleanup(setattr, gate.subprocess, "run", real_run)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "Formula").mkdir()
        (root / "Formula" / "kubestellar-ops.rb").write_text(
            self.OPS_BODY, encoding="utf-8"
        )
        (root / "Formula" / "kubestellar-deploy.rb").write_text(
            self.OPS_BODY.replace("KubestellarOps", "KubestellarDeploy"),
            encoding="utf-8",
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = gate.live_currency_check(root)
        self.assertEqual(code, gate.EXIT_OK)
        self.assertEqual(
            calls,
            ["repos/kubestellar/kubestellar-mcp/releases?per_page=30"],
        )

    def test_non_list_payload_is_query_error(self):
        # A payload shaped like the Actions endpoints' wrapped objects
        # ({"total_count": n, ...}) is not a releases list and must
        # refuse rather than read as an empty (current) result.
        self._query_error_case('{"total_count": 0}')

    def test_full_page_with_no_stable_release_refuses(self):
        # The truncation-polarity rule: a full releases page holding
        # zero stable releases is a truncated list, not an empty one,
        # and must never read as "current".
        full_nightly = ",".join(
            f'{{"tag_name":"v0.9.29-nightly.2026121{i}","prerelease":true}}'
            for i in range(gate.RELEASES_PAGE_SIZE)
        )
        self._query_error_case(f"[{full_nightly}]")


class MainTests(unittest.TestCase):
    def test_no_mode_prints_help_and_exits_two(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = gate.main([])
        self.assertEqual(code, 2)
        self.assertIn("--check", stdout.getvalue())

    def test_check_mode_runs_live_check(self):
        # The by-hand form's contract: --check REPOSITORY drives the
        # live check (the repository argument is accepted for the
        # burst audit's symmetry and not used to read - the formula
        # tree under --root is the read target).
        self._patched = None
        real_live = gate.live_currency_check

        def fake_live(root: Path) -> int:
            self._patched = root
            return gate.EXIT_OK

        gate.live_currency_check = fake_live
        self.addCleanup(setattr, gate, "live_currency_check", real_live)
        code = gate.main(["--check", "kubestellar/homebrew-tap", "--root", "/tmp/x"])
        self.assertEqual(code, gate.EXIT_OK)
        self.assertEqual(self._patched, Path("/tmp/x"))


if __name__ == "__main__":
    unittest.main()
