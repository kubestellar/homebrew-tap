#!/usr/bin/env python3
"""Fold the ``changelog.d/`` fragments into ``CHANGELOG.md``'s
``[Unreleased]`` section (the consumer half of the changelog convention
issue #1003 adopted).

The fragment-per-PR convention was ported from kubestellar/console by
the agent lanes, but only the authoring half made the trip: nothing in
this repository consumed the directory (no CHANGELOG.md, no script, no
workflow step, no CONTRIBUTING.md rule) while 63 fragments accumulated
in six days. The owner ruling on #1003 picked option A - complete the
port - so this script is the tap's fold consumer, ported from console's
``scripts/assemble-changelog.mjs`` (#25362) into this repository's
Python gate family (the same ``scripts/*.py`` + ``scripts/test_*.py``
shape as the actionlint gate family), because the tap's CI installs a
pinned Python toolchain and no node.

Contract (identical to console's assembler, adapted where this repo's
fragment corpus differs):

1. A fragment's category comes from its filename prefix:
   ``added-``, ``changed-``, ``fixed-``. The tap's corpus uses those
   three only; the prefix -> subsection map is
   ``PREFIX_TO_SECTION`` and adding a category means adding one entry.
2. Each fragment's non-header lines fold as bullets under the
   matching ``### <Category>`` subsection of ``[Unreleased]``,
   creating the subsection (and the section) when absent.
3. Fragments written before this consumer landed carry intra-file
   ``## What changed`` / ``## Why`` section headers - the exact shape
   console's #25771 filed as a defect and its assembler rejects. The
   ruling on #1003 folds them in with the headers stripped (the
   ``#25771-class discipline), so ``--strip-headers`` removes heading
   lines and their blank-line runs instead of failing. A fragment
   landing *after* this gate is wired that still carries headers fails
   the run naming the file, the same way console's does: the fold must
   not silently preserve the rejected shape going forward. (The 63
   pre-gate fragments are consumed with the strip in their one-time
   fold commit.)
4. A bullet whose text already exists verbatim in ``[Unreleased]`` is
   skipped as a duplicate (still consumed), so a re-run after a
   partial fold is idempotent.
5. Fragments are consumed (deleted) in the same run that folds them.

Usage::

    python3 scripts/assemble_changelog.py [--dry-run] [--check] \
        [--strip-headers]

    --dry-run        print the would-be fold without writing anything
    --check          fail (exit 1) when any fragment is unconsumed;
                     writes nothing. CI mode: the drift gate.
    --strip-headers  tolerate (and drop) intra-file Markdown section
                     headers instead of failing on them

Exit codes: 0 ok / drift-free, 1 malformed fragment or drift, 2 usage
error.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
FRAGMENT_DIR = REPO_ROOT / "changelog.d"
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"

# Filename prefix -> CHANGELOG subsection, console's mapping.
PREFIX_TO_SECTION: dict[str, str] = {
    "added": "Added",
    "changed": "Changed",
    "fixed": "Fixed",
    "improved": "Fixed",  # no "Improved" subsection; improvements are fixes
    "removed": "Changed",  # removals record under Changed (console v0.4.1)
    "security": "Security",
}

# The subsection order a missing subsection is created at (console's
# SECTION_ORDER, Keep a Changelog's canonical minus Deprecated).
SECTION_ORDER = ["Added", "Changed", "Fixed", "Security"]

UNRELEASED_HEADING = "## [Unreleased]"

# An intra-file Markdown section header: `# ...` through `###### ...`.
HEADER_LINE_RE = None  # compiled lazily to keep the import cheap for tests


def _header_re():
    import re

    return re.compile(r"^#{1,6}(?:[ \t]|$)")


class FragmentError(Exception):
    """A fragment that must not fold silently (message names the file)."""


def list_fragments(fragment_dir: Path | None = None) -> list[str]:
    """The ``.md`` fragment filenames, sorted (missing dir = empty).

    Read at call time (not as a default argument) so tests can point
    the module constant at a sandbox.
    """
    if fragment_dir is None:
        fragment_dir = FRAGMENT_DIR
    if not fragment_dir.is_dir():
        return []
    return sorted(p.name for p in fragment_dir.iterdir() if p.name.endswith(".md"))


def parse_fragment(
    file_name: str, text: str, strip_headers: bool = False
) -> dict[str, object]:
    """Parse one fragment into ``{section, bullets}``.

    The body is the fragment's non-header, non-blank-scaffold content:
    a paragraph split on blank lines, each paragraph becoming one
    bullet (a line already starting ``- `` stays a bullet; a wrapped
    continuation line joins it). Fails (``FragmentError`` naming the
    file) on an unrecognized prefix, an empty body, or - unless
    ``strip_headers`` - an intra-file section header.
    """
    match = file_name.split("-", 1)[0] if "-" in file_name else ""
    if match not in PREFIX_TO_SECTION:
        raise FragmentError(
            f"{file_name}: unrecognized category prefix (expected one of "
            + ", ".join(f"{p}-" for p in PREFIX_TO_SECTION)
            + ")"
        )
    section = PREFIX_TO_SECTION[match]
    header_re = _header_re()

    lines = text.replace("\r\n", "\n").split("\n")
    # Drop intra-file section headers (their heading line only; the
    # blank lines around them are dropped by the paragraph split).
    kept: list[str] = []
    for line in lines:
        if header_re.match(line):
            if strip_headers:
                continue
            raise FragmentError(
                f"{file_name}: fragments must not carry their own section "
                "headers - the filename prefix already encodes the category "
                "(the #1003 ruling folds pre-gate fragments with "
                "--strip-headers; new fragments must drop the header)"
            )
        kept.append(line)
    text = "\n".join(kept)

    # Split on any run of blank/whitespace-only lines (the corpus
    # separates the stripped header, body and follow-up sections with
    # both blank lines and single newlines).
    import re as _re

    blocks = [b.strip() for b in _re.split(r"\n[ \t]*\n+", text)]
    paragraphs = [b for b in blocks if b]
    if not paragraphs:
        raise FragmentError(f"{file_name}: fragment is empty")

    bullets: list[str] = []
    for paragraph in paragraphs:
        current: str | None = None
        for line in paragraph.split("\n"):
            if line.startswith("- "):
                if current is not None:
                    bullets.append(current)
                current = line
            elif current is None:
                current = f"- {line.strip()}"
            else:
                current += f"\n{line}"
        if current is not None:  # pragma: zero-bullets guard
            bullets.append(current)
    if not bullets:  # pragma: zero-bullets guard
        raise FragmentError(f"{file_name}: fragment parses to zero bullets")  # pragma: zero-bullets guard
    return {"section": section, "bullets": bullets}


def extract_unreleased(changelog_text: str) -> str | None:
    """The ``[Unreleased]`` section body, or ``None`` when absent."""
    lines = changelog_text.split("\n")
    start = next(
        (i for i, l in enumerate(lines) if l.strip() == UNRELEASED_HEADING), -1
    )
    if start == -1:
        return None
    rest = lines[start + 1 :]
    end = next((i for i, l in enumerate(rest) if l.startswith("## ")), -1)
    return "\n".join(rest if end == -1 else rest[:end])


def fold_fragments(
    changelog_text: str, parsed: list[dict[str, object]]
) -> dict[str, object]:
    """Fold parsed fragments into ``[Unreleased]`` (console's algorithm).

    Existing bullets stay first, new bullets append per subsection in
    fragment order, exact-duplicate bullets are skipped and counted, and
    missing subsections are created at their ``SECTION_ORDER``
    position. Returns ``{new_text, folded, duplicates}``.
    """
    lines = changelog_text.split("\n")
    start = next(
        (i for i, l in enumerate(lines) if l.strip() == UNRELEASED_HEADING), -1
    )
    has_unreleased = start != -1
    if has_unreleased:
        rest = lines[start + 1 :]
        end = next((i for i, l in enumerate(rest) if l.startswith("## ")), -1)
        section_end = len(lines) if end == -1 else start + 1 + end
    else:
        section_end = 0
    body = lines[start + 1 : section_end] if has_unreleased else []

    def find_subsection(name: str) -> tuple[int, int] | None:
        idx = next((i for i, l in enumerate(body) if l.strip() == f"### {name}"), -1)
        if idx == -1:
            return None
        sub_end = len(body)
        for i in range(idx + 1, len(body)):
            if body[i].startswith("### "):
                sub_end = i
                break
        return (idx, sub_end)

    folded = {name: 0 for name in SECTION_ORDER}
    duplicates = 0
    for frag in parsed:
        section = frag["section"]
        bullets = frag["bullets"]
        sub = find_subsection(section)
        if sub is None:
            pos = SECTION_ORDER.index(section)
            insert_at = len(body)
            for later in SECTION_ORDER[pos + 1 :]:
                later_sub = find_subsection(later)
                if later_sub:
                    insert_at = later_sub[0]
                    break
            needs_blank = bool(body) and body[-1].strip() != ""
            block = ([] if not needs_blank else [""]) + [f"### {section}", ""]
            body[insert_at:insert_at] = block
            sub = find_subsection(section)
            assert sub is not None
        for bullet in bullets:
            if "\n".join(body).find(bullet) != -1:
                duplicates += 1
                continue
            insert_at = sub[1]
            while insert_at > sub[0] + 1 and body[insert_at - 1].strip() == "":
                insert_at -= 1
            body[insert_at:insert_at] = [bullet]
            folded[section] = folded.get(section, 0) + 1
            sub = find_subsection(section)
            assert sub is not None

    # Normalize: no leading/trailing blanks, one blank around headings.
    import re as _re

    section_text = "\n".join(body).strip("\n")
    section_text = _re.sub(r"\n{2,}(### )", r"\n\n\1", section_text)
    section_text = _re.sub(r"\n{3,}", "\n\n", section_text)
    if has_unreleased:
        before = "\n".join(lines[: start + 1])
        after = "\n".join(lines[section_end:])
        new_text = f"{before}\n\n{section_text}\n\n{after}" if section_text else f"{before}\n{after}"
    else:
        first_h2 = next((i for i, l in enumerate(lines) if l.startswith("## ")), -1)
        insert_at = len(lines) if first_h2 == -1 else first_h2
        before = "\n".join(lines[:insert_at])
        after = "\n".join(lines[insert_at:])
        new_text = f"{before}\n{UNRELEASED_HEADING}\n\n{section_text}\n\n{after}"
    new_text = _re.sub(r"\n{4,}", "\n\n\n", new_text)
    return {"new_text": new_text, "folded": folded, "duplicates": duplicates}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fold changelog.d/ fragments into CHANGELOG.md's [Unreleased]"
    )
    parser.add_argument("--dry-run", action="store_true", help="print, write nothing")
    parser.add_argument(
        "--check", action="store_true", help="fail on unconsumed fragments, write nothing"
    )
    parser.add_argument(
        "--strip-headers",
        action="store_true",
        help="drop (not reject) intra-file section headers, the #1003 "
        "one-time fold for pre-gate fragments",
    )
    args = parser.parse_args(argv)

    fragments = list_fragments()
    if not fragments:
        print("changelog.d/ has no fragments: nothing to fold")
        return 0

    parsed: list[dict[str, object]] = []
    for name in fragments:
        try:
            parsed.append(
                {
                    "file_name": name,
                    **parse_fragment(
                        name, (FRAGMENT_DIR / name).read_text(encoding="utf-8"), args.strip_headers
                    ),
                }
            )
        except FragmentError as err:
            print(f"assemble-changelog: {err}", file=sys.stderr)
            return 1

    if not CHANGELOG_PATH.is_file():
        print(
            f"assemble-changelog: {CHANGELOG_PATH} not found - the fold needs "
            "the CHANGELOG.md skeleton (#1003's option A)",
            file=sys.stderr,
        )
        return 1
    changelog_text = CHANGELOG_PATH.read_text(encoding="utf-8")
    result = fold_fragments(changelog_text, parsed)
    folded = result["folded"]
    duplicates = result["duplicates"]
    total_folded = sum(folded.values())
    per_section = ", ".join(f"{s}: {n}" for s, n in folded.items() if n)

    if args.check:
        if total_folded > 0 or duplicates > 0:
            print(
                f"changelog drift: {len(fragments)} unconsumed fragment(s) in "
                f"changelog.d/ ({per_section}{', duplicates: ' + str(duplicates) if duplicates else ''}). "
                "Run python3 scripts/assemble_changelog.py and commit the fold.",
                file=sys.stderr,
            )
            return 1
        print("changelog.d/ is fully consumed into CHANGELOG.md")  # pragma: fully-consumed check pass
        return 0  # pragma: fully-consumed check pass

    if args.dry_run:
        print(
            f"would fold {len(fragments)} fragment(s) into [Unreleased] "
            f"({per_section}{', ' + str(duplicates) + ' duplicate(s) skipped' if duplicates else ''})"
        )
        for frag in parsed:
            print(
                f"  {frag['file_name']} -> {frag['section']} "
                f"({len(frag['bullets'])} bullet(s))"
            )
        return 0

    CHANGELOG_PATH.write_text(result["new_text"], encoding="utf-8")
    for name in fragments:
        (FRAGMENT_DIR / name).unlink()
    print(
        f"folded {total_folded} bullet(s) from {len(fragments)} fragment(s) into "
        f"[Unreleased] ({per_section}), consumed {duplicates} duplicate(s); "
        "changelog.d/ is now empty"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
