#!/usr/bin/env python3
"""Gate: a workflow's ``paths:`` filter must cover every file it depends on.

For every ``.github/workflows/*.yml`` that declares a ``paths:`` filter on
``push`` or ``pull_request``, this script collects the repository files the
workflow depends on and fails if any of them would not re-trigger it:

* the workflow file itself;
* every ``scripts/…`` / ``.github/…`` file the workflow names (``run:``
  lines, ``uses: ./…`` local actions);
* top-level config files it names (``.coveragerc``, ``requirements-dev.txt``,
  ``jscpd-baseline.json``, …);
* one level of transitive dependencies: ``lib_*.sh`` sourced by a referenced
  shell script, local ``scripts/*.py`` modules imported by a referenced
  Python script, ``scripts/*.py`` helpers a referenced shell script shells
  out to, and sibling ``scripts/*.mjs`` modules a referenced ``.mjs``
  imports.

A PR that edits only a delegated helper script must still run the CI that
exercises it (kubestellar/homebrew-tap#539, #566, #790). No third-party YAML
parser is needed: the extraction is line-based and deliberately conservative
(a token only counts when it names a file that exists in the checkout).

The two cross-language edge classes were added in kubestellar/homebrew-tap#830,
after the gate reported "OK" while two real trigger gaps were live on ``main``:
``brew-ci.yml`` ran ``verify_release_artifacts.sh``, whose shell-out
``"$PYTHON" "$REPO_ROOT/scripts/formula_parser.py" --triples`` was invisible
to the gate (so a PR touching only ``formula_parser.py`` skipped Homebrew CI's
artifact verification), and ``validate-formulae.yml`` ran
``jscpd-ratchet.mjs``, whose ``import … from './lib_emit_summary.mjs'`` was
equally invisible. Same regression class as #539/#566/#790, resurfacing
through dependency classes the gate did not model.

Usage: ``python3 scripts/check_workflow_paths.py [--root DIR]``

A second gate shares this module (same extraction helpers, same
conservative line-based parsing): ``--pr-filter-parity``. The two
workflows with a PR-time ``detect-changes`` job (``brew-ci.yml``,
``validate-formulae.yml``) each maintain the *same* list of
PR-relevant paths in two places — the ``on.push.paths`` filter that
decides whether a push to ``main`` re-runs the workflow, and the
``dorny/paths-filter`` ``filters: |`` block whose ``any`` output the
``detect-changes`` job uses to decide whether the main job runs on a
``pull_request``. Nothing keeps the two copies in sync: the gap
already fired twice (``#722`` grew ``push.paths`` without the dorny
list, and ``#731`` had to file the same two entries again for the
dorny half; ``#730``/#731's close left the lists equal only because a
human remembered). ``--pr-filter-parity`` fails while the two lists in
one workflow disagree, naming each side's extra entries, so the next
one-sided edit fails CI on its own PR instead of silently skipping
the PR-side gate (#866). The comparison is set-based: order and
duplicates within one list do not matter, only membership.

Usage: ``python3 scripts/check_workflow_paths.py --pr-filter-parity [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

WORKFLOW_DIR = ".github/workflows"
SCRIPTS_DIR = "scripts"
TRIGGERS = ("push", "pull_request")

# The PR-side filter this gate's parity mode compares against
# ``on.push.paths``: the dorny/paths-filter action's ``filters: |``
# block, whose ``any`` list gates the main job on ``pull_request``.
PATHS_FILTER_ACTION = "dorny/paths-filter"

PATHS_LINE_RE = re.compile(r"^(\s*)paths:\s*$")
LIST_ITEM_RE = re.compile(r"""^(\s*)-\s*['"]?([^'"#]+?)['"]?\s*(?:#.*)?$""")
KEY_LINE_RE = re.compile(r"^(\s*)([A-Za-z_][\w-]*):")
# Repo-relative paths a workflow may invoke or read.
REPO_PATH_RE = re.compile(r"(?<![\w/.-])(?:\./)?((?:\.github/[\w-]+|scripts)/[\w./-]+)")
# Root-level config files a workflow may read (`.coveragerc`, `foo.json`, …).
ROOT_FILE_RE = re.compile(
    r"(?<![\w/.-])(\.?[\w-]+(?:\.(?:txt|json|in|toml|cfg|ini|yml|yaml)|rc))(?![\w/.-])"
)
COMMENT_RE = re.compile(r"(^|\s)#.*$", re.M)
LIB_SOURCE_RE = re.compile(r"\b(lib_\w+\.sh)\b")
PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+(\w+)\s+import|import\s+(\w+))", re.M)
# A `scripts/…py` token a shell script executes. REPO_PATH_RE cannot be
# reused here: its `(?<![\w/.-])` lookbehind keeps workflow-body prose
# honest, but the live instance of this edge spells the path as
# `"$REPO_ROOT/scripts/formula_parser.py"` (#830), where the `/` before
# `scripts` fails that lookbehind. This pattern only rejects glued tokens
# (`fooscripts/x.py`); comment lines are stripped before the scan and a
# candidate only counts when it exists in the checkout, so prose in a
# stripped comment or a path to a missing file cannot create an edge.
SH_PY_PATH_RE = re.compile(r"(?<![\w-])(?:\./)?(scripts/[\w./-]+\.py)\b")
# `import … from '…'` / `require('…')` specifiers in a scripts/*.mjs file.
# Only relative `.mjs` specifiers are captured; `node:*` builtins and
# package names never end in `.mjs`, so the existence filter in
# transitive_deps() is what rejects the rest.
MJS_SPECIFIER_RE = re.compile(
    r"""(?:\bfrom\s+|\brequire\s*\(\s*)['"]([^'"]+\.mjs)['"]"""
)


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a GitHub path-filter glob into a regex.

    ``**`` matches any characters including ``/``; ``*`` and ``?`` do not
    cross a path separator — the same rules GitHub applies to ``paths:``.
    """
    out = []
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        if c == "*":
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def path_covered(path: str, patterns: list[str]) -> bool:
    """True when ``path`` matches the filter list (honouring ``!`` negations)."""
    covered = False
    for pattern in patterns:
        negate = pattern.startswith("!")
        regex = glob_to_regex(pattern[1:] if negate else pattern)
        if regex.match(path):
            covered = not negate
    return covered


def parse_path_filters(text: str) -> dict[str, list[str]]:
    """Return ``{trigger: [patterns]}`` for each ``paths:`` block under ``on:``.

    The owning trigger is the nearest preceding key with a shallower indent
    than the ``paths:`` line.
    """
    lines = text.splitlines()
    filters: dict[str, list[str]] = {}
    for idx, line in enumerate(lines):
        m = PATHS_LINE_RE.match(line)
        if not m:
            continue
        indent = len(m.group(1))
        trigger = None
        for prev in reversed(lines[:idx]):
            km = KEY_LINE_RE.match(prev)
            if km and len(km.group(1)) < indent:
                trigger = km.group(2)
                break
        if trigger not in TRIGGERS:
            continue
        items: list[str] = []
        for nxt in lines[idx + 1 :]:
            im = LIST_ITEM_RE.match(nxt)
            if not im or len(im.group(1)) < indent:
                break
            items.append(im.group(2).strip())
        filters[trigger] = items
    return filters


def _existing(root: Path, candidates: set[str]) -> set[str]:
    found = set()
    for rel in candidates:
        rel = rel.rstrip("/.")
        target = root / rel
        if target.is_file():
            found.add(rel)
        elif target.is_dir():
            # A local action directory: any file under it should re-trigger.
            found.add(rel + "/")
    return found


def _mjs_import_deps(rel: str, specifiers: set[str]) -> set[str]:
    """Resolve ``.mjs`` import specifiers to repo-relative ``scripts/`` paths.

    ``'./x.mjs'``, ``'../x.mjs'`` and bare ``'x.mjs'`` specifiers resolve
    relative to the importing file's directory; only paths that normalize to
    something under ``scripts/`` are kept (an ``.mjs`` outside ``scripts/``
    cannot be a gate target anyway, and a specifier that escapes the repo
    root normalizes to a ``../`` path that is dropped here). Node builtins
    never match MJS_SPECIFIER_RE (only ``.mjs``-suffixed specifiers are
    collected), and anything that does not exist in the checkout is dropped
    by the caller.
    """
    base = os.path.dirname(rel)
    deps: set[str] = set()
    for spec in specifiers:
        # Pure string arithmetic (normpath), never a real-path resolve: the
        # caller owns the "only counts when it exists" rule.
        resolved = os.path.normpath(os.path.join(base, spec))
        if resolved.startswith(SCRIPTS_DIR + "/"):
            deps.add(resolved)
    return deps


def transitive_deps(root: Path, rel: str) -> set[str]:
    """Direct helpers a referenced script pulls in (one level only)."""
    deps: set[str] = set()
    target = root / rel
    if target.is_dir():
        # A referenced directory (a per-mode split's mode directory, #1077)
        # is not a script: it has no helpers of its own to walk, and reading
        # it as a file would crash the gate. Its contents are covered by the
        # workflow's own paths filter as a directory probe.
        return deps
    body = target.read_text(encoding="utf-8", errors="replace")
    if rel.endswith(".sh"):
        deps.update(f"{SCRIPTS_DIR}/{name}" for name in LIB_SOURCE_RE.findall(body))
        # A shell-out like `"$PYTHON" "$REPO_ROOT/scripts/x.py"` (#830).
        # Comment lines must not count (a `# ... scripts/foo.py` mention in
        # prose is not a shell-out), so strip them the same way the
        # workflow-body scan in referenced_files() does.
        code = COMMENT_RE.sub(r"\1", body)
        deps.update(SH_PY_PATH_RE.findall(code))
    elif rel.endswith(".py"):
        for a, b in PY_IMPORT_RE.findall(body):
            deps.add(f"{SCRIPTS_DIR}/{a or b}.py")
    elif rel.endswith(".mjs"):
        # `import ... from './x.mjs'` / `require('./x.mjs')` (#830): resolve
        # the specifier against the importing file's directory.
        deps |= _mjs_import_deps(rel, set(MJS_SPECIFIER_RE.findall(body)))
    return {d for d in deps if (root / d).is_file() and d != rel}


def referenced_files(root: Path, workflow_rel: str, text: str) -> set[str]:
    """Files ``workflow_rel`` depends on, including itself."""
    text = COMMENT_RE.sub(r"\1", text)
    refs = _existing(root, set(REPO_PATH_RE.findall(text)))
    refs |= _existing(root, {t for t in ROOT_FILE_RE.findall(text) if "/" not in t})
    for rel in list(refs):
        if rel.startswith(SCRIPTS_DIR + "/"):
            refs |= transitive_deps(root, rel)
    refs.add(workflow_rel)
    return refs


def check_workflow(root: Path, workflow_rel: str) -> list[str]:
    """Return human-readable violations for one workflow (empty = clean)."""
    text = (root / workflow_rel).read_text(encoding="utf-8")
    filters = parse_path_filters(text)
    if not filters:
        return []
    violations = []
    for rel in sorted(referenced_files(root, workflow_rel, text)):
        probe = rel + "action.yml" if rel.endswith("/") else rel
        for trigger, patterns in sorted(filters.items()):
            if not path_covered(probe, patterns):
                violations.append(f"{workflow_rel}: {trigger}.paths does not cover {rel}")
    return violations


def check_all(root: Path) -> list[str]:
    violations: list[str] = []
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        violations.extend(check_workflow(root, os.path.relpath(path, root)))
    return violations


def _dorny_filter_list(text: str) -> list[str] | None:
    """Return the ``filters: |`` ``any:`` list of a dorny/paths-filter block.

    ``None`` when the workflow does not call the action or its filter
    block carries no ``any:`` list (an action call with a differently
    named filter is not the PR-gating shape this gate compares; a
    missing ``any:`` output would break the workflow's own
    ``detect-changes`` consumer before parity could matter).

    Entries may be quoted or unquoted (both are valid YAML for this
    action's filter values), so the block scan accepts either form and
    the whole ``any:`` run is compared: a silently partial read of a
    mixed list would itself be a parity blind spot, the exact drift
    class this gate exists to catch.
    """
    if PATHS_FILTER_ACTION not in text:
        return None
    block = re.search(
        r"^\s*filters:\s*\|\s*\n\s*any:\s*\n((?:\s+-\s+['\"]?[^'\"\n]+['\"]?\s*\n)+)",
        text,
        re.MULTILINE,
    )
    if block is None:
        return None
    # Anchored on the trailing newline (not $) so every list line in the
    # block matches, not just the final one.
    return [
        entry.strip().strip("'\"")
        for entry in re.findall(r"-\s+(['\"]?[^'\"\n]+['\"]?)\s*\n", block.group(1))
    ]


def check_pr_filter_parity(root: Path) -> list[str]:
    """Violations where a workflow's dorny list and ``push.paths`` disagree.

    Both lists answer the same question — "which files make this
    workflow's main job relevant?" — for two different events (push to
    ``main`` vs. ``pull_request``), so they are maintained as two
    hand-synced copies. This check fails while the copies disagree,
    naming each side's extra entries (sorted) so the fix is a one-sided
    copy, never a re-derivation.
    """
    violations: list[str] = []
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        rel = os.path.relpath(path, root)
        text = path.read_text(encoding="utf-8")
        dorny = _dorny_filter_list(text)
        if dorny is None:
            continue
        push = parse_path_filters(text).get("push", [])
        dorny_only = sorted(set(dorny) - set(push))
        push_only = sorted(set(push) - set(dorny))
        for entry in dorny_only:
            violations.append(
                f"{rel}: detect-changes paths-filter lists {entry}, but "
                "on.push.paths does not: a PR touching it runs this "
                "workflow while a push to main does not (or the push "
                "filter forgot it). Copy the entry to the missing list."
            )
        for entry in push_only:
            violations.append(
                f"{rel}: on.push.paths lists {entry}, but the "
                "detect-changes paths-filter does not: a PR touching only "
                "it skips this workflow's main job (the #731 shape). Copy "
                "the entry to the dorny filters block."
            )
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    parser.add_argument(
        "--pr-filter-parity",
        action="store_true",
        help=(
            "check the dorny/paths-filter list equals on.push.paths in "
            "every workflow that uses the action, instead of the "
            "coverage gate"
        ),
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if args.pr_filter_parity:
        banner = "workflow PR-filter parity gate"
        violations = check_pr_filter_parity(root)
        remedy = (
            "\nKeep the detect-changes paths-filter and on.push.paths identical "
            "in each workflow: they gate the same job for PRs and main pushes."
        )
    else:
        banner = "workflow path-filter gate"
        violations = check_all(root)
        remedy = (
            "\nAdd the missing files to the workflow's `paths:` filter(s) so a change "
            "to them re-runs the workflow."
        )
    if violations:
        print(f"{banner}: FAIL", file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        print(remedy, file=sys.stderr)
        return 1
    print(f"{banner}: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
