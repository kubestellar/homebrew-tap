#!/usr/bin/env python3
"""Gate: workflow steps must write every step output another step reads.

A GitHub Actions ``steps.<id>.outputs.<key>`` expression is a hand-off
between two steps of one job: the writing step must carry an ``id:`` and
``echo "<key>=..." >> "$GITHUB_OUTPUT"`` (or a ``printf`` of the same
shape) on an executed line, and the reading step's expression names the
same id and key. Nothing in the workflow runtime derives the one from
the other: a read of a key no step ever writes renders as the empty
string at run time, silently - GitHub Actions raises no error for it,
actionlint lints syntax not cross-step names, and every YAML-level test
still passes because the read is a well-formed expression naming
nothing. The failure mode is the dead hand-off the canary record's
history carries: ``alert-canary.yml``'s summary step has bound
``RUN_COUNT: ${{ steps.alert-liveness.outputs.run_count || 'unknown' }}``
since the #971 wiring landed (586d3ce, 2026-12-11), the alert-liveness
step has never written a ``run_count`` output, and the binding's
``|| 'unknown'`` fallback converts the missing output into a
plausible-looking value - so the hand-off is invisible in every record
the workflow emits. The same class fired the other way in #972/#978
(``PATROL_LIVENESS`` bound but never read) and #1019/#1028 (action legs
read by the mode but never written by the step): the wiring-doc drift
suites each pin one named hand-off by hand, one finding at a time.

This gate closes the class mechanically, the same discipline the sibling
workflow gates enforce for theirs (timeouts, concurrency, action pins,
path filters, mode env, download digests): walk every step of every
workflow, collect each step's ``id:`` and the output keys its executed
lines write to ``$GITHUB_OUTPUT``, collect every
``steps.<id>.outputs.<key>`` expression every step reads, and fail on
any read whose (id, key) pair no step of that workflow supplies.

Deliberately conservative, both directions:

- A write without ``id:`` reports only when some step reads that key
  from any id, because the write cannot be matched to its reader
  without the id. A write whose key no step reads under any id is NOT a
  violation (an output written for a future reader, or for the Actions
  UI, is not a dead read).
- A read of an id that exists but whose key the id's step never writes
  reports (the exact #971 shape).
- A read of an id no step declares reports, naming the id - a deleted
  or renamed step leaves its readers reading the empty string.
- Reads and writes are collected from executed (non-comment) lines
  only, the same filter the mode-env and download-digest gates apply:
  a ``# echo "key=..." >> "$GITHUB_OUTPUT"`` in a comment writes
  nothing at run time.
- Multi-line ``{ ... } >> "$GITHUB_OUTPUT"`` blocks count every
  ``echo "key=..."`` line between the opening brace and the closing
  ``} >> "$GITHUB_OUTPUT"`` line, the shape alert-canary.yml's weekly
  tally step carries.
- The **passthrough** write counts too: a step that captures a
  mode-dispatched script's stdout (``OUTPUT=$(scripts/
  workflow_failure_notify.sh check-existing-issue)``) and appends the
  variable to ``$GITHUB_OUTPUT`` (``printf '%s\n' "$OUTPUT" >> ...``)
  writes, at run time, every key the mode emits. The mode's own line
  contract (the literal ``printf 'exists=true\n'`` /
  ``printf 'issue_number=%s\n'`` lines of its case arm) is the
  machine-readable source for those keys, so the gate credits them the
  same depth-aware arm extraction ``check_workflow_mode_env.py`` uses
  for ``require`` lists. A mode arm that emits no literal ``key=``
  line credits nothing (the passthrough of such a mode is a dynamic
  write the gate cannot vouch for, and a read of it reports with the
  passthrough named).
- ``${{ env.NAME }}``, ``inputs.*`` and ``needs.*`` expressions are not
  step-output reads and are out of scope.

Same line-based, no-YAML-parser discipline as every gate in the family
(the shared ``lib_workflow_steps.iter_workflow_steps`` walk); the caller
owns what it extracts from each step body.

Usage: ``python3 scripts/check_workflow_step_outputs.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from lib_workflow_steps import iter_workflow_steps

# The mode-dispatched scripts whose stdout a step can passthrough to
# $GITHUB_OUTPUT. The same tuple check_workflow_mode_env.py walks for
# require lists; any future mode-dispatched script joins here and its
# passthrough writes are covered with no other change.
MODE_SCRIPTS = (
    "scripts/workflow_failure_notify.sh",
    "scripts/startup_failure_patrol.sh",
)

# A step's `id:` line: eight-space key under the six-space step bullet.
STEP_ID_RE = re.compile(r"^ {8}id: ([a-z0-9][a-z0-9-]*)$", re.M)

# An output write to $GITHUB_OUTPUT: `echo "key=..."` or
# `printf 'key=...'` on a line that also carries the redirection, or a
# line inside a `{ ... } >> "$GITHUB_OUTPUT"` block (collected by the
# block walker below). The key grammar is GitHub's own output-name
# grammar: letters, digits, `-` and `_`.
_ECHO_KEY_RE = re.compile(r"""(?:echo|printf)\s+["']([A-Za-z0-9_-]+)=""")

