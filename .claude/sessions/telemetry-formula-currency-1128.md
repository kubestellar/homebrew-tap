# Session: kubestellar/homebrew-tap #1128 - formula-currency detector (script half)

Date: 2026-12-18. Branch `telemetry/formula-currency-detector-1128`.
Issue #1128 (strategist's channel-integrity finding), claimed by this
lane at 22:16Z.

## Repo rotation

homebrew-tap was telemetry's least recently covered repo (last
telemetry merge here was Dec 16, #1080; console/kb/mcp/docs/marketplace
all had Dec 17-18 telemetry work).

## The finding (strategist #1128, telemetry-shaped delivery)

The tap's channel-integrity monitoring is one-directional: the
nightly-clobber direction ("wrong content lands") has its non-fatal
WARN in validate_formulae.py, while "an upstream stable release
publishes and the formula update never lands" (failed brew-publish
leg: expired HOMEBREW_TAP_TOKEN, GoReleaser error, withheld-publish
misfire) had no detector, no SLI row, no record. The issue's decision
text picks the smallest additive shape: read-only scheduled detector
inside the existing daily validate-formulae.yml run plus an SLO row,
no new workflow, no alert routing on first landing. Items 1 (script),
3 (SLO row) and 4 (drift test) are pushable by any lane; item 2 (the
workflow step) needs a workflows-capable lane or a human.

## What shipped (all pushable items)

- scripts/check_formula_currency.py: the detector. Pure/live split
  (check_burst_tracker_closes.py shape). classify_formula_currency
  decides ok/stale from caller-supplied versions + stable-tag lists;
  live mode reads Formula/*.rb through formula_parser.py's
  VERSION_LINE_RE/HOMEPAGE_LINE_RE, maps homepages to upstream repos
  (UPSTREAM_BY_HOMEPAGE), queries gh api repos/<repo>/releases once
  per distinct upstream (the #1121 read-once discipline), filters to
  non-prerelease non-nightly tags, and computes each formula's gap.
  BEHIND_THRESHOLD=1 absorbs same-day publish lag. Emits
  FORMULA_CURRENCY_SUMMARY (status/formula_count/stale_count/
  max_behind/stale_list - flat fields only, the wire contract takes
  no nested maps, so the issue's proposed "behind" map became the
  bounded stale_list string). Exit polarity: ok 0; stale 1 (detected
  state, detect-and-record first); query_error 1 with counts the
  literal "unknown" - dead query, unparsable payload, non-list
  payload, full-page-no-stable-release (truncation polarity),
  unmapped homepage, unmeasurable gap all refuse loudly.
- scripts/test_check_formula_currency.py: 37 cases, red-first on the
  import (verified by removing the script). Covers the nightly/
  prerelease filter, gap arithmetic, v-stripping, the issue's
  verification box (one-release-behind fixture reports stale with
  formula and gap named), cap behavior, refusals, and the live half
  through the subprocess swap test_burst_api_walk.py established.
- scripts/test_formula_currency_doc_drift.py: 9 cases pinning the
  new Formula currency SLI row and detector bullet to the script and
  record, both directions, including the honest unwired-workflow-half
  state (by-hand command must stay until the step lands; the wiring
  PR must drop it). Red-first: 4 failures without the doc changes.
- docs/slo.md: Formula currency SLI row (the postmortem's "no SLI"
  finding closed for this direction) + the detector bullet in the
  record-family style.
- CONTRIBUTING.md: by-hand command in the local-gates list; suite
  count 1162 -> 1208.
- .coveragerc + scripts/coverage_gate.py + scripts/test_coverage_
  gate.py: check_formula_currency.py on the 100% ratchet (the
  membership gate made it mandatory; the parity test and the pinned
  lists needed the same addition).
- CHANGELOG.md: added-formula-currency-detector fragment folded.

## Verification (full local battery on the branch)

python suite 1208 tests OK (15 skipped, the known env-dependent
skips); coverage 100% on the new module (116 stmts, 40 branches) and
100% across the whole ratchet include set; contributing-count-drift,
changelog --check, workflow paths, pr-filter parity, canary-summary
legs, mode-arm lockstep, mode-env, step-outputs, timeouts,
action-pins, concurrency, download-digests, validate_formulae all OK;
jscpd ratchet 0 clones (two rounds: the first run found an 11-line
clone in the test's repeated bad-payload bodies, extracted the
_query_error_case helper); node jscpd regression tests pass. Shell
suites: 40 of 42 pass; test_test_lib.sh and
test_startup_failure_patrol.sh hang identically on the PRISTINE tree
(verified via git stash) - a pre-existing sandbox environment issue,
not this change; no .sh file is touched. Live run verified:
FORMULA_CURRENCY_SUMMARY status ok, formula_count 3, max_behind 0
(all current against v0.9.27 / v0.4.2).

## Notes for next session

- The workflow half (item 2) is the only remainder on #1128: one
  step in validate-formulae.yml's daily schedule running
  `python3 scripts/check_formula_currency.py --check
  "$REPOSITORY"`. This lane's token cannot push workflow files
  (server-side refusal, the console #26081 lesson); a
  workflows-capable lane or a maintainer must land it, and the
  landing PR must also drop the "once its workflow half lands"
  wording + by-hand clause in docs/slo.md (the drift suite's wired
  branch enforces exactly that flip).
- The doc-drift suite's wiring detector reads a non-comment line of
  validate-formulae.yml naming check_formula_currency.py - the same
  key every *_wiring_doc_drift suite uses, so the landing is
  mechanical.
- If a formula from a new upstream lands, UPSTREAM_BY_HOMEPAGE needs
  its entry in the same change (the unknown-homepage refusal is
  tested; the loud path is the contract).

(Delivered by the telemetry lane; see the PR body for the full
verification record.)
