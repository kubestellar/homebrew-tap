#!/usr/bin/env python3
"""Gate: the canary-summary record's leg set is derived, not hand-copied.

``scripts/notify-modes/canary-summary.sh`` assembles the ``CANARY_SUMMARY``
record from per-leg bindings that every leg landing must thread through four
hand-maintained sites, none derived from the others:

1. the mode's ``${LEG:-unknown}`` reads (plus their guard blocks),
2. the ``emit_ci_summary CANARY_SUMMARY`` key list,
3. the ``Emit canary CI-observability summary`` step's ``env:`` map in
   ``.github/workflows/alert-canary.yml``,
4. the per-leg wiring drift suites
   (``test_canary_summary_<leg>_wiring_doc_drift.py``, one per leg family,
   each carrying a hand-set wiring constant).

The landed history shows the half-landing shape the lockstep allows: #1019/
#1020 and #1028/#1029 (action legs script-side with the workflow half
unwired), #978 (``PATROL_LIVENESS`` bound but never read), and the
event-caller legs landing record-side first (#1111) with the wiring a PR
later (#1112). ``check_workflow_mode_env.py`` is deliberately out of scope
for this case (it checks only ``require``-declared vars; every
canary-summary leg is an optional-default leg), and the duplication ratchet
cannot see the hand-copied suites (under the minTokens/minLines bars), so
until this gate nothing compared the four sites.

What this gate checks, in both directions (issue #1117, applying the
console-kb#4315 ruling - the same drift-gate class as console #25916):

- **Mode legs -> record keys**: every ``${VAR:-unknown}`` leg the mode reads
  appears in the ``emit_ci_summary CANARY_SUMMARY`` key list (through the
  documented renames below), and every emitted key maps back to a leg, a
  required var, or a documented constant.
- **Mode legs -> workflow env map**: every leg is bound in the summary
  step's ``env:`` block, and every leg-shaped binding there maps back to a
  leg the mode reads.
- **Mode legs -> wiring suites**: every leg family has a
  ``test_canary_summary_*_wiring_doc_drift.py`` suite, and no suite exists
  for a family the mode no longer reads (a removed leg's orphan suite).

A leg that deliberately sits unbound or unemitted carries a ledgered
exemption (``scripts/canary-summary-leg-ledger.json``: leg, site, reason),
so an exemption is a written decision rather than a silent gap - the shape
the accepted ruling names.

- **Docs prose integers -> derivation** (issue #1144, the fifth site): the
  two documents a triager reads when a canary run goes red state the
  record's coverage as hand-maintained integers - ``docs/slo.md``'s and
  ``runbooks/scheduled-workflow-failure/``'s "carries all six detector
  windows" and "binds all eighteen detector legs". The class fired three
  times on this record (#978, #1078, #1119), each a full issue-plus-PR
  cycle to re-count what the tree already knows. The gate derives both
  integers from the summary step's ``env:`` map - the same source site 3
  reads - and fails when either document's integer disagrees, in both
  directions (a stale over-claim and an under-claim after a new leg).
- **Docs record-side clause -> derived families** (issue #1184, the sixth
  site): the window integer above counts WIRED windows only, so a window
  family landing record-side first (legs read and emitted, workflow
  binding parked with a ledgered exemption) moves no integer the fifth
  site pins - and PR #1173 (the stranded-check legs) showed the docs then
  drift from their own enumerations: both said "all six detector windows"
  while the enumeration that followed named seven. The site derives the
  record-side families (read, unbound, ledgered) and requires each
  document's "plus ... record-side legs" clause to name exactly them, in
  both directions: a family the derivation holds but no clause names
  fails, and a clause naming a family the derivation no longer holds (its
  workflow half landed, its exemption retired) fails with it.

Usage: ``python3 scripts/check_canary_summary_legs.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from lib_workflow_steps import iter_workflow_steps

# The mode file and the record emission it carries (one file per mode since
# the #1077 split; the dispatcher sources this file, never executes it).
MODE_FILE = "scripts/notify-modes/canary-summary.sh"
SUMMARY_EVENT = "CANARY_SUMMARY"

# The workflow step that invokes the mode (alert-canary.yml's summary step;
# the step is found by its invocation, not its name, so a rename cannot
# detach the gate).
MODE_INVOCATION_RE = re.compile(r"workflow_failure_notify\.sh canary-summary")

# The three shapes a leg may take in the mode source, all of which today
# read the identical ``${VAR:-unknown}`` shape:
LEG_READ_RE = re.compile(r"\$\{([A-Z][A-Z0-9_]+):-unknown\}")

# The record emission's key lines: ``key:str="${VAR}"`` or ``key="${VAR}"``.
EMIT_KEY_RE = re.compile(r"^\s+(\w+)(?::str)?=\"\$\{(\w+)(?::-[\w]+)?\}\"\s*\\?\s*$")

# The workflow summary step's env-block keys (10-space indent in the raw
# workflow, 8-space in the step bodies lib_workflow_steps yields after the
# step header split; both shapes match).
ENV_KEY_RE = re.compile(r"^ {8,10}([A-Z][A-Z0-9_]+):", re.M)

# Documented renames: a leg whose record key is not its snake-case name.
# CANARY_STATUS and CANARY_ACTION are the record's run-wide ``status`` and
# ``action`` keys (the record's own header fields, kept short because every
# grep of the line starts there).
LEG_KEY_RENAMES = {
    "CANARY_STATUS": "status",
    "CANARY_ACTION": "action",
}

# Required (non-leg) vars the mode reads and emits: the record's identity
# fields, emitted from vars the summary step must always bind.
REQUIRED_EMITTED = {
    "REPOSITORY": None,  # consumed by emit_ci_summary, not a record key
    "ALERT_FILE": None,
    "CANARY_STATUS": "status",  # via LEG_KEY_RENAMES
    "RUN_COUNT": "run_count",
}

# Constants the record carries that no env var supplies.
EMITTED_CONSTANTS = {"window_hours"}

# Vars the mode reads with an unknown default that are NOT record legs:
# none today; the set exists so a future control var (a window override)
# can be excluded deliberately rather than silently.
NON_LEG_VARS = set()

# The per-leg wiring drift suites: one per leg family, named
# test_canary_summary_<token>_wiring_doc_drift.py. The token map is
# explicit because the suite names predate this gate and mix shapes:
# action-leg suites are *_action (stuck_action, patrol_action,
# runwide_action), window-family suites use the prefix alone
# (alert_failure, event_caller, stuck_inprogress), and the
# WEEKLY_*/STUCK_* bindings are
# held by the legacy test_canary_summary_legs_wiring_doc_drift.py suite
# (its SUMMARY_STEP_BINDS_STUCK_LEGS pin). STUCK_INPROGRESS keys the
# map ahead of STUCK (longest-prefix first, the leg_family walk) so
# the finished-jobs residue family does not fold into the stuck-queued
# action family.
WIRING_SUITE_RE = re.compile(r"^test_canary_summary_(\w+?)_wiring_doc_drift\.py$")

LEG_FAMILY_SUITES = {
    "PUSH_DISPATCH": "push_dispatch",
    "CANCELLED_FAILURE": "cancelled_failure",
    "STUCK_INPROGRESS": "stuck_inprogress",
    "STUCK": "stuck_action",
    "PATROL_LIVENESS": "patrol_action",
    "CANARY_ACTION": "runwide_action",
    "ALERT_FAILURE": "alert_failure",
    "EVENT_CALLER": "event_caller",
    "WEEKLY": "legs",
}

# Suites that exist outside the per-family census: the base suite pins
# the summary step's existence and pending wording (test_canary_summary_
# wiring_doc_drift.py), so a family mapping onto it would conflate the
# two. Kept as known-extra names the census ignores.
NON_FAMILY_SUITES = {"wiring"}

# --- The fifth site: the docs' prose integers (issue #1144) ---
#
# The two integers the SLO entry and the runbook state in prose, and the
# derivations that own them. Both derive from the summary step's env
# map - the same source site 3 reads - so the gate can never disagree
# with itself about what a "window" or a "bound leg" is:
#
# * DETECTOR WINDOWS: the distinct step ids the env map feeds from
#   (``steps.<id>.`` references). One window = one detector step whose
#   measurements the record carries. Today: alert-liveness,
#   alert-failure, patrol-liveness, weekly, stuck, event-caller = 6.
# * BOUND LEGS: the env map's keys minus ENV_PLUMBING. The two
#   plumbing vars (REPOSITORY, ALERT_FILE) identify the record for
#   emit_ci_summary but bind no detector measurement. Today: 20 - 2 =
#   18, the same definition #1119's recount applied (the required
#   CANARY_STATUS/RUN_COUNT pair counts - the docs' sentence is about
#   what the step binds, and it binds those two from alert-liveness).
#
# The named constants below are the definitions; a maintainer changing
# what counts as a window or a bound leg changes them here, once, and
# the doc anchors in the same edit.
ENV_PLUMBING = {"REPOSITORY", "ALERT_FILE"}

# A steps.<id>. reference inside an env entry's value (the feeding step).
STEP_REF_RE = re.compile(r"steps\.([a-z0-9][a-z0-9-]*)\.")

# The two documents whose prose integers the gate pins, both split
# directories read as one text: the SLO document (issue #1256, the
# same view every doc-drift suite reads through lib_slo_pages) and
# the runbook (issue #1047, read through lib_runbook_pages).
SLO_PAGES_DIR = "docs/slo"
RUNBOOK_PAGES_DIR = "runbooks/scheduled-workflow-failure"
SLO_PAGES = (
    "README.md",
    "slo-core-targets.md",
    "slo-structured-records.md",
    "slo-patrol-canary-records.md",
    "slo-alert-layer-and-lint.md",
    "slo-coverage-gaps.md",
)

# The prose-integer anchors. Each matches the claim sentence's stable
# prefix and captures the integer word, whitespace-flexible the way
# lib_wiring_doc_drift.reflow_safe is, so a cosmetic re-wrap of either
# document cannot hide the claim from the gate while a rewrite that
# moves or drops it fails with update-the-anchor guidance (the
# check_contributing_count_drift convention). The anchors deliberately
# require the "carries all"/"binds all" quantifier: the canary-liveness
# paragraphs' "all six windows that die with the canary" (the alarm
# body's prose, a different count's claim) and the coverage-statement
# "carries all six of its detector windows" listing the window names
# are not the record-coverage claim, and must not be pinned to the
# derived integer by mistake. The capture takes digits too, so a claim
# restated as "all 18" lands in the unknown-integer-word arm with its
# restatement guidance rather than reading as a dropped claim.
WINDOW_CLAIM_RE = re.compile(
    r"carries\s+all\s+([a-z0-9-]+)\s+detector\s+windows"
)
BOUND_LEGS_CLAIM_RE = re.compile(
    r"binds\s+all\s+([a-z0-9-]+)\s+detector\s+legs"
)

# --- The sixth site: the record-side window families (issue #1184) ---
#
# The window claim above derives the WIRED windows from the summary
# step's env map, so a window family landing record-side first (its
# legs read and emitted by the mode, its workflow binding parked with
# a ledgered exemption) moves no integer the gate pins - and PR #1173
# (the stranded-check legs) showed the docs then drift from their own
# enumerations: both documents said "all six detector windows" while
# the enumeration that followed named seven, the #1078/#1119 recount
# class fired by the record-side half of a landing. The site derives
# the record-side families (leg families whose legs the mode reads,
# the env map binds none of, and the ledger exempts from the
# workflow-env site - the deliberate unbound state) and requires each
# document's window claim to name them, so the wired count and the
# record-side names cannot disagree again. The wording anchor is the
# "plus ... record-side legs" clause both documents carry beside the
# window claim; a family the derivation adds needs its name in that
# clause in the same PR, and a clause naming a family the derivation
# no longer holds (the workflow half landed, the exemption retired)
# fails so the clause moves with the wiring.
# The clause's family list is one name followed by zero or more
# separator-plus-name repetitions, each repetition REQUIRING its
# separator token (a comma or the word "and") so the group can never
# match empty - the linear-time shape the ReDoS-safe rule requires
# (a repeated group whose inner parts can all match empty is the
# exponential-backtracking class CodeQL's inefficient-regex query
# flags, and the clause regex's first cut was exactly that shape).
RECORD_SIDE_CLAUSE_RE = re.compile(
    r"plus\s+the\s+"
    r"([a-z0-9-]+(?:(?:,\s*|\s+and\s+)[a-z0-9-]+)*)"
    r"(?:\s+windows?)?(?:'s)?'?\s+"
    r"record-side\s+legs"
)
# The window names the docs' clause may state, keyed by leg-var
# prefix: the derivation walks leg VARS (STRANDED_CHECK_STATUS), the
# clause names WINDOWS ("stranded-check"), and the two spellings are
# not derivable from each other (WEEKLY_* is the weekly-stale window,
# CANARY_STATUS the alert-liveness window) - the same hand-maintained
# shape LEG_KEY_RENAMES takes, so an unmapped prefix fails loudly with
# extend-the-map guidance instead of silently passing. A family whose
# legs land record-side needs its mapping entry in the same PR.
RECORD_SIDE_WINDOW_NAMES = {
    "CANARY": "alert-liveness",
    "PUSH_DISPATCH": "push-dispatch",
    "ALERT_FAILURE": "alert-failure",
    "PATROL_LIVENESS": "patrol-liveness",
    "WEEKLY": "weekly-stale",
    "CANCELLED_FAILURE": "cancelled-failure",
    "STUCK_INPROGRESS": "stuck-inprogress",
    "STUCK": "stuck-queued",
    "EVENT_CALLER": "event-caller",
    "STRANDED_CHECK": "stranded-check",
}
# The measurement suffixes a leg var carries under its window prefix
# (STATUS/RUN_COUNT/COUNT/ACTION, the #1019 family's vocabulary);
# stripping the longest one yields the prefix the map above keys on.
_LEG_MEASUREMENT_SUFFIXES = (
    "_STARTUP_COUNT", "_RUN_COUNT", "_STATUS", "_COUNT", "_ACTION",
)

# The integer words the docs may state, per the house prose style
# (spelled-out integers through twenty, the range the record's counts
# live in, plus the hyphenated compounds twenty-one through
# twenty-nine the stranded-check wiring pushed the bound-leg count
# into - 21 legs as of that landing - and the round word thirty the
# #1294 push-dispatch wiring pushed the count to, so a claim past
# twenty is no longer hypothetical). An integer word outside the map
# fails as an unknown claim rather than silently passing.
WORD_TO_INT = {
    word: value
    for value, word in enumerate(
        (
            "zero", "one", "two", "three", "four", "five", "six",
            "seven", "eight", "nine", "ten", "eleven", "twelve",
            "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
            "eighteen", "nineteen", "twenty",
        ),
        start=0,
    )
}
WORD_TO_INT.update(
    {
        f"twenty-{word}": 20 + value
        for word, value in WORD_TO_INT.items()
        if 1 <= value <= 9
    }
)
# The round word past the compounds (the #1294 push-dispatch wiring
# pushed the bound-leg count to 30): stated separately because the
# enumerate's positional build stops at twenty, and a "twenty-ten"
# compound would be wrong English rather than a working claim.
WORD_TO_INT["thirty"] = 30


def leg_family(leg: str) -> str:
    """Map a leg var to its wiring-suite family token."""
    for prefix in sorted(LEG_FAMILY_SUITES, key=len, reverse=True):
        if leg == prefix or leg.startswith(prefix + "_"):
            return LEG_FAMILY_SUITES[prefix]
    return leg.split("_")[0].lower()


def mode_legs(mode_text: str) -> set[str]:
    """Every ``${VAR:-unknown}`` leg the mode reads."""
    return {
        var
        for var in LEG_READ_RE.findall(mode_text)
        if var not in NON_LEG_VARS
    }


def shell_var_assignments(mode_text: str) -> dict[str, str]:
    """The mode's ``shell_var="${LEG:-unknown}"`` layer.

    The mode lowercases each leg into a shell variable before guarding
    and emitting it (``stuck_status="${STUCK_STATUS:-unknown}"``), so the
    record's keys resolve to legs through this map rather than directly.
    The emit call's ``key:str="${LEG:-unknown}"`` lines are excluded:
    their ``:str`` type tag makes the plain pattern capture ``str`` as
    the variable, and an emission is not an assignment.
    """
    assignments: dict[str, str] = {}
    for line in mode_text.splitlines():
        if ":str=" in line or line.lstrip().startswith("#"):
            continue
        match = re.search(r'(\w+)="\$\{([A-Z][A-Z0-9_]+):-unknown\}"', line)
        if match:
            assignments[match.group(1)] = match.group(2)
    return assignments


def emitted_keys(mode_text: str) -> dict[str, str]:
    """The record's key -> source-var map from the emit_ci_summary call."""
    start = mode_text.find(f"emit_ci_summary {SUMMARY_EVENT}")
    if start == -1:
        return {}
    # The call ends at the first line after the continuation block that is
    # not a key line or a shellcheck disable comment.
    keys: dict[str, str] = {}
    for line in mode_text[start:].splitlines()[1:]:
        if line.strip().startswith("#"):
            continue
        match = EMIT_KEY_RE.match(line)
        if not match:
            break
        keys[match.group(1)] = match.group(2)
    return keys


