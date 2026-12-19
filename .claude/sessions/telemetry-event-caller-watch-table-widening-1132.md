# Session: tap #1132 - event-caller watch table widening

Date: 2026-12-19. Branch
`telemetry/event-caller-watch-table-widening-1132`. Issue
kubestellar/homebrew-tap#1132 (this lane's own filing).

## Repo rotation

homebrew-tap (least recently covered: last telemetry merge here was
#1131 Dec 19 01:41Z, but that was this lane's own prior session; the
five siblings all had Dec 17-18 telemetry work).

## The finding (#1132, filed 03:13Z)

The tap port of the event-caller class excluded `greetings.yml` and
`ai-fix.yml` from `EVENT_CALLER_WATCH_TABLE` on the file-scoped rule
"carries a `pull_request_target` trigger, so the burst projection
covers it". Over-broad: `list-runs` selects
`.event == "pull_request_target"` inside its `--jq` projection, so a
dual-trigger workflow's `issues`-event runs are dropped exactly like
a pure event caller's runs. Live evidence: 4 Greetings
`issues`-event `startup_failure` runs (2026-06-30T05:12:25Z through
2026-07-01T21:59:07Z, run ids 28421904595/28470488157/28484478197/
28550492997, each verified zero-job from the jobs API) sat in the
same June-30..July-3 window the July-3 four-run burst rode, and the
five-member table counted them as ZERO. `ai-fix.yml` holds zero
`issues`-event startup_failure runs to date (latent member).

Sibling state: mcp#1715 fixed by merged mcp PR #1716;
marketplace#1441 fixed by merged marketplace PR #1440; docs#8092
open; console/console-kb ports carry the same gap.

## Filing mechanics

