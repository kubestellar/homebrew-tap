#!/usr/bin/env python3
"""Parity test: the Node owner of the '<PREFIX>: {json}' CI summary
contract must produce byte-identical output to the Python owner.

scripts/lib_emit_summary.sh (bash, kubestellar/homebrew-tap#577) and
scripts/lib_emit_summary.py (Python, kubestellar/homebrew-tap#581) are
already held byte-identical by scripts/test_emit_summary_parity.py.
scripts/lib_emit_summary.mjs is the third owner, added for
scripts/jscpd-ratchet.mjs (the only Node gate in CI,
kubestellar/homebrew-tap#828): consumers grep ``*_SUMMARY:`` markers
across CI logs in all three languages with one regex, so a divergence
in key order, JSON separators, number/null typing, string escaping, or
the generic $GITHUB_STEP_SUMMARY table must fail here the same way.

Each case feeds the same prefix and ordered fields to:

  - Node: a subprocess that imports scripts/lib_emit_summary.mjs and
    prints formatSummaryLine() (wire) or writes the
    formatStepSummaryTable() bytes via emitCiSummary() with
    $GITHUB_STEP_SUMMARY pointed at a temp file,
  - Python: lib_emit_summary.format_summary_line() /
    format_step_summary_table(),

and asserts byte equality. The Node subprocess sets
``GITHUB_STEP_SUMMARY`` only for the table cases, so the wire line is
compared without any file side channel.
"""

import atexit
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import lib_emit_summary as les  # noqa: E402

NODE_LIB = SCRIPTS_DIR / "lib_emit_summary.mjs"

# (prefix, ordered fields) — mirrors the hazards the bash/Python parity
# suite covers (scripts/test_emit_summary_parity.py), plus the real
# JSCPD_RATCHET_SUMMARY record shape and Node-specific typing hazards.
#
# The number-hazard row is the one this suite once claimed to cover
# while omitting it (its comment named "negative zero, large integers
# Node would render in exponent form" but no CASES entry carried any):
# JSON.parse collapses 3.0 and 3 to one JS number, so the row is built
# only from values whose repr differs between the languages —
# exponent-form magnitudes (1e21 and up, 1e-7 and down, subnormals) and
# negative zero. Byte-identity on those is exactly the contract's
# "fixed-point decimal form" rule: the bash owner would type-infer a
# bare exponent token as a string. Positional-integral floats (3.0,
# 1e20, 1.5e16 — integral values < 1e21 whose JS String() is already
# positional) cannot be expressed through the json.dumps/JSON.parse
# channel this harness feeds the Node side, so the int/float rendering
# distinction for them is owned by scripts/test_lib_emit_summary.py's
# json_value() suite on the Python side and left out here on purpose.
CASES = [
    ("JSCPD_RATCHET_SUMMARY", {"status": "pass", "clones": 0, "baseline": 0, "jscpd_version": "5.4.2"}),
    ("JSCPD_RATCHET_SUMMARY", {"status": "fail", "clones": 8, "baseline": 5, "jscpd_version": "5.4.2"}),
    ("JSCPD_RATCHET_SUMMARY", {"status": "error", "clones": None, "baseline": None, "jscpd_version": "5.4.2"}),
    ("VALIDATE_FORMULAE_SUMMARY", {"status": "pass", "formula_count": 3, "error_count": 0}),
    ("BREW_CI_SUMMARY", {"status": "success", "os": "macos-14", "formula_count": 4, "installed_count": 4}),
    ("BREW_AUDIT_SUMMARY", {"status": "fail", "formula_count": 3, "warned_count": 1, "failed_formula": "kc-agent"}),
    ("T", {"forced": "123", "also": "null", "neg": -7, "dec": 2.5, "empty": ""}),
    ("T", {"tiny": 1e-7, "negzero": -0.0, "huge": 1e21, "midhuge": 1.5e21, "subnormal": 5e-324}),
    ("T", {"k": 'quote" back\\slash', "ctl": "a\tb\nc\rd\be\ff\x01g\x7f", "uni": "héllo ✅"}),
]

# A tiny driver written next to the lib under test (heredoc-free, so the
# parity harness itself stays readable). argv: <driver.mjs> <prefix> <json>.
# JSON.parse preserves key insertion order for string keys, so the ordered
# fields round-trip from Python to Node exactly.
DRIVER = SCRIPTS_DIR / "_lib_emit_summary_driver.mjs"
DRIVER_BODY = """import { formatSummaryLine, emitCiSummary } from './lib_emit_summary.mjs';
const [, , prefix, json] = process.argv;
const fields = JSON.parse(json);
if (process.env.DRIVER_MODE === 'table') {
  emitCiSummary(prefix, fields);
} else {
  process.stdout.write(formatSummaryLine(prefix, fields) + '\\n');
}
"""


