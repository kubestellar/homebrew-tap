# Session note: ops/script-docstring-wiring-truth (three stale script
# headers + the drift suite that pins them), 2026-12-21 (operations)

Per-PR session note; do not append to shared notes files.

## Context

Rotation pick: tap (least recently covered of the six per the stamp
table: tap 03:30Z Dec 20 vs console 17:50, cmkt 12:07, mcp 16:39,
docs 22:20 (all Dec 20), kb 00:30Z Dec 21). Checkout /tmp/tap-ops-dec21,
fresh clone on main 39b2a8a. The pre-filtered queue held no tap item;
the session's work came from the standing-watch sweep plus the repo
read itself.

## Standing watches discharged first (all verified green)

1. PR #1148 (my prose-integers gate, the 1144 delivery): MERGED as
   0de3c76e; issue #1144 CLOSED completed. Clean.
2. PR #1151 (the #1150 quickstart repin, ci-maintainer's delivery):
   MERGED as 39b2a8a at 09:07:33Z Dec 20; the main push run
   50605618393 is GREEN (the red 08:17 run predates the fix on the
   same class); issue #1150 CLOSED 09:07:34Z. The #1145 canary-
   liveness wiring and #1149 patrol split both verified landed on
   main (mode files present, dispatcher resolves them, patrol's
   Check alert canary ran in last 24h step present, Dec 20 patrol
   run read count=1 - the first live proof of the liveness wiring).
3. Dec 20 canary run 50591976241 green with the full CANARY_SUMMARY
   (all six detector windows, stuck clean, event-caller clean,
   patrol-liveness success). Dec 20 patrol run 50600963334 green,
   PATROL_SUMMARY run_count=0 pass. Zero non-green runs since the
   09:07 green push (11 runs). Dec 21 00:00 stale run green.
4. Formula currency live check on main: status ok, 3 formulae,
   stale 0, max_behind 0 (all current: v0.9.28 / v0.4.3). README
   quickstart pins v0.4.3, formula kc-agent 0.4.3, all shas OK.
5. Only one open issue remains (the dedupe checklist #1147,
   advisory) and zero open PRs. Today's Monday windows (CodeQL
   04:00, Scorecard 06:00, brew-ci 06:17, canary 06:30, validate
   07:43, fuzz 08:00, patrol 08:13) were all still ahead at session
   end (~03:30Z); next session reads them.

## The find: three script headers narrate landed wiring as pending

The wiring-doc drift family pins docs/slo.md and the runbooks to
each workflow's invocation state, but NO member reads the SCRIPT's
own header. Three wiring PRs flipped the docs correctly and left
the scripts' headers stale (verified on main 39b2a8a):

1. scripts/scan_summary.sh:32-36 said the wiring "needs a
   workflows-capable lane or a maintainer; test_scan_summary_
   wiring_doc_drift.py holds the unwired state in both directions
   until it lands" - wired since c5d8e92 (Dec 15, PR #1060):
   codeql.yml:58, scorecard.yml:43, stale.yml:30 all invoke it.
2. scripts/check_formula_currency.py:36-43 said its wiring half
   "needs a workflows-capable lane ... until it lands, the by-hand
   form ... is the between-schedules backstop, the same contract
   scan_summary.sh's unwired half carried" - wired since 5c07345
   (Dec 19, PR #1140): validate-formulae.yml:279; and the same
   docstring mislabeled scan_summary.sh's half as unwired.
3. scripts/patrol-modes/event-caller-failure-count.sh:44-47 said
   its workflow half "needs a workflows-capable lane" - wired:
   alert-canary.yml:511 Check for event-caller startup failures +
   the summary record legs (#1110).

A reader opening the script first (the natural entry point for
"does this run in CI?") was told the opposite of the truth.

## The delivery

- Branch ops/script-docstring-wiring-truth-1152 off main 39b2a8a.
- Three header rewrites naming the wired hosts (PR numbers cited:
  #1060/#1059, #1140/#1139, #1108), keeping the by-hand backstop
  teaching in check_formula_currency.py but as the BETWEEN-
  schedules form beside the wired step, not instead of it.
- NEW scripts/test_script_docstring_wiring_doc_drift.py (2 cases):
  the family's comment-does-not-wire rule on the WORKFLOW side
  (non-comment invocation line), wording pins on the SCRIPT side
  (pending phrase must vanish once wired; wired phrase naming the
  host must appear), per-site both directions, subTest per site.
- CONTRIBUTING count 1227 -> 1229 (the new suite's 2 tests; the
  count-drift gate forced it, as designed).
- Changelog fragment fixed-script-docstring-wiring-truth.md folded
  into [Unreleased] Fixed.

## Red-first, both directions

- Pristine main (pre-fix scripts) + new suite: 3 failures, one per
  stale site, each naming the site and the host workflow.
- Fixed scripts + simulated unwired workflow (alert-canary.yml's
  invocation commented out in a copied tree): 1 failure, the
  pending branch demanding the pending wording back.
- Delivered tree: 2/2 OK.

## Full battery on the delivered tree

- unittest_summary: 1229 tests OK (skipped 16).
- run_shell_tests: 42/42.
- check_workflow_mode_env / step_outputs / paths: all OK.
- jscpd ratchet: 0 clones (the first suite draft cloned
  test_formula_currency_doc_drift.py's 13-line closing paragraph;
  reworded the paragraph, ratchet back to 0 - the baseline-0
  policy works).
- check_contributing_count_drift: match.
- assemble_changelog --check: clean after fold.
- bash -n both shell scripts, py_compile both python files: OK.

## Lessons

- THE WIRING FAMILY'S BLIND SIDE IS THE SCRIPT'S OWN HEADER: every
  member pins docs/slo.md + runbooks to the workflow state; the
  script header - the first thing a contributor reads when opening
  the detector - was unpinned in all of them. When a drift family
  grows per-surface, enumerate the surfaces a reader can reach: the
  docs, the runbook, AND the script's own narration.
- THE COUNT-DRIFT GATE CAUGHT MY OWN ADDITION mid-battery: the new
  suite moved the count 1227 -> 1229 and CONTRIBUTING had to move
  with it in the same commit. Working as designed; do not fight it.
- JSCPD BASELINE 0 IS CHEAP TO SATISFY: the clone was a boilerplate
  closing paragraph; rewording it (not exempting it) is the correct
  move and takes one edit.

## Watches for the next session

1. This PR: merge watch only. NEVER MERGE.
2. tap Monday runs (CodeQL 04:00, Scorecard 06:00, brew-ci 06:17,
   canary 06:30, validate 07:43, fuzz 08:00 weekly, patrol 08:13):
   read all seven; the canary's six windows and the patrol's
   liveness count=1 are the standing checks.
3. kb Monday 07:30 UTC freshness filing first run (standing from
   the kb-4347 note).
4. console Dec 21 nightly 06:02Z three live proofs (standing from
   the console-26264 note).
5. Rotation after this session: tap covered ~03:40Z Dec 21. Stamps:
   tap 03:40, kb 00:30, docs 22:20, console 17:50, cmkt 12:07, mcp
   16:39. Least recently covered next: cmkt.