def summary_step_env(root: Path) -> set[str]:
    """The env-block bindings of the step that invokes canary-summary."""
    return set(ENV_KEY_RE.findall(summary_step_body(root)))


def summary_step_body(root: Path) -> str:
    """The full step body of the step that invokes canary-summary.

    Site 5 needs more than the env key set: the window count derives
    from the ``steps.<id>.`` references inside the env entries' values,
    so the whole body is returned for the caller to walk.
    """
    for _path, _name, body in iter_workflow_steps(root):
        if MODE_INVOCATION_RE.search(body):
            return body
    return ""


def derived_detector_windows(step_body: str) -> int:
    """The detector-window count: distinct step ids the env map feeds from.

    One window = one detector step whose measurements the summary
    step's ``env:`` map binds into the record. A plumbing entry with no
    ``steps.`` reference feeds from nothing and adds no window.
    """
    feeders: set[str] = set()
    for line in step_body.splitlines():
        if ENV_KEY_RE.match(line):
            feeders.update(STEP_REF_RE.findall(line))
    return len(feeders)


def derived_bound_legs(step_body: str) -> int:
    """The bound-leg count: env keys minus the documented plumbing set.

    The docs' "binds all N detector legs" sentence is about what the
    step binds from the detector steps; REPOSITORY and ALERT_FILE
    identify the record for emit_ci_summary and bind no measurement, so
    the plumbing set stays excluded.
    """
    keys = {match.group(1) for match in map(ENV_KEY_RE.match, step_body.splitlines()) if match}
    return len(keys - ENV_PLUMBING)


