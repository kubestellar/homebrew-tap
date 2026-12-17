#!/usr/bin/env python3
"""Gate: workflow steps must bind every env var their invoked script modes require.

``scripts/workflow_failure_notify.sh`` and ``scripts/startup_failure_patrol.sh``
are mode-dispatched scripts whose modes read environment variables through
``require <VAR>`` and refuse (``missing required env var X``, exit 1) when one
is unset. A GitHub Actions step that invokes a mode supplies that environment
from its ``env:`` block plus its run-block ``export`` lines - and nothing
derives the one from the other. Two instances of the gap have fired in this
repository, both found only by a reddened scheduled run after merge (#982:
``GH_TOKEN`` missing on the canary-summary step's re-query; #983's run record:
``WEEKLY_FILE`` set by a shell loop but never exported before the
``weekly-stale`` query reddened all four iterations of the first scheduled
run). A third instance shows the class is not hypothetical, in the shape the
gate still catches: both liveness steps of ``alert-canary.yml`` invoke
``canary-body``/``patrol-canary-body``, whose ``require`` lists name
``GITHUB_SERVER_URL``/``GITHUB_RUN_ID`` with no binding in the step - vars the
GitHub Actions runner sets on every step, so that instance would not have
refused at run time, but nothing compared the modes' declared contracts
against the invoking steps' bindings until this gate, which finds the class at
PR time.

For every step of every workflow that invokes a mode of the two scripts, the
gate extracts the mode's ``require`` list (the scripts are line-structured:
``require`` calls sit inside each ``case`` arm, tracked depth-aware so a
nested ``case`` cannot end its arm early) and the step's supplied set (three
sources: ``env:`` block keys, run-block ``export`` names including multi-var
``export A B``, and the runner's always-present default env - see
``RUNNER_DEFAULT_ENV``), and fails on any required var in none of them. The
same line-based, conservative extraction discipline as
``scripts/check_workflow_timeouts.py`` (job timeouts),
``check_workflow_concurrency.py`` (push groups), ``check_workflow_action_pins.py``
(SHA pins) and ``check_workflow_paths.py`` (path filters); no YAML parser.

Deliberately in scope: only the vars the mode itself declares required. A var
the mode reads optionally (``${VAR:-default}``), or one the workflow sets for
``gh`` rather than the mode (``GH_TOKEN``), is the mode's own business - the
gate checks the script's declared contract, not its implementation detail.
``GH_TOKEN`` never appears in a ``require`` list, so token bindings stay
outside this gate (they are #982's class, pinned per-step by
``test_alert_canary_summary_weekly_step_wiring.py`` fact 1).

Usage: ``python3 scripts/check_workflow_mode_env.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from lib_workflow_steps import iter_workflow_steps

# The two mode-dispatched scripts whose modes declare env contracts through
# `require <VAR>`. Any future mode-dispatched script joins this list and its
# modes are covered with no other change.
MODE_SCRIPTS = (
    "scripts/workflow_failure_notify.sh",
    "scripts/startup_failure_patrol.sh",
)

# A mode arm header inside a script's `case "$mode" in` dispatch: two-space
# indent, a lowercase/hyphen mode name, then `)`. The unknown-mode `*)` arm
# is not a mode and carries no requires.
MODE_ARM_RE = re.compile(r"^  ([a-z][a-z0-9-]*)\)$")

# A nested `case ... in` opening a level deeper inside a mode arm: a
# `case` word on an indented line. Counting these makes the arm close
# depth-aware (see ARM_CLOSE_RE): only an `;;` that closes no nested case
# ends the mode arm, so a future nested case whose `;;` sits alone on its
# own line cannot silently truncate the arm's require extraction.
NESTED_CASE_OPEN_RE = re.compile(r"^\s+case\b")

# A nested case's `esac` closes one opened level. The standalone `esac` at
# column 0 belongs to the mode dispatch itself and never appears inside an
# arm, so it is not counted as a nested close.
NESTED_CASE_CLOSE_RE = re.compile(r"^\s+esac\b")

# An arm close: `;;` on an indented line. Depth-aware in mode_requires:
# one inside a nested case (depth > 0) closes the nested case, not the arm.
ARM_CLOSE_RE = re.compile(r"^\s+;;")

# `require VAR` inside a mode arm. The word boundary keeps a hypothetical
# `require_file` helper out.
REQUIRE_RE = re.compile(r"^\s*require ([A-Z_][A-Z0-9_]*)\b")

# The workflow-step walk (header split, display name) is
# ``lib_workflow_steps.iter_workflow_steps`` - the shared gate-family
# extractor this gate and the download-digest gate both import - not a
# local regex.

# An env binding inside a step: ten-space key under the step's `env:` block
# (steps sit at 6, their keys at 8, env-block entries at 10).
ENV_BINDING_RE = re.compile(r"^          ([A-Z_][A-Z0-9_]*):")

# An executed `export A B C` line (any non-comment line whose whole shape is
# an export of bare names). Comment lines are excluded by the caller.
EXPORT_RE = re.compile(r"^\s*export ((?:[A-Z_][A-Z0-9_]*)(?:\s+[A-Z_][A-Z0-9_]*)*)\s*$")

# The env var names the GitHub Actions runner sets on every step (the
# documented default environment, not the job's or step's own bindings).
# A mode that `require`s one of these never refuses at run time - the
# reviewer's false-positive finding on this gate's first cut, which flagged
# alert-canary.yml's two liveness steps for GITHUB_SERVER_URL/GITHUB_RUN_ID
# - so they count as always supplied. The list is only the names documented
# as set for every event and every runner type; event-shaped names
# (GITHUB_HEAD_REF exists only on pull_request, GITHUB_BASE_REF only on
# pull_request/pull_request_target, RUNNER_DEBUG only in debug runs) are
# deliberately absent, so treating one of those as always-present could
# mask a real missing binding for a differently-triggered workflow. A
# require outside this frozen set still reports.
RUNNER_DEFAULT_ENV = (
    "CI",
    "GITHUB_ACTIONS",
    "GITHUB_API_URL",
    "GITHUB_ENV",
    "GITHUB_EVENT_NAME",
    "GITHUB_EVENT_PATH",
    "GITHUB_GRAPHQL_URL",
    "GITHUB_JOB",
    "GITHUB_REF",
    "GITHUB_REF_NAME",
    "GITHUB_REPOSITORY",
    "GITHUB_REPOSITORY_OWNER",
    "GITHUB_RUN_ATTEMPT",
    "GITHUB_RUN_ID",
    "GITHUB_RUN_NUMBER",
    "GITHUB_SERVER_URL",
    "GITHUB_SHA",
    "GITHUB_WORKFLOW",
    "GITHUB_WORKFLOW_REF",
    "GITHUB_WORKFLOW_SHA",
    "GITHUB_WORKSPACE",
    "RUNNER_ARCH",
    "RUNNER_ENVIRONMENT",
    "RUNNER_NAME",
    "RUNNER_OS",
    "RUNNER_TEMP",
    "RUNNER_TOOL_CACHE",
)

# A mode invocation on an executed (non-comment) line:
# `<script> <mode>` with the script path anchored to whitespace or `$(`.
def _mode_invocation_res(script: str) -> re.Pattern[str]:
    return re.compile(
        r"(?:^|[;&|(`\s])" + re.escape(script) + r"\s+([a-z][a-z0-9-]*)\b"
    )


def mode_requires(script_text: str) -> dict[str, list[str]]:
    """Map each mode arm of a script to the env vars its ``require`` calls name.

    The dispatch is line-structured: an arm opens at ``  mode-name)`` and
    closes at the next ``;;`` that is not inside a nested ``case`` (depth
    0), so a nested case inside a mode arm - whose own ``;;`` may sit
    alone on its own line - cannot end the arm early and silently drop
    the requires after it. Requires outside any arm (none exist today)
    are ignored, and the ``*)`` unknown-mode arm is not a mode.
    """
    requires: dict[str, list[str]] = {}
    current: str | None = None
    depth = 0
    for line in script_text.splitlines():
        arm = MODE_ARM_RE.match(line)
        if arm:
            current = arm.group(1)
            requires[current] = []
            depth = 0
            continue
        if current is None:
            continue
        if NESTED_CASE_OPEN_RE.match(line):
            depth += 1
            continue
        if NESTED_CASE_CLOSE_RE.match(line):
            # Clamped, not guarded: a stray indented ``esac`` with no
            # matching open (malformed shell) must not push depth below
            # zero and wedge the arm open forever.
            depth = max(0, depth - 1)
            continue
        if depth == 0 and ARM_CLOSE_RE.match(line):
            current = None
            continue
        req = REQUIRE_RE.match(line)
        if req:
            requires[current].append(req.group(1))
    return requires


# A per-mode split dispatcher's delegation line, `. "${MODES_DIR}/<mode>.sh"`
# (homebrew-tap #1077, the console-marketplace #1386 shape): the arm body
# with its `require` calls lives in the sourced file.
_DELEGATION_RE = re.compile(
    r'^\s*\.\s+"\$\{MODES_DIR\}/([a-z0-9-]+)\.sh"', re.M
)

# The per-mode directory a split dispatcher's MODES_DIR points at, relative
# to the dispatch script's own directory.
_MODES_DIR_SUFFIX = "notify-modes"


def _mode_file_requires(
    root: Path, rel: str, script_text: str
) -> dict[str, list[str]] | None:
    """Required env vars per mode, read from a split's per-mode files.

    Returns ``None`` when the dispatcher inlines mode bodies (no
    ``${MODES_DIR}`` delegation lines), so the caller keeps the monolith
    arm walk; a dispatcher that delegates to a missing mode file fails
    loudly (the suites would fail too).
    """
    delegations = _DELEGATION_RE.findall(script_text)
    if not delegations:
        return None
    modes_dir = root / Path(rel).parent / _MODES_DIR_SUFFIX
    requires: dict[str, list[str]] = {}
    for mode in delegations:
        mode_file = modes_dir / f"{mode}.sh"
        if not mode_file.is_file():
            raise FileNotFoundError(
                f"{rel} delegates mode '{mode}' to {mode_file}, which does "
                "not exist (a mode file the dispatcher names must ship with "
                "the dispatcher)"
            )
        body = mode_file.read_text(encoding="utf-8")
        # A mode body is the arm's content de-indented one level: its
        # `require VAR` lines belong to the mode, comment lines do not.
        found: list[str] = []
        for line in body.splitlines():
            req = REQUIRE_RE.match(line)
            if req:
                found.append(req.group(1))
        requires[mode] = found
    return requires


def script_requires(root: Path) -> dict[str, dict[str, list[str]]]:
    """Every mode script's mode -> required env vars, keyed by invocation path."""
    out: dict[str, dict[str, list[str]]] = {}
    for rel in MODE_SCRIPTS:
        path = root / rel
        if path.exists():
            text = path.read_text(encoding="utf-8")
            file_requires = _mode_file_requires(root, rel, text)
            if file_requires is not None:
                out[rel] = file_requires
            else:
                out[rel] = mode_requires(text)
    return out