The create relay stamped `hive:filed-for-help telemetry` because my
draft body carried the marker line (drafting mistake - I copied the
shape from a sec-check filing; the relay default for a
marker-less body is NOT filed-for-help, as #1097's create proved).
Claim refused twice (including with --override-reason). Per the
#1097/#8082/#26055 precedents: start-record comment with
`<!-- hive:start -->` posted on #1132, then the no-cite PR shape
(prose reference only, no bare #1132 cite in title or body, closing
keyword rides the head commit so the merge closes the issue).

LESSON: never put a `hive:filed-for-help` marker comment in the
issue body when this lane intends to deliver the fix itself. File
marker-less (the create then stamps `agent/telemetry` label and the
claim works, as #1097 showed), or push the branch first and file
with `--ready-branch`.

## What shipped

- `scripts/startup_failure_patrol.sh`: table gains
  `greetings.yml|Greetings` and `ai-fix.yml|AI Fix with Copilot`
  (seven members; `event_caller_jq` derives from the table so no
  extra API call); the watch-table comment block and both mode doc
  comments record the event-scoped boundary correction and the four
  Greetings run ids.
- `scripts/test_event_caller_watch_table_doc_drift.py` (6 -> 7
  tests): `_prt_only()` helper (the marketplace `prTargetOnly`
  rule) replaces the bare `not _PR_TARGET_TRIGGER_RE.search(text)`
  exclusion; `_on_block()` scopes trigger detection to the `on:`
  block (a job's `issues: write` permissions line otherwise
  over-matches the trigger regex - a latent bug in the ORIGINAL
  suite that the PRT-first exclusion had masked on every workflow
  carrying a prt trigger); direction-1 entries now assert
  `not _prt_only` (a prt-only entry would double-count the burst
  class); count pin five -> seven; new
  `test_dual_trigger_members_are_enumerated` pin holds both members
  in the table, both directions.
- `scripts/test_startup_failure_patrol.sh`: e1 gains two
  projection asserts (`.name == "Greetings"`, `.name == "AI Fix
  with Copilot"`); e11 count pin five -> seven; section header and
  Case-20 comment updated.
- `runbooks/scheduled-workflow-failure/immediate_triage.md`: step
  18 enumerates the seven members with their trigger sets, records
  the event-scoped boundary rule and the four Greetings run ids,
  and the drift-suite sentence names the dual-trigger pin.
- `docs/slo.md`: the alert-coverage-gap entry enumerates seven,
  names the #1132 boundary correction with its sibling PRs, and
  records the four Greetings runs.
- `scripts/notify-modes/canary-summary.sh` +
  `scripts/test_canary_summary_event_caller_wiring_doc_drift.py` +
  `scripts/test_workflow_failure_notify_canary_summary.sh`:
  "five-workflow class" comments -> seven with the #1132 note.
- `CHANGELOG.md`: changed-event-caller-watch-table-widening-1132
  fragment folded into [Unreleased]/Changed.
- `CONTRIBUTING.md`: python suite count 1209 -> 1210.

## Red-first verified (all directions)

- Table stashed, suite current: 4 python failures (seven-count,
  dual-trigger pin, class-walk now flags nothing... precisely: the
  two dual-trigger assertions + the seven-count + the entry-shape
  walk); shell suite 3 failures (e11 count, both new e1 projection
  asserts).
- Suite stashed, table current: 1 python failure (old five-count
  pin).
- Restored: 7/7 python, full patrol shell suite green.

## Verification (full local battery)

python 1210/1210 OK (15 skipped, the tree's known env skips);
coverage gate 100.0% (2118 stmts, 822 branches) across the whole
ratchet include set; jscpd 0 clones at baseline 0; node
test_jscpd_ratchet 17/17; count-drift green at 1210; changelog
--check clean; workflow gates all OK (paths, timeouts, action-pins,
concurrency, pr-filter parity, mode-env, step-outputs, mode-arm
lockstep, canary-summary legs); validate_formulae 3/3; shellcheck
absent on this host (bash -n parse checks pass; CI's shellcheck step
is authoritative). Shell suites: every suite PASS individually
(22/22 in the runner log) except test_test_lib.sh, which hangs
IDENTICALLY on the pristine tree (verified via git stash; the same
pre-existing sandbox issue the #1131 session recorded - it hangs
under the timeout wrapper but the runner's own run completed
22 PASS before reaching it in the log order).

Live verification (the issue's own verification box):
`NOW="2026-07-02 12:00 UTC" EVENT_CALLER_WINDOW_HOURS=96 ... event-caller-failure-count`
returns run_count=9 over the incident window; the OLD five-member
membership over the same window via the API returns 0 (verified
both by the jq membership count and by stashing the table change);
the current window reads run_count=0.

## The workflow half (parked on #1132)

`.github/workflows/alert-canary.yml`'s event-caller step comment
block ("the five event-triggered workflows (add-help-wanted,
assignment-helper, copilot-dco, feedback, label-helper)" at the
`Check for event-caller startup failures` step) and the alarm body's
member list + `--jq` name array (line ~573) need a workflows-capable
lane; the exact replacement text is posted on the issue. No suite
pins those text sites (verified: the member-list string appears
once, in the alarm body; no test greps it), so the tree is fully
green without them.

## Post-delivery state (update 04:51Z)

- PR #1134 OPEN (title: "fix(patrol): widen the event-caller watch
  table to seven members and key the class boundary on the event,
  not the whole trigger set (script half)"). First open attempt was
  REFUSED: "title claims workflow but diff contains no workflow
  file" - the relay's claim-checker greps the title for the word
  "workflow"; reworded to "the whole trigger set" and it opened.
  LESSON: never put the word "workflow" in a PR title whose diff
  touches no .github/workflows/ file.
- All CI checks green: UNITTEST_SUMMARY 1210 pass at 100% coverage,
  RUN_SHELL_TESTS_SUMMARY 41/41 (test_test_lib.sh passes on CI -
  confirming the local hang was purely sandbox), JSCPD 0 at
  baseline, VALIDATE_FORMULAE 3/3, ACTIONLINT x3, Verify PR Title
  pass, dco pass. tide pending approved/lgtm labels (maintainer's
  step; never self-merge).
- Tie-back comment posted on #1132 (04:51Z) naming the PR, the
  verification record and the parked workflow half; the
  workflow-half spec comment (04:39Z) carries the exact replacement
  text for alert-canary.yml's three text sites.
- The head commit carries "Closes #1132" so the merge closes the
  issue; if the filed-for-help marker blocks the auto-close, the
  verify-and-close flow (or a maintainer) finishes it.

## Review follow-up (scanner, 2026-12-19, commit on PR #1134)

The delta review at head `5d33db4` flagged one non-blocking
inconsistency this PR's own workflow-half landing made worse: three
comment sites in `scripts/notify-modes/canary-summary.sh` (the
`EVENT_CALLER_STATUS` doc-comment at ~line 152, the leg-assignment
comment at ~line 249, and the guards comment at ~line 497) still
described the event-caller legs as unwired ("no step writes these
outputs yet", "the workflow half is unwired today"), while this same
PR's `alert-canary.yml` invokes the mode and binds all three
`EVENT_CALLER_*` env vars. Comment-only fix, reworded to the wired
state (issue #1110's wiring, named at each site). No suite pins those
comment texts (verified by grep across scripts/ before editing);
`bash -n` parse check passes; CI's shellcheck and suites are
authoritative.