def derived_record_side_families(
    mode_text: str, env_map: set[str], ledger: dict[str, list[dict[str, str]]]
) -> set[str]:
    """The record-side window families: read, unbound, ledgered (site 6).

    A record-side family is a leg family whose legs the mode reads,
    the summary step's env map binds none of, and the ledger exempts
    from the workflow-env site - the deliberate parked state a
    record-side-first landing leaves (#1111's event-caller shape,
    #1173's stranded-check shape). The return is the family's window
    name, the form the docs' "plus ... record-side legs" clause
    carries: RECORD_SIDE_WINDOW_NAMES resolves a mapped prefix to its
    window name, and an unmapped prefix falls back to its hyphenated
    family token (the census token with "_" joined by "-"), so a new
    family's clause pins to a derivable name even before the map
    grows - the map exists for the spellings the tokens cannot derive
    (WEEKLY -> weekly-stale), the same split LEG_KEY_RENAMES takes.
    """
    families: set[str] = set()
    for leg in mode_legs(mode_text):
        if leg in env_map:
            continue
        if not exempt(ledger, leg, "workflow-env"):
            # An unbound, unledgered leg is a violation site 3 already
            # reports; treating it as record-side here would double-
            # count a defect as a documented state.
            continue
        prefix = next(
            (
                leg[: -len(suffix)]
                for suffix in _LEG_MEASUREMENT_SUFFIXES
                if leg.endswith(suffix)
            ),
            None,
        )
        name = RECORD_SIDE_WINDOW_NAMES.get(prefix or "")
        if name is None:
            # An unmapped prefix derives its hyphenated census token
            # (leg_family's "_" joined by "-"); the map covers the
            # spellings the tokens cannot derive.
            name = leg_family(leg).replace("_", "-")
        families.add(name)
    return families