def _driver():
    """Write (once) and return the subprocess driver next to the lib."""
    if not DRIVER.exists():
        DRIVER.write_text(DRIVER_BODY, encoding="utf-8")
    return DRIVER


def _clean_driver():
    """Remove the generated driver (registered as a test cleanup)."""
    DRIVER.unlink(missing_ok=True)


atexit.register(_clean_driver)


def _run_node_wire(prefix: str, fields: dict) -> str:
    """Print the Node formatter's wire line for the same fields."""
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
    proc = subprocess.run(
        ["node", str(_driver()), prefix, _stable_json(fields)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(SCRIPTS_DIR),
        check=True,
    )
    return proc.stdout


def _stable_json(fields: dict) -> str:
    """Serialize ordered fields preserving types and insertion order."""
    import json

    return json.dumps(fields)


def _run_node_table(prefix: str, fields: dict, step_summary: Path) -> str:
    """Run emitCiSummary() with $GITHUB_STEP_SUMMARY set; return file bytes."""
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
    env["GITHUB_STEP_SUMMARY"] = str(step_summary)
    env["DRIVER_MODE"] = "table"
    subprocess.run(
        ["node", str(_driver()), prefix, _stable_json(fields)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(SCRIPTS_DIR),
        check=True,
    )
    return step_summary.read_text(encoding="utf-8")


class TestWireLineParity(unittest.TestCase):
    def test_node_and_python_lines_are_byte_identical(self):
        for prefix, fields in CASES:
            with self.subTest(prefix=prefix, fields=fields):
                node_out = _run_node_wire(prefix, fields)
                py_line = les.format_summary_line(prefix, fields)
                self.assertEqual(node_out, py_line + "\n")


class TestStepSummaryTableParity(unittest.TestCase):
    def test_generic_table_matches_python_owner(self):
        prefix = "JSCPD_RATCHET_SUMMARY"
        fields = {"status": "fail", "clones": 8, "baseline": 5, "jscpd_version": "5.4.2"}
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".md") as f:
            path = Path(f.name)
        self.addCleanup(path.unlink)
        node_table = _run_node_table(prefix, fields, path)
        py_table = "\n".join(les.format_step_summary_table(prefix, fields)) + "\n"
        self.assertEqual(node_table, py_table)

    def test_table_with_no_fields_matches(self):
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".md") as f:
            path = Path(f.name)
        self.addCleanup(path.unlink)
        node_table = _run_node_table("T", {}, path)
        py_table = "\n".join(les.format_step_summary_table("T", {})) + "\n"
        self.assertEqual(node_table, py_table)

    def test_hostile_values_stay_parity_identical(self):
        # The strong markdown-escaping rule (#847, folded variant) must be
        # the SAME strength in the Node owner as in Python and bash: a
        # hostile value is escaped by both renderers byte-identically, so
        # the Node owner cannot fork back to pipe-only escaping while the
        # others carry the fix.
        prefix = "JSCPD_RATCHET_SUMMARY"
        fields = {
            "status": "pass",
            "note": "a`b [x](https://evil.example) <&> c|d",
            "jscpd_version": "5.4.2",
        }
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".md") as f:
            path = Path(f.name)
        self.addCleanup(path.unlink)
        node_table = _run_node_table(prefix, fields, path)
        py_table = "\n".join(les.format_step_summary_table(prefix, fields)) + "\n"
        self.assertEqual(node_table, py_table)
        self.assertNotIn("[x](https://evil.example)", node_table)
        self.assertNotIn("a`b", node_table)
        self.assertIn("a&#96;b &#91;x&#93;(https://evil.example) &lt;&amp;&gt; c\\|d", node_table)

    def test_trailing_newline_values_stay_parity_identical(self):
        # Values ending in a newline must render byte-identically in the
        # Node and Python owners (the bash owner's parity row lives in
        # scripts/test_emit_summary_parity.py): the bash owner's
        # command-substitution route strips trailing newlines, so the
        # Python/Node replace chains are the reference behaviour the bash
        # fix preserves. This row pins that neither twin drifts.
        for note in ("x\n", "a\nb\n\n", "`x`\n", "\n"):
            with self.subTest(note=note):
                fields = {"status": "pass", "note": note, "jscpd_version": "5.4.2"}
                with tempfile.NamedTemporaryFile("w", delete=False, suffix=".md") as f:
                    path = Path(f.name)
                self.addCleanup(path.unlink)
                node_table = _run_node_table("JSCPD_RATCHET_SUMMARY", fields, path)
                py_table = "\n".join(les.format_step_summary_table("JSCPD_RATCHET_SUMMARY", fields)) + "\n"
                self.assertEqual(node_table, py_table)
                expected_cell = note.replace("`", "&#96;")
                self.assertIn(f"| ✅ pass | {expected_cell} | 5.4.2 |", node_table)


if __name__ == "__main__":
    unittest.main()
