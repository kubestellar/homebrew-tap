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

The fifth site (issue #1144, the extension #1119's body named): the two
operations documents carry the record's shape as **prose integers** - the
window count ("The record carries all six detector windows") and the
bound-leg count ("The summary step binds all eighteen detector legs") -
and nothing derived them: the counts drifted on #978, #1078 and #1119,
each a full issue-plus-PR cycle re-counting what the tree already knows.
The gate now derives both integers from the same sources as the other
sites and holds each document's two claims to them, in both directions
(a stale over-claim and an under-claim after a new leg lands both fail),
anchored to the claim sentence's stable prefix so a cosmetic re-wrap
cannot hide a claim (the ``check_contributing_count_drift.py`` anchor
rule) while a rewrite that moves or drops the claim fails with
update-the-anchor guidance.

A leg that deliberately sits unbound or unemitted carries a ledgered
exemption (``scripts/canary-summary-leg-ledger.json``: leg, site, reason),
so an exemption is a written decision rather than a silent gap - the shape
the accepted ruling names. A ledger entry whose ``site`` is
``doc-count`` exempts a leg from the prose counts' derived denominator
(the same written-decision shape, for a leg the record carries but the
summary step deliberately does not bind).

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

# The fifth site's plumbing set: env bindings that are NOT detector legs.
# REPOSITORY and ALERT_FILE name the watched repository and alert file
# (emit_ci_summary's own inputs); CANARY_STATUS and RUN_COUNT are the
# record's required header legs, counted as detector legs in the prose
# (a canary run's own status and measured count ARE window facts), so
# only the two identity vars are excluded from the bound-leg count.
DOC_COUNT_PLUMBING = {"REPOSITORY", "ALERT_FILE"}

# The fifth site's two prose claims, per document. The anchors pin the
# claim sentence's stable prefix plus the count word, whitespace-flexible
# (a re-wrap cannot hide the claim; the check_contributing_count_drift
# anchor rule). The window claim's prefix differs between the two
# documents ("The record carries all" vs "carries all" with the
# measured-tail), so each document carries its own pair.
DOC_CLAIMS = {
    "docs/slo.md": {
        "windows": re.compile(
            r"The\s+record\s+carries\s+all\s+(\w+)\s+detector\s+windows"
        ),
        "legs": re.compile(
            r"summary\s+step\s+binds\s+all\s+(\w+)\s+detector\s+legs"
        ),
    },
    "runbooks/scheduled-workflow-failure/README.md": {
        "windows": re.compile(
            r"carries\s+all\s+(\w+)\s+detector\s+windows\s+the\s+run\s+measured"
        ),
        "legs": re.compile(
            r"summary\s+step\s+binds\s+all\s+(\w+)\s+detector\s+legs"
        ),
    },
}

# The count words the documents may spell (both documents spell small
# counts as words; a count past twenty may switch to digits, which the
# anchor's (\w+) already captures, so both spellings parse).
_COUNT_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}


def _count_word_value(word: str) -> int:
    """The integer a claim's count word or digit spelling names."""
    lowered = word.lower()
    if lowered in _COUNT_WORDS:
        return _COUNT_WORDS[lowered]
    if word.isdigit():
        return int(word)
    return -1

# The per-leg wiring drift suites: one per leg family, named
# test_canary_summary_<token>_wiring_doc_drift.py. The token map is
# explicit because the suite names predate this gate and mix shapes:
# action-leg suites are *_action (stuck_action, patrol_action,
# runwide_action), window-family suites use the prefix alone
# (alert_failure, event_caller), and the WEEKLY_*/STUCK_* bindings are
# held by the legacy test_canary_summary_legs_wiring_doc_drift.py suite
# (its SUMMARY_STEP_BINDS_STUCK_LEGS pin).
WIRING_SUITE_RE = re.compile(r"^test_canary_summary_(\w+?)_wiring_doc_drift\.py$")