def _doc_texts(root: Path) -> list[tuple[str, str]]:
    """The (label, text) pairs the prose-integer site reads.

    The SLO doc and the runbook are both split directories (#1256 and
    #1047): the index page plus every section page concatenated, the
    same view lib_slo_pages and lib_runbook_pages give the doc-drift
    suites; a claim that moves between pages keeps matching wherever
    it lands. A page that does not exist reads as empty text so a
    renamed page fails as a missing anchor instead of crashing the
    gate.
    """
    pages = [
        "README.md",
        "immediate_triage.md",
        "incident_class_correlated.md",
        "closing_the_loop.md",
    ]
    texts: list[tuple[str, str]] = []
    slo_parts = []
    for page in SLO_PAGES:
        path = root / SLO_PAGES_DIR / page
        if path.is_file():
            slo_parts.append(path.read_text(encoding="utf-8"))
    texts.append(
        (f"{SLO_PAGES_DIR}/ (split pages)", "\n\n".join(slo_parts))
    )
    runbook_parts = []
    for page in pages:
        path = root / RUNBOOK_PAGES_DIR / page
        if path.is_file():
            runbook_parts.append(path.read_text(encoding="utf-8"))
    texts.append(
        (f"{RUNBOOK_PAGES_DIR}/ (split pages)", "\n\n".join(runbook_parts))
    )
    return texts