# The line that carries the redirection (single-line write, or the
# closing line of a multi-line block).
_REDIRECT_RE = re.compile(r">>\s*\"\$GITHUB_OUTPUT\"|>>\s*\$\{GITHUB_OUTPUT")

# A block write's opening `{` line (alone or trailing).
_BLOCK_OPEN_RE = re.compile(r"^\s*\{\s*$")

# A block write's closing `} >> "$GITHUB_OUTPUT"` line.
_BLOCK_CLOSE_RE = re.compile(r"^\s*\}\s*>>\s*\"\$GITHUB_OUTPUT\"")

# A step-output read: `steps.<id>.outputs.<key>` in any expression
# context (env value, if condition, with parameter, run body).
READ_RE = re.compile(r"steps\.([a-z0-9][a-z0-9-]*)\.outputs\.([A-Za-z0-9_-]+)")

# A passthrough capture: a shell variable assigned the stdout of a
# mode-dispatched script invocation (command substitution).
_CAPTURE_RE_TEMPLATE = (
    r"([A-Z_][A-Z0-9_]*)=\$\(\s*{script}\s+([a-z][a-z0-9-]*)\b"
)

# A passthrough write: the captured variable appended to
# $GITHUB_OUTPUT through any of the three shapes the tree carries
# (printf '%s\n' "$VAR", echo "$VAR", printf '%s' "$VAR").
_PASSTHROUGH_RE_TEMPLATE = r">(?:>)?\s*(?:\"\$\{?GITHUB_OUTPUT\}?\"|\$\{{GITHUB_OUTPUT[^)]*\}})"


def _passthrough_var_written(line: str) -> str | None:
    """The shell variable this line appends to ``$GITHUB_OUTPUT``.

    Matches ``printf '%s\\n' "$VAR" >> "$GITHUB_OUTPUT"`` and the
    ``echo "$VAR" >> ...`` sibling (any printf format string), so a
    passthrough of a captured mode stdout is recognized by its variable
    name alone. Returns None for the literal ``echo "key=..."`` writes
    (they carry no variable to resolve).
    """
    redirect = re.search(r">>\s*(?:\"\$\{?GITHUB_OUTPUT\}?\"|\$\{GITHUB_OUTPUT)", line)
    if not redirect:
        return None
    var = re.search(
        r"""(?:printf\s+'[^']*'\s+|echo\s+)"\$([A-Z_][A-Z0-9_]*)\"""", line
    )
    if var:
        return var.group(1)
    return None


def _mode_arm_keys(script_text: str) -> dict[str, set[str]]:
    """Map each mode arm of a script to the output keys it emits.

    The same line-structured, depth-aware arm walk
    ``check_workflow_mode_env.mode_requires`` uses (an arm opens at
    ``  mode-name)``, closes at the next ``;;`` not inside a nested
    ``case``), applied to the literal ``key=`` emission lines instead
    of the ``require`` calls: a ``printf 'exists=true\\n'`` or
    ``echo "count=$N"`` inside the arm credits the mode's readers with
    that key. A mode that emits no literal key line credits nothing.
    """
    arm_open = re.compile(r"^  ([a-z][a-z0-9-]*)\)$")
    nested_open = re.compile(r"^\s+case\b")
    nested_close = re.compile(r"^\s+esac\b")
    arm_close = re.compile(r"^\s+;;")
    keys: dict[str, set[str]] = {}
    current: str | None = None
    depth = 0
    for line in script_text.splitlines():
        arm = arm_open.match(line)
        if arm:
            current = arm.group(1)
            keys.setdefault(current, set())
            depth = 0
            continue
        if current is None:
            continue
        if nested_open.match(line):
            depth += 1
            continue
        if nested_close.match(line):
            depth = max(0, depth - 1)
            continue
        if depth == 0 and arm_close.match(line):
            current = None
            continue
        match = _EMIT_LINE_RE.search(line)
        if match:
            keys[current].add(match.group(1))
    return keys


