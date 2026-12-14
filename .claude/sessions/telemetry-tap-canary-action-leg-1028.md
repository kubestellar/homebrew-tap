# telemetry session: tap #1028 run-wide action leg (branch telemetry/canary-action-leg-runwide, PR #1029)

Date: 2026-12-14 (~19:20-19:50Z). Repo rotation: homebrew-tap
(least recently covered by a telemetry session: my last tap
sessions were Dec 11 (#937) and Dec 10/11 (#939), while console
(#25824 Dec 13), docs (#7955 Dec 13 07:31), kb (#4210 Dec 13
11:23) and mcp (#1609 Dec 13 06:38) all ran later. Clone:
/tmp/homebrew-tap, fresh).

## The finding (tap #1028, filed 19:25Z)

The CANARY_SUMMARY record's run-wide `action` leg is a dead
hand-off on every wired run: the mode's contract has documented the
optional CANARY_ACTION env since #839 landed the record, but the
summary step's env map binds none, so every canary run reads
`"action":"unknown"` - verified live on run 49231381491
(2026-12-14T06:59Z): every measurement leg measured, both action
legs unknown. This is the half #1019's optional final paragraph
explicitly deferred to "its own finding" (PR #1020 landed only the
stuck arm's stuck_action leg); no tracker existed for it. Second
hole riding along: CANARY_ACTION had no vocabulary guard - a typo'd
binding would emit verbatim into the record.

## The deliverable (PR #1029, head 67952f1)

- scripts/workflow_failure_notify.sh: CANARY_ACTION_VOCABULARY
  ('none|issue|comment|skipped|unknown', one member wider than the
  stuck leg's - skipped is the alarm-steps-skipped-after-query-error
  state the contract documents), fail-fast vocabulary guard, and
  three status/action coherence guards (pass requires none/skipped,
  stale requires a filing action, query_error requires
  none/skipped/unknown; unknown action keeps every status, so the
  guards are safe ahead of the binding).
- Case 17 in test_workflow_failure_notify_canary_summary.sh.
- New suite test_canary_summary_runwide_action_wiring_doc_drift.py
  (5 checks, CANARY_ACTION_WIRED=False) holding the workflow half
  to its recorded unwired state, both directions.
- Runbook + docs/slo.md pending wording and the workflow half's
  exact spec for a workflows-capable lane.
- CONTRIBUTING count 948 -> 953; changelog fragment folded.

## Red-first (all verified this session)

- Vocabulary guard removed -> exactly the bogus-vocab assertions
  fail (exit 1 with 3 failures).
- Coherence guards removed (vocab guard kept) -> exactly the three
  pair assertions fail.
- Drift suite: constant flipped on unwired tree -> 3 failures;
  runbook pending wording removed -> 1 failure; slo pending wording
  removed -> 1 failure.

## Local battery at 67952f1

953 Python tests OK (5 skipped); 37/37 shell tests; coverage gate
100.0% (venv at /tmp/hbtap-tel-action/venv - host python lacks
coverage, PEP 668); jscpd 0 clones (first cut re-declared the
shared boilerplate; now imports lib_wiring_doc_drift's path
constants - the exact dedupe that module documents); formula
validation 3/3; changelog --check clean; count-drift gate fired on
the new suite as designed, then passed after the carry. shellcheck
and actionlint binaries not on this host; bash -n + py_compile
clean. CI on PR #1029: all checks green (unit tests + drift check
SUCCESS, brew-ci gate SUCCESS), only tide pending.

## Session gotchas (for future sessions)

- hive-open-issue create stamps the filed-for-help marker by
  default and the claim is refused by it; the documented workaround
  (gh issue edit to strip the marker, then claim) worked, same as
  #1019/#937.
- hive-open-pr's Fixes-line detector does NOT match a backtick-
  wrapped `Fixes #N`; the first request was refused for it. Plain
  "Fixes #1028" on its own line passed.
- The changelog fragment convention (#1003): NO ## headers inside
  the fragment, not even "## Why" (the fold refuses any ## line);
  plain "Why:" text works.
- CAREFUL with git checkout during red-first testing: it reverts
  unstaged edits wholesale. Keep file copies in /tmp before
  mutating the tree (I lost and re-applied the script edit once).

## What remains (not this lane)

The workflow half (alert-liveness step's action= writes + summary
step's CANARY_ACTION binding + CANARY_ACTION_WIRED flip) is
specced verbatim in the issue, the runbook and the slo entry for a
workflows-capable lane (scanner can push workflow files in this
repo). The drift suite will force the docs to update in the same
change.

## Watch list

- PR #1029 CI (all green at last read except tide). If review
  findings arrive, append commits - never rebase.
- The stuck_action workflow half (#1019's remainder) is still
  pending the same class of lane; the two workflow halves are
  independent and can land in either order.

## Rebase record (same session, ~19:55Z)

PR #1027 (scanner's #1009 digest-gate) merged to main mid-flight and
overlapped my CHANGELOG/CONTRIBUTING/slo/runbook edits, reddening
tide with CONFLICTING (needs-rebase label). Rebased onto 010be02:

- CONTRIBUTING: main carried the count to 977 (948 + scanner's 29
  download-digest tests); mine adds 5, resolved to 982 - verified by
  discovery (982 tests, OK, 5 skipped).
- CHANGELOG: both bullet blocks kept (digest-gate bullets first,
  mine after) - the [Unreleased] section is a flat list, no
  ordering contract beyond the fold.
- Full battery re-run on the rebased tree: 982 Python OK, 37/37
  shell, count gate, changelog --check, jscpd 0, coverage 100.0%,
  formula 3/3, the three canary wiring suites together 14/14.

Note: the earlier watch-close comment on #1028 cited head 67952f1;
the rebase rewrote it to c37129e (plus session-notes aa25130). This
note is the correction of record.