def check_prose_integers(
    root: Path, windows: int, bound_legs: int
) -> list[str]:
    """The docs' prose integers vs the derived counts (both directions).

    ``windows`` and ``bound_legs`` are the derived counts (from the
    summary step's env map, the same source site 3 reads). Each
    document must carry each claim exactly once with an integer that
    matches; a missing claim (a rewrite that moved or dropped it), an
    integer word outside the map, or a disagreeing integer in either
    direction is a violation naming the document, the claim, both
    integers, and the derivation source.
    """
    claims = (
        (WINDOW_CLAIM_RE, "detector windows", windows),
        (BOUND_LEGS_CLAIM_RE, "bound detector legs", bound_legs),
    )
    violations: list[str] = []
    for doc_label, text in _doc_texts(root):
        for claim_re, claim_name, derived in claims:
            matches = list(claim_re.finditer(text))
            if not matches:
                violations.append(
                    f"{doc_label}: no '{claim_name}' prose-integer claim "
                    "found (the 'carries all N detector windows' / 'binds "
                    "all N detector legs' sentence); if the sentence was "
                    "rewritten or moved, update the claim or the "
                    "WINDOW_CLAIM_RE / BOUND_LEGS_CLAIM_RE anchors in "
                    "check_canary_summary_legs.py in the same PR"
                )
                continue
            if len(matches) > 1:
                # Two claims in one document can disagree with each
                # other even when one matches the derivation; the doc
                # then states two different coverages.
                words = sorted({m.group(1) for m in matches})
                violations.append(
                    f"{doc_label}: {len(matches)} '{claim_name}' claims "
                    f"found ({', '.join(words)}); the record's coverage "
                    "is stated once per document"
                )
                continue
            word = matches[0].group(1)
            claimed = WORD_TO_INT.get(word)
            if claimed is None:
                violations.append(
                    f"{doc_label}: the '{claim_name}' claim states "
                    f"'{word}', an integer word the gate's WORD_TO_INT "
                    "does not know; restate the claim with a spelled-out "
                    "integer through twenty (the house prose style) or "
                    "extend WORD_TO_INT in the same PR"
                )
            elif claimed != derived:
                violations.append(
                    f"{doc_label}: the '{claim_name}' claim says "
                    f"{word} ({claimed}) but the summary step's env map "
                    f"derives {derived} (the derivation source: "
                    ".github/workflows/alert-canary.yml's 'Emit canary "
                    "CI-observability summary' step); update the doc "
                    "integer in the same PR that changes the count"
                )
    return violations