def step_supplies(step_text: str) -> set[str]:
    """The env var names a step makes available to the modes it invokes.

    Three sources: the step's ``env:`` block entries (ten-space indent
    under the step's eight-space keys), executed ``export A B`` lines in
    the run block, and the runner's default env (``RUNNER_DEFAULT_ENV``) -
    the documented variables GitHub Actions sets on every step, which a
    mode reading them can never be missing. Comment lines contribute
    nothing on either side.
    """
    supplied = set(RUNNER_DEFAULT_ENV)
    for line in step_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        envm = ENV_BINDING_RE.match(line)
        if envm:
            supplied.add(envm.group(1))
            continue
        expm = EXPORT_RE.match(line)
        if expm:
            supplied.update(expm.group(1).split())
    return supplied


def step_modes(step_text: str, requires_by_script: dict[str, dict[str, list[str]]]) -> list[str]:
    """Every mode this step invokes, as ``script mode`` strings (deduped, ordered)."""
    found: list[str] = []
    for line in step_text.splitlines():
        if line.strip().startswith("#"):
            continue
        for rel, modes in requires_by_script.items():
            for m in _mode_invocation_res(rel).findall(line):
                key = f"{rel} {m}"
                if key not in found:
                    found.append(key)
    return found


def missing_env_for_step(
    step_name: str,
    step_text: str,
    requires_by_script: dict[str, dict[str, list[str]]],
) -> list[tuple[str, str]]:
    """(mode, var) pairs the step invokes a mode for without supplying var."""
    problems: list[tuple[str, str]] = []
    supplied = step_supplies(step_text)
    for key in step_modes(step_text, requires_by_script):
        rel, mode = key.split(" ", 1)
        for var in requires_by_script.get(rel, {}).get(mode, []):
            if var not in supplied:
                problems.append((key, var))
    return problems


def check_all(root: Path) -> list[str]:
    """Human-readable violations for every workflow under root (empty = clean)."""
    requires_by_script = script_requires(root)
    violations: list[str] = []
    for path, step_name, body in iter_workflow_steps(root):
        for mode, var in missing_env_for_step(step_name, body, requires_by_script):
            violations.append(
                f"{os.path.relpath(path, root)}: step '{step_name}' invokes "
                f"'{mode}' but supplies no '{var}'"
            )
    return violations


_FAIL_GUIDANCE = (
    "Each listed step invokes a script mode whose `require` list names an "
    "env var the step neither binds in its env: block nor exports in its "
    "run block, and that is not in the runner's default env, so the mode "
    "refuses at run time (missing required env var) on the branch that "
    "reaches it. Add the binding to the step's env block (or export the "
    "var before the invocation). See issue #989 for the class record."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    violations = check_all(Path(parser.parse_args(argv).root).resolve())
    if violations:
        print("workflow mode-env gate: FAIL", file=sys.stderr)
        print(_FAIL_GUIDANCE, file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        return 1
    print("workflow mode-env gate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
