#!/usr/bin/env python3
r"""Gate: the tap's formulae must not silently fall behind upstream releases.

Issue kubestellar/homebrew-tap#1128 (strategist's channel-integrity
finding): this tap's monitoring is one-directional. The nightly-clobber
incident ("wrong content lands",
``docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md``) now
has its non-fatal WARN in ``scripts/validate_formulae.py``; the
opposite direction - an upstream stable release publishes and the
formula update never lands - had no detector at all. A failed
brew-publish leg in the upstream release workflow (expired
``HOMEBREW_TAP_TOKEN``, a GoReleaser error, a withheld-publish
misfire) reddens nothing anywhere: the release exists, the artifacts
exist, and every ``brew upgrade kubestellar/tap/<formula>`` quietly
serves the previous version - the postmortem's own detection findings
("the only detector was non-fatal and nothing escalated recurrence",
"the channel-integrity defect had no SLI", "detection without routing
to the fix owner is detection that does not close") restated for the
direction that never even had the WARN.

What this script does: for each formula in ``Formula/*.rb``, compare
its pinned ``version`` (read through ``scripts/formula_parser.py``,
the single owner of ``.rb`` parsing this repository mandates) against
its upstream repository's newest non-prerelease, non-nightly release,
queried through the read-only GitHub API (``gh api`` with the
workflow's existing token, the same ``subprocess.run`` touchpoint
``scripts/lib_burst_api_walk.py``'s ``_gh_api`` established). A
formula more than ``BEHIND_THRESHOLD`` stable releases behind (default
1, so the minutes-to-hours publish lag a same-day formula commit
shows never alarms) is the stale verdict.

Pure/live split, the ``check_burst_tracker_closes.py`` shape:

- pure (default in tests): ``classify_formula_currency(...)`` decides
  the verdict from versions and release lists the caller supplies,
  so the classification logic runs in CI on fixtures with no network;
- live: ``--check REPOSITORY`` reads the real releases and formulae.
  The wiring half is landed (PR #1140, issue #1139): the ``Check
  formula currency against upstream releases`` step of
  ``validate-formulae.yml``'s ``unit tests + drift check`` job runs
  the detector on the daily schedule and on every qualifying
  push/pull_request path. The by-hand form
  ``python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap``
  stays the between-schedules backstop, the same contract
  ``scan_summary.sh``'s wired half carries.

Output: one bounded ``FORMULA_CURRENCY_SUMMARY:`` record line via
``scripts/lib_emit_summary.py``'s ``emit_ci_summary`` (the Python
owner of the shared ``'<PREFIX>: {json}'`` wire contract), flat
fields only - the wire contract accepts str/int/float/None per key,
never a nested map, so the issue's proposed ``behind`` map is
rendered as the bounded summary string ``stale_list`` instead (the
stale formulae and their gaps, ``name:gap`` comma-joined, capped at
``STALE_LIST_CAP`` entries and the empty string on an all-current
run), beside the counts ``formula_count`` / ``stale_count`` /
``max_behind`` (the worst gap measured, ``unknown`` on a dead query -
never 0 - so an unmeasured window cannot read as a current one) and
``status`` (``ok`` / ``stale`` / ``query_error``). The formula set is
itself the record's bound: three names today, every name a real
``Formula/*.rb`` stem read at run time, never a pasted list (the #810
file_count:0 lesson). No exporter, no metrics backend, no external
data flow beyond the read-only API query the audit already makes.

Exit polarity, the failed-query-is-fatal rule every detector here
carries: ``ok`` exits 0 (the measured all-current state),
``stale`` exits 1 (a detected update-never-lands state - a WARN on
the record, not a gate regression, per the postmortem's
detect-and-record-first discipline the issue's decision text names),
and a dead or unparsable query exits 1 with ``status: query_error``
and every count the literal ``unknown`` - never 0 - so an unmeasured
window can never read as a current one (the same polarity
``PATROL_SUMMARY`` / ``CANARY_SUMMARY`` / ``AUDIT_SUMMARY`` keep).

Standard library only; discovered by ``unittest_summary.sh``'s
``test_*.py`` glob through this module's own test suite.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# Bare sibling imports, the coverage_gate.py convention for a
# workflow-invoked script: unittest discovery and the by-hand
# ``python3 scripts/check_formula_currency.py`` form both resolve them
# (discovery inserts scripts/ on sys.path; a directly-run script puts
# its own directory at sys.path[0]).
from formula_parser import VERSION_LINE_RE

# The record's marker (the '<PREFIX>:' every *_SUMMARY line carries).
SUMMARY_MARKER = "FORMULA_CURRENCY_SUMMARY"

# The upstream repository each formula publishes from, keyed by the
# formula's own ``homepage`` line (the GoReleaser-generated field every
# formula here carries, read at run time - a new formula whose homepage
# names an unknown upstream fails loudly below rather than being
# silently skipped, the loud-fallback rule every table here follows).
# Extend this map in the same change that lands a formula from a new
# upstream repository.
UPSTREAM_BY_HOMEPAGE = {
    "https://github.com/kubestellar/kubestellar-mcp": "kubestellar/kubestellar-mcp",
    "https://github.com/kubestellar/console": "kubestellar/console",
}

# Nightly tags carry the ``-nightly.<date>`` suffix the clobber
# postmortem's WARN regex (``NIGHTLY_VERSION_RE`` in
# validate_formulae.py) already names; a stable release is a non-
# prerelease whose tag does not.
NIGHTLY_TAG_RE = re.compile(r"-nightly\.\d+$")

# A release more than this many stable releases behind its upstream's
# newest is the stale verdict. Default 1: GoReleaser's brew publish
# lands within hours of the release (the git history the issue cites -
# every recent stable formula commit landed same-day), so a same-day
# gap of one is the publish lag, and a gap of two means yesterday's
# release also never landed - the first value that cannot be lag.
BEHIND_THRESHOLD = 1

# One page of releases per upstream is enough to hold every stable
# release between the tap's version and the newest (the mcp repository
# holds 6 non-prereleases in its newest 30 releases, nightly-dominated
# as both upstreams are). A full page exactly holding zero stable
# releases is refused below (the truncation-polarity rule the burst
# walk's page guards carry: a ceiling is never read as a complete
# list), so a pathological upstream fails loudly instead of reading
# as "current".
RELEASES_PAGE_SIZE = 30

# Cap on the stale_list string's members (the bounded-string rule the
# record family keeps: every string leg is a fixed-shape summary, not
# an unbounded dump; the free-text FAIL lines above the record carry
# the full detail). Three formulae today, so the cap binds only a
# future tap growth.
STALE_LIST_CAP = 10

# The exit statuses the run_cli contract documents.
EXIT_OK = 0
EXIT_STALE_OR_ERROR = 1

# The unknown-polarity literals: a dead query must never read as a
# measured clean state, so every count carries the literal string
# (rendered by the emitter as a JSON string, never a number).
UNKNOWN = "unknown"


def read_formula_versions(formula_dir: Path) -> dict[str, str]:
    """Return ``{stem: version}`` for every ``Formula/*.rb``.

    Reads through ``formula_parser.py``'s ``VERSION_LINE_RE`` (the
    shared stanza regex every other formula-reading script uses), so
    this module owns no parsing of its own. Raises ``RuntimeError``
    on a formula with no or multiple version lines - the malformed
    input is the drift ``validate_formulae.py`` exists to catch, and a
    currency check that silently skipped it would report the formula
    as current on a file the validator already reddens.
    """
    versions: dict[str, str] = {}
    for path in sorted(formula_dir.glob("*.rb")):
        text = path.read_text(encoding="utf-8")
        found = VERSION_LINE_RE.findall(text)
        if len(found) != 1:
            raise RuntimeError(
                f"{path.name}: expected exactly one version line, found {len(found)}"
            )
        versions[path.stem] = found[0]
    if not versions:
        raise RuntimeError(f"no .rb files found in {formula_dir}")
    return versions


def read_formula_homepages(formula_dir: Path) -> dict[str, str]:
    """Return ``{stem: homepage}`` for every ``Formula/*.rb``."""
    from formula_parser import HOMEPAGE_LINE_RE

    homepages: dict[str, str] = {}
    for path in sorted(formula_dir.glob("*.rb")):
        text = path.read_text(encoding="utf-8")
        found = HOMEPAGE_LINE_RE.findall(text)
        if len(found) != 1:
            raise RuntimeError(
                f"{path.name}: expected exactly one homepage line, found {len(found)}"
            )
        homepages[path.stem] = found[0]
    return homepages


def stable_release_tags(releases: list[dict]) -> list[str]:
    """Return the newest-first stable (non-prerelease, non-nightly) tags.

    Pure helper: the caller supplies the release payloads (live mode
    reads them through ``gh api``; tests supply fixtures), so the
    nightly/prerelease filter runs identically in both. Ordered
    newest-first as the API returns them; the gap arithmetic below
    depends on that order.
    """
    return [
        release["tag_name"]
        for release in releases
        if not release.get("prerelease", False)
        and not NIGHTLY_TAG_RE.search(release.get("tag_name", ""))
    ]


def version_to_number(version: str) -> tuple[int, ...]:
    """Split a dotted numeric version into a comparable tuple.

    Both upstreams tag releases ``v<major>.<minor>.<patch>`` and the
    formula ``version`` field carries the same numbers without the
    leading ``v`` (GoReleaser's own strip), so a tag and a version
    compare through this one function. A non-numeric component raises
    ``ValueError`` - the loud refusal the malformed-input contract
    keeps - rather than silently comparing unequal strings.
    """
    text = version.lstrip("v")
    # str.split(".") on any string yields at least one component,
    # so the digit guard below is also the empty-string guard: ""
    # splits to [""], which is not a digit and refuses.
    parts: list[int] = []
    for component in text.split("."):
        if not component.isdigit():
            raise ValueError(f"non-numeric version component in {version!r}")
        parts.append(int(component))
    return tuple(parts)


def release_gap(pinned: str, stable_tags: list[str]) -> int | None:
    """How many stable releases the pinned version sits behind the newest.

    ``None`` when the pinned version is not in ``stable_tags`` (a tag
    the upstream deleted, or a formula pinned to a nightly): the gap
    is not measurable against a list the version is not part of, and
    the caller refuses it loudly rather than reporting 0.
    """
    normalized = [tag.lstrip("v") for tag in stable_tags]
    if pinned not in normalized:
        return None
    return normalized.index(pinned)


def classify_formula_currency(
    versions: dict[str, str],
    upstreams: dict[str, list[str]],
    behind_threshold: int = BEHIND_THRESHOLD,
) -> dict[str, object]:
    """Pure verdict over the formulae and each upstream's stable tags.

    Returns the record's field set - ``{"status": "ok"|"stale",
    "formula_count": int, "stale_count": int, "max_behind": int,
    "stale_list": str}`` - decided from caller-supplied inputs so the
    tests run it on fixtures with no network. ``stale_list`` is the
    bounded ``name:gap`` summary string (empty on an all-current
    run); ``max_behind`` is the worst gap measured over every formula,
    stale or not, so a one-behind window (the publish lag the
    threshold absorbs) stays visible in the record without reddening
    it. A formula whose gap is ``None`` (unmeasurable) or whose
    upstream list is missing raises ``RuntimeError``: the caller must
    refuse the whole check rather than emit a record a consumer could
    read as current-with-gaps.
    """
    behind: dict[str, int] = {}
    for formula, version in sorted(versions.items()):
        if formula not in upstreams:
            raise RuntimeError(
                f"{formula}: no stable-release list supplied for its upstream"
            )
        gap = release_gap(version, upstreams[formula])
        if gap is None:
            raise RuntimeError(
                f"{formula}: pinned version {version} is not among its "
                f"upstream's stable releases {upstreams[formula][:5]}..."
            )
        behind[formula] = gap
    stale = {f: g for f, g in behind.items() if g > behind_threshold}
    stale_list = ",".join(f"{f}:{g}" for f, g in sorted(stale.items()))
    if len(stale) > STALE_LIST_CAP:
        stale_list = ",".join(
            f"{f}:{g}" for f, g in sorted(stale.items())[:STALE_LIST_CAP]
        ) + f",...+{len(stale) - STALE_LIST_CAP} more"
    return {
        "status": "stale" if stale else "ok",
        "formula_count": len(versions),
        "stale_count": len(stale),
        "max_behind": max(behind.values()) if behind else 0,
        "stale_list": stale_list,
    }


def _gh_releases(repository: str) -> list[dict]:
    """One page of the upstream's releases through the read-only API.

    The same ``subprocess.run`` touchpoint ``lib_burst_api_walk.py``'s
    ``_gh_api`` established: a non-zero exit raises so the live mode
    fails loudly on a dead query instead of reporting an empty
    (current) result - the failed-query-is-fatal polarity every
    detector in this repository carries. The truncation-polarity
    guard sits in :func:`live_currency_check`.
    """
    run = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repository}/releases?per_page={RELEASES_PAGE_SIZE}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        raise RuntimeError(
            f"gh api repos/{repository}/releases failed (exit {run.returncode}): "
            f"{run.stderr.strip()[:200]}"
        )
    try:
        payload = json.loads(run.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"gh api repos/{repository}/releases returned an unparsable "
            f"payload: {exc}"
        ) from exc
    if not isinstance(payload, list):
        raise RuntimeError(
            f"gh api repos/{repository}/releases returned a non-list payload"
        )
    return payload


def live_currency_check(root: Path) -> int:
    """Live mode: read the formulae and upstreams, emit, return exit code.

    Every read failure - a dead query, an unparsable payload, a full
    page with no stable release, a formula from an unknown upstream -
    emits the ``query_error`` record (counts the literal ``unknown``)
    and exits 1, so no unmeasured state can read as a current one.
    """
    from lib_emit_summary import emit_ci_summary

    formula_dir = root / "Formula"
    try:
        versions = read_formula_versions(formula_dir)
        homepages = read_formula_homepages(formula_dir)
        upstreams: dict[str, list[str]] = {}
        # One query per distinct upstream repository, not per formula:
        # kubestellar-ops and kubestellar-deploy publish from the same
        # release, and the mcp repository's releases endpoint answers
        # both formulas from one read.
        by_repository: dict[str, list[str]] = {}
        for formula, homepage in sorted(homepages.items()):
            repository = UPSTREAM_BY_HOMEPAGE.get(homepage)
            if repository is None:
                raise RuntimeError(
                    f"{formula}: homepage {homepage} names an upstream this "
                    "checker has no repository mapping for; extend "
                    "UPSTREAM_BY_HOMEPAGE in scripts/check_formula_currency.py "
                    "in the same change that lands the formula"
                )
            if repository not in by_repository:
                releases = _gh_releases(repository)
                if len(releases) >= RELEASES_PAGE_SIZE and not stable_release_tags(
                    releases
                ):
                    raise RuntimeError(
                        f"{repository}: a full releases page held no stable "
                        "release - the stable list is truncated, not empty "
                        "(raise RELEASES_PAGE_SIZE in scripts/"
                        "check_formula_currency.py)"
                    )
                by_repository[repository] = stable_release_tags(releases)
            upstreams[formula] = by_repository[repository]
        verdict = classify_formula_currency(versions, upstreams)
    except RuntimeError as exc:
        print(f"check_formula_currency: {exc}", file=sys.stderr)
        emit_ci_summary(
            SUMMARY_MARKER,
            {
                "status": "query_error",
                "formula_count": UNKNOWN,
                "stale_count": UNKNOWN,
                "max_behind": UNKNOWN,
                "stale_list": UNKNOWN,
            },
        )
        return EXIT_STALE_OR_ERROR

    record = emit_ci_summary(
        SUMMARY_MARKER,
        {
            "status": str(verdict["status"]),
            "formula_count": int(verdict["formula_count"]),  # type: ignore[arg-type]
            "stale_count": int(verdict["stale_count"]),  # type: ignore[arg-type]
            "max_behind": int(verdict["max_behind"]),  # type: ignore[arg-type]
            "stale_list": str(verdict["stale_list"]),
        },
    )
    if verdict["status"] == "stale":
        print(
            f"formula currency: FAIL - {verdict['stale_list']} more than "
            f"{BEHIND_THRESHOLD} stable release(s) behind its upstream; "
            "the publish leg it rode may never have landed "
            f"({record})",
            file=sys.stderr,
        )
        return EXIT_STALE_OR_ERROR
    print(f"formula currency: OK ({record})")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        metavar="REPOSITORY",
        help="live mode: compare every formula's version against its "
        "upstream's newest stable releases (owner/name; the argument "
        "names this tap, kept for the by-hand form's symmetry with the "
        "burst audit's --audit REPOSITORY)",
    )
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parent.parent),
        help="repository root (default: this script's parent's parent)",
    )
    args = parser.parse_args(argv)
    if not args.check:
        parser.print_help()
        return 2
    return live_currency_check(Path(args.root))


if __name__ == "__main__":
    sys.exit(main())