def check_record_side_clause(
    root: Path, families: set[str]
) -> list[str]:
    """The docs' record-side clause vs the derived families (site 6).

    Each document must carry the "plus ... record-side legs" clause
    beside its window claim when the derivation holds record-side
    families, naming every derived family; with no record-side
    families the clause must be gone (a family whose workflow half
    landed, or a leg whose exemption was retired, leaves a stale
    clause behind). Both directions fail, the same one-claim-per-doc
    rule the prose-integer site applies.
    """
    violations: list[str] = []
    for doc_label, text in _doc_texts(root):
        matches = list(RECORD_SIDE_CLAUSE_RE.finditer(text))
        if not families:
            if matches:
                violations.append(
                    f"{doc_label}: a 'record-side legs' clause names "
                    f"'{matches[0].group(1)}' but the derivation holds no "
                    "record-side window family (every leg the mode reads "
                    "is wired or unledgered); remove the clause in the "
                    "same PR that lands the last family's workflow half"
                )
            continue
        if not matches:
            violations.append(
                f"{doc_label}: the derivation holds record-side window "
                f"families ({', '.join(sorted(families))}) but no 'plus "
                "... record-side legs' clause names them; the window "
                "claim's wired count and the record-side names must "
                "move together (the #1078/#1119 recount class, issue "
                "#1184's record-side arm)"
            )
            continue
        if len(matches) > 1:
            violations.append(
                f"{doc_label}: {len(matches)} 'record-side legs' clauses "
                "found; the record-side families are stated once per "
                "document"
            )
            continue
        # The clause may name one family ("stranded-check") or a list
        # ("stranded-check and event-caller"); the derived set and the
        # named set must agree exactly, in both directions.
        named = {
            name.strip()
            for name in re.split(r",\s+|\s+and\s+", matches[0].group(1))
            if name.strip()
        }
        missing = families - named
        stale = named - families
        if missing:
            violations.append(
                f"{doc_label}: the 'record-side legs' clause omits "
                f"{', '.join(sorted(missing))}, which the derivation "
                "holds (the mode reads the family's legs, the summary "
                "step binds none, and the ledger exempts the family "
                "from the workflow-env site); name it in the same PR "
                "that lands the family record-side"
            )
        if stale:
            violations.append(
                f"{doc_label}: the 'record-side legs' clause names "
                f"{', '.join(sorted(stale))}, which the derivation no "
                "longer holds; update the clause in the same PR that "
                "lands the family's workflow half or retires its "
                "exemption"
            )
    return violations