LEG_FAMILY_SUITES = {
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
    for path, _name, body in iter_workflow_steps(root):
        if not MODE_INVOCATION_RE.search(body):
            continue
        return set(ENV_KEY_RE.findall(body))
    return set()


def summary_step_body(root: Path) -> str:
    """The full body of the step that invokes canary-summary (or "")."""
    for path, _name, body in iter_workflow_steps(root):
        if not MODE_INVOCATION_RE.search(body):
            continue
        return body
    return ""


def derived_doc_counts(root: Path, ledger: dict[str, list[dict[str, str]]]) -> dict[str, int]:
    """The two prose integers the fifth site pins, derived from the tree.

    - ``legs``: the summary step's env bindings minus the plumbing set
      (the record's header legs count; a ledgered ``doc-count`` exemption
      removes a deliberately unbound leg from the denominator).
    - ``windows``: the distinct step ids the summary step's bindings
      read through ``steps.<id>.outputs``/``steps.<id>.outcome`` - one
      detector window per feeding step, the same grouping the prose
      enumerates.
    """
    body = summary_step_body(root)
    legs = {
        bound
        for bound in ENV_KEY_RE.findall(body)
        if bound not in DOC_COUNT_PLUMBING
        and not exempt(ledger, bound, "doc-count")
    }
    step_ids = set(re.findall(r"steps\.([a-z][a-z0-9-]*)\.(?:outputs|outcome)", body))
    return {"legs": len(legs), "windows": len(step_ids)}


def doc_count_violations(
    root: Path, ledger: dict[str, list[dict[str, str]]]
) -> list[str]:
    """The fifth site (issue #1144): each document's two prose count
    claims must equal the tree-derived counts, in both directions."""
    violations: list[str] = []
    derived = derived_doc_counts(root, ledger)
    for rel, claims in DOC_CLAIMS.items():
        path = root / rel
        if not path.is_file():
            violations.append(
                f"{rel}: document not found (the doc-count site pins its "
                "aggregate window/leg sentences; if the document moved or "
                "was renamed, update DOC_CLAIMS in "
                "scripts/check_canary_summary_legs.py in the same PR)"
            )
            continue
        text = path.read_text(encoding="utf-8")
        for claim, pattern in claims.items():
            match = pattern.search(text)
            if match is None:
                violations.append(
                    f"{rel}: no '{claim}' count claim found (the aggregate "
                    f"'all <N> detector {claim}' sentence moved or was "
                    "rewritten; update DOC_CLAIMS in "
                    "scripts/check_canary_summary_legs.py in the same PR)"
                )
                continue
            claimed = _count_word_value(match.group(1))
            if claimed < 0:
                violations.append(
                    f"{rel}: the {claim} count claim spells '{match.group(1)}', "
                    "which is neither a count word nor a number; reword the "
                    "claim to a plain count (the anchor pins 'all <N> "
                    f"detector {claim}')"
                )
                continue
            if claimed != derived[claim]:
                if claim == "windows":
                    derivation = (
                        "detector windows fed by distinct steps of the "
                        "summary step's bindings"
                    )
                else:
                    derivation = (
                        "env bindings minus REPOSITORY/ALERT_FILE plumbing"
                    )
                violations.append(
                    f"{rel}: the {claim} count claim says {claimed} but the "
                    f"tree derives {derived[claim]} ({derivation}); update "
                    "the document's aggregate sentence in the same PR that "
                    "landed the change, or record the reason in "
                    "scripts/canary-summary-leg-ledger.json"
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

    # Site 5 (issue #1144): the two documents' prose count claims must
    # equal the tree-derived counts (the extension #1119's body named;
    # the counts drifted on #978, #1078 and #1119 before this).
    violations.extend(doc_count_violations(root, ledger))

    return violations


_FAIL_GUIDANCE = (
    "The canary-summary record's leg set is assembled by hand at four "
    "lockstep sites (mode reads, record keys, workflow env map, wiring "
    "suites); this gate derives them from each other so a leg landing that "
    "misses a site fails at PR time. Fix by adding the missing entry, or by "
    "adding a ledgered exemption to scripts/canary-summary-leg-ledger.json "
    "with a reason (the accepted kb#4315 ruling's exemption shape). See "
    "issue #1117 for the class record."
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