# The literal key= emission line both walkers match (the monolith arm walk
# and the per-mode file walk share it, so a mode's keys cannot differ by
# which side of the split they were read from).
_EMIT_LINE_RE = re.compile(r"""(?:printf|echo)\s+["']([A-Za-z0-9_-]+)=""")


# A per-mode split dispatcher's delegation line, `. "${MODES_DIR}/<mode>.sh"`
# (homebrew-tap #1077, the console-marketplace #1386 shape): the arm body
# lives in the sourced file, so the emission lines must be read there.
_DELEGATION_RE = re.compile(r'^\s*\.\s+"\$\{MODES_DIR\}/([a-z0-9-]+)\.sh"', re.M)

# The per-mode directory a split dispatcher's MODES_DIR points at, relative
# to the dispatch script's own directory (``$(dirname ...)/notify-modes``).
_MODES_DIR_SUFFIX = "notify-modes"


def _mode_file_keys(
    root: Path, rel: str, script_text: str
) -> dict[str, set[str]] | None:
    """Keys emitted by a split dispatcher's per-mode files, by mode.

    Returns ``None`` when the dispatcher inlines mode bodies (no
    ``${MODES_DIR}`` delegation lines), so the caller keeps the
    monolith arm walk; a tree whose dispatcher delegates but whose
    mode file is missing fails loudly (it would fail the suites too).
    """
    delegations = _DELEGATION_RE.findall(script_text)
    if not delegations:
        return None
    modes_dir = root / Path(rel).parent / _MODES_DIR_SUFFIX
    keys: dict[str, set[str]] = {}
    for mode in delegations:
        mode_file = modes_dir / f"{mode}.sh"
        if not mode_file.is_file():
            raise FileNotFoundError(
                f"{rel} delegates mode '{mode}' to {mode_file}, which does "
                "not exist (a mode file the dispatcher names must ship with "
                "the dispatcher)"
            )
        body = mode_file.read_text(encoding="utf-8")
        # A mode body is the arm's content de-indented one level, with no
        # arm header of its own: every literal key= emission line in the
        # file belongs to the mode.
        found = set()
        for line in body.splitlines():
            if line.lstrip().startswith("#"):
                continue
            match = _EMIT_LINE_RE.search(line)
            if match:
                found.add(match.group(1))
        keys[mode] = found
    return keys


def script_mode_keys(root: Path) -> dict[str, dict[str, set[str]]]:
    """Every mode script's mode -> emitted output keys, by invocation path."""
    out: dict[str, dict[str, set[str]]] = {}
    for rel in MODE_SCRIPTS:
        path = root / rel
        if path.exists():
            text = path.read_text(encoding="utf-8")
            file_keys = _mode_file_keys(root, rel, text)
            if file_keys is not None:
                out[rel] = file_keys
            else:
                out[rel] = _mode_arm_keys(text)
    return out


def step_captures(
    step_text: str, mode_keys: dict[str, dict[str, set[str]]]
) -> dict[str, set[str]]:
    """Map each shell variable this step captures to the mode keys it holds.

    ``OUTPUT=$(scripts/workflow_failure_notify.sh check-existing-issue)``
    yields ``{"OUTPUT": {"exists", "issue_number"}}``. Only captures of
    the mode-dispatched scripts count (a capture of any other command
    is out of scope: the gate vouches for the mode scripts' line
    contracts, not for arbitrary command stdout).
    """
    captured: dict[str, set[str]] = {}
    for line in _executed_lines(step_text):
        for script, modes in mode_keys.items():
            pattern = re.compile(_CAPTURE_RE_TEMPLATE.format(script=re.escape(script)))
            match = pattern.search(line)
            if match and match.group(2) in modes:
                captured.setdefault(match.group(1), set()).update(modes[match.group(2)])
    return captured


def _executed_lines(step_text: str) -> list[str]:
    """The step body's lines with whole-line ``#`` comments dropped.

    The same filter the mode-env gate applies to env bindings and the
    download-digest gate applies to fetches and verifications: nothing
    executes a comment, so a write read off a comment line cannot clear
    a read, and a read in a comment reads nothing.
    """
    return [line for line in step_text.splitlines() if not line.strip().startswith("#")]