def wiring_suites(scripts_dir: Path) -> set[str]:
    """The family tokens that have a wiring drift suite."""
    return {
        match.group(1)
        for path in scripts_dir.glob("test_canary_summary_*_wiring_doc_drift.py")
        if (match := WIRING_SUITE_RE.match(path.name))
    }


def load_ledger(root: Path) -> dict[str, list[dict[str, str]]]:
    """The committed ledger of deliberate exemptions (leg -> entries)."""
    path = root / "scripts" / "canary-summary-leg-ledger.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def exempt(ledger: dict[str, list[dict[str, str]]], leg: str, site: str) -> bool:
    """Whether the ledger exempts this leg (or its family) from this site."""
    entries = list(ledger.get(leg, [])) + list(ledger.get(leg_family(leg), []))
    return any(entry.get("site") == site for entry in entries)




def check_all(root: Path) -> list[str]:
    mode_path = root / MODE_FILE
    mode_text = mode_path.read_text(encoding="utf-8")
    legs = mode_legs(mode_text)
    keys = emitted_keys(mode_text)
    env_map = summary_step_env(root)
    suites = wiring_suites(root / "scripts")
    ledger = load_ledger(root)

    violations: list[str] = []

    # Site 2: mode legs -> record keys (both directions), resolved
    # through the shell-var layer the mode interposes between the env
    # legs and the emission.
    assignments = shell_var_assignments(mode_text)
    leg_by_shell_var = {sv: leg for sv, leg in assignments.items()}
    key_by_leg = {
        **{leg: sv for sv, leg in assignments.items()},
        **{var: key for var, key in REQUIRED_EMITTED.items() if key},
        # Renames win last: a leg emitted straight from the env var
        # (action:str="${CANARY_ACTION:-unknown}") carries its renamed
        # key, not the shell-var name.
        **{leg: key for leg, key in LEG_KEY_RENAMES.items() if leg in legs},
    }
    emitted_keys_set = set(keys)
    for leg in sorted(legs):
        key = key_by_leg.get(leg)
        if key is None:
            # Neither the shell-var layer, the documented renames, nor
            # the required fields map this leg to a record key: the
            # derivation itself missed a shape, and skipping it would
            # be the silent gap this gate exists to close. (Control
            # vars that deliberately stay out of the record are
            # excluded earlier, in mode_legs, via NON_LEG_VARS.)
            violations.append(
                f"{MODE_FILE}: leg {leg} is read with an unknown default "
                "but no shell-var assignment, rename, or required-field "
                "entry maps it to a record key"
            )
            continue
        if key not in emitted_keys_set and not exempt(ledger, leg, "record"):
            violations.append(
                f"{MODE_FILE}: leg {leg} is read with an unknown default but the "
                f"{SUMMARY_EVENT} record emits no '{key}' key"
            )
    legit_vars = set(assignments) | set(LEG_KEY_RENAMES) | {
        var for var, key in REQUIRED_EMITTED.items() if key
    }
    for key, var in sorted(keys.items()):
        if var in legit_vars:
            continue
        if key in EMITTED_CONSTANTS:
            continue
        violations.append(
            f"{MODE_FILE}: the record's '{key}' key is emitted from {var}, "
            "which no leg read or documented rename maps to"
        )

    # Site 3: mode legs -> workflow env map (both directions).
    for leg in sorted(legs):
        if leg not in env_map and not exempt(ledger, leg, "workflow-env"):
            violations.append(
                f".github/workflows/alert-canary.yml: the summary step does not "
                f"bind {leg}, which {MODE_FILE} reads with an unknown default"
            )
    for bound in sorted(env_map):
        if bound in legs or bound in REQUIRED_EMITTED:
            continue
        violations.append(
            f".github/workflows/alert-canary.yml: the summary step binds {bound}, "
            f"which {MODE_FILE} neither reads nor requires"
        )

    # Site 4: mode legs -> wiring suites (both directions). The
    # exemption lookup keys on the family token (what the census
    # compares), so a ledger entry may name either the family or any
    # leg var that maps to it.
    leg_families = {leg_family(leg) for leg in legs}
    for family in sorted(leg_families):
        if family in suites:
            continue
        family_legs = [leg for leg in legs if leg_family(leg) == family]
        if any(exempt(ledger, leg, "wiring-suite") for leg in family_legs):
            continue
        violations.append(
            f"scripts/test_canary_summary_{family}_wiring_doc_drift.py: no "
            "wiring drift suite for a leg family the mode reads"
        )
    for family in sorted(suites):
        if family not in leg_families:
            violations.append(
                f"scripts/test_canary_summary_{family}_wiring_doc_drift.py: the "
                "suite pins a leg family the mode no longer reads"
            )

    # Site 5 (issue #1144): the docs' prose integers vs the derived
    # counts, both directions. The class fired three times (#978,
    # #1078, #1119), each a hand recount; the derivation comes from the
    # same env map site 3 reads, so the two checks cannot disagree
    # about what a window or a bound leg is.
    violations.extend(
        check_prose_integers(
            root,
            derived_detector_windows(summary_step_body(root)),
            derived_bound_legs(summary_step_body(root)),
        )
    )

    # Site 6 (issue #1184): the docs' record-side clause vs the
    # derived record-side families. The window claim's integer counts
    # wired windows only, so a record-side landing moves no integer -
    # this site is what keeps the clause that names those families
    # moving with the landings (PR #1173 left both docs saying "six"
    # over a seven-window enumeration until this site pinned it).
    violations.extend(
        check_record_side_clause(
            root,
            derived_record_side_families(mode_text, env_map, ledger),
        )
    )

    return violations


_FAIL_GUIDANCE = (
    "The canary-summary record's leg set is assembled by hand at four "
    "lockstep sites (mode reads, record keys, workflow env map, wiring "
    "suites) plus the docs' prose integers; this gate derives them from "
    "each other so a leg landing that misses a site fails at PR time. Fix "
    "by adding the missing entry, by updating the doc integer in the same "
    "PR that changes the count, or by adding a ledgered exemption to "
    "scripts/canary-summary-leg-ledger.json with a reason (the accepted "
    "kb#4315 ruling's exemption shape). See issue #1117 for the class "
    "record and issue #1144 for the prose-integer site."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    violations = check_all(Path(parser.parse_args(argv).root).resolve())
    if violations:
        print("canary-summary leg derivation gate: FAIL", file=sys.stderr)
        print(_FAIL_GUIDANCE, file=sys.stderr)
        for line in violations:
            print(f"  {line}", file=sys.stderr)
        return 1
    print("canary-summary leg derivation gate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