def step_output_writes(
    step_text: str,
    mode_keys: dict[str, dict[str, set[str]]] | None = None,
) -> set[str]:
    """The output keys this step writes to ``$GITHUB_OUTPUT``.

    Three shapes: the single-line write (``echo "key=..." >> ...`` on
    one line, the redirection on the same line), the multi-line block
    (``{`` opening, one ``echo "key=..."`` per line, ``} >> ...``
    closing), and the passthrough (a captured mode stdout appended
    through its variable, credited with the mode's emitted keys).
    Comment lines contribute nothing.
    """
    if mode_keys is None:
        mode_keys = {}
    keys: set[str] = set()
    lines = _executed_lines(step_text)
    captured = step_captures(step_text, mode_keys)
    in_block = False
    for line in lines:
        if in_block:
            if _BLOCK_CLOSE_RE.match(line):
                in_block = False
                continue
            match = _ECHO_KEY_RE.search(line)
            if match:
                keys.add(match.group(1))
            continue
        if _BLOCK_OPEN_RE.match(line):
            in_block = True
            continue
        if _REDIRECT_RE.search(line):
            match = _ECHO_KEY_RE.search(line)
            if match:
                keys.add(match.group(1))
                continue
            passthrough = _passthrough_var_written(line)
            if passthrough is not None:
                keys.update(captured.get(passthrough, set()))
    return keys


def step_output_reads(step_text: str) -> set[tuple[str, str]]:
    """The ``(id, key)`` pairs this step reads from step outputs."""
    return set(READ_RE.findall(step_text))


def check_all(root: Path) -> list[str]:
    """Human-readable violations for every workflow under root (empty = clean)."""
    mode_keys = script_mode_keys(root)
    # First pass: every workflow's id -> written keys, and id -> step
    # display name (for the missing-id message).
    writes_by_workflow: dict[Path, dict[str, set[str]]] = {}
    names_by_workflow: dict[Path, dict[str, str]] = {}
    for path, step_name, body in iter_workflow_steps(root):
        ids = STEP_ID_RE.findall(body)
        keys = step_output_writes(body, mode_keys)
        by_id = writes_by_workflow.setdefault(path, {})
        names = names_by_workflow.setdefault(path, {})
        for step_id in ids:
            names[step_id] = step_name
            by_id.setdefault(step_id, set()).update(keys)

    violations: list[str] = []
    # Second pass: every read must resolve to a declared id whose step
    # wrote the key.
    for path, step_name, body in iter_workflow_steps(root):
        by_id = writes_by_workflow.get(path, {})
        rel = os.path.relpath(path, root)
        for step_id, key in sorted(step_output_reads(body)):
            if step_id not in by_id:
                violations.append(
                    f"{rel}: step '{step_name}' reads "
                    f"steps.{step_id}.outputs.{key} but no step of that "
                    "workflow declares id "
                    f"'{step_id}' - a renamed or deleted step leaves the "
                    "read resolving to the empty string at run time"
                )
            elif key not in by_id[step_id]:
                writer = names_by_workflow.get(path, {}).get(step_id, step_id)
                violations.append(
                    f"{rel}: step '{step_name}' reads "
                    f"steps.{step_id}.outputs.{key} but the step with that "
                    f"id ('{writer}') never writes '{key}' to "
                    "$GITHUB_OUTPUT - the read resolves to the empty "
                    "string at run time (write it ahead of the exit it "
                    "must survive, and give the step its id if it lacks "
                    "one)"
                )
    return violations


_FAIL_GUIDANCE = (
    "Each listed step reads a steps.<id>.outputs.<key> expression whose "
    "key no step of that workflow writes to $GITHUB_OUTPUT (or whose id "
    "no step declares). GitHub Actions renders such a read as the empty "
    "string with no error, so an `|| 'default'` fallback silently "
    "converts the dead hand-off into a plausible-looking value. Add the "
    "write to the producing step (before the exit or gh call it must "
    "survive) and the id: key if it lacks one - do not delete the read "
    "to quiet the gate. See the gate family's runbook triage entry."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    violations = check_all(Path(parser.parse_args(argv).root).resolve())
    if violations:
        print("workflow step-output gate: FAIL", file=sys.stderr)
        print(_FAIL_GUIDANCE, file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        return 1
    print("workflow step-output gate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
