# telemetry session: tap #1097 - two live records with no doc index

Date: 2026-12-17 (~09:30-10:00Z). Repo rotation: homebrew-tap
(least recently covered: tap's last telemetry merge was PR #1080
Dec 16 17:33Z, while console-kb #4307 merged Dec 17 06:35Z, mcp
#1705 Dec 17, console-marketplace #1420-branch Dec 17, console
#25985 Dec 16, docs #8037 Dec 16). Clone: /tmp/homebrew-tap.

## The finding (tap #1097, filed 09:32Z)

Two live `*_SUMMARY:` records with ZERO documentation surface while
every sibling has an SLO entry held there by a doc-drift suite:

- VERIFY_PR_TITLE_SUMMARY (scripts/verify_pr_title.sh, the
  "Validate PR title" step of pr-verifier.yml): live since #735
  (2026-10-13, scripts-only). Verified live: run 50009565757 (pass
  leg, 2026-12-17T08:23Z), run 49332752153 (fail leg, the rejected
  title "security(ci): ..." from scanner/fix-1009's earlier title,
  2026-12-14T16:20Z). The fail leg is the record's whole value: a
  rejected title's only fixed-shape observable.
- BREW_AUDIT_SUMMARY (scripts/brew_audit_all.sh, "brew audit
  --strict (all formulae)" step of brew-ci.yml): live since #544
  (2026-09-23, scripts-only). Verified on scheduled run 49992296066:
  two lines (one per OS), warned_count=3 carrying the #515
  redundant_version tolerance count, failed_formula=null.

Both landings were scripts-only (verified `git show --stat`: 2 files
each, script + test, no docs), so neither PR had a docs half to
forget; the index just never happened. 33 doc-drift suites read
docs/slo.md; none reads either record name.

## The fix (branch telemetry/pr-title-record-doc-index, PR follows)

- docs/slo.md: two bullets in the Formula CI health run - the
  brew-audit entry (namesake step, the #515 warned_count tolerance,
  failed_formula triage legs, live-run evidence) and a new
  "PR-gate health" entry for the title record (both exit paths, the
  bounded title_length choice, the reject-path triage value).
- CONTRIBUTING.md: the local-gates bash block gains the title
  check's reproduction command (PR_TITLE='fix: correct typo'
  scripts/verify_pr_title.sh, verified working), and the wrapper
  paragraph names the record; count 1105 -> 1110 (my 5 new tests).
- scripts/test_summary_record_doc_index_drift.py: 5 arms, both
  directions per record.
- changelog.d/improved-summary-record-doc-index-1097.md folded into
  [Unreleased]/Fixed.

## Detector subtlety (the one design lesson this session)

The family's invocation_lines detector (non-comment line naming the
script) is NOT sufficient for brew-ci.yml: its on.push.paths and
dorny filter lists legitimately name brew_audit_all.sh on non-comment
YAML list entries, so a bare name-mention detector reads the record
as wired the day its run: invocation is dropped - the exact flip the
unwired arm exists to catch. The sibling (test_scan_summary_*) never
faced this because its script appears only on run: lines. Fix:
scope the wiring act to `run:[^\n#]*<script>` (an executed run line
naming the script). Verified the unwired direction goes red for BOTH
records after the fix.

## Red-first verified (all directions)

- Docs stashed entirely: 3 arms red (both SLO records + both
  CONTRIBUTING arms).
- SLO bullets only stripped: SLO arm red. CONTRIBUTING only
  stripped: both CONTRIBUTING arms red.
- brew-ci.yml run: invocation removed: test_slo_drops_unwired_records
  red. pr-verifier.yml run: invocation removed: same arm red (+2
  skips, the CONTRIBUTING arms' wired-only guards).
- Script deleted: wiring-state anchor red + unwired arm red.
- Pristine: 5/5 green.

## Gates

python 1110/1110 OK (13 skipped, the tree's own skip set) at 100.0%
coverage; shell 40/40; jscpd 0 clones at baseline 0 (the ratchet
caught a 14-line docstring-tail clone against test_scan_summary_
wiring_doc_drift.py on the first cut - reworded the discovery
paragraph, exactly the ratchet's job); count gate green at 1110;
changelog --check clean; workflow gates (paths/timeouts/mode-env/
step-output/mode-arm) all OK; validate_formulae 3/3. kcov not on
this host - CI's shell coverage gate is authoritative there.

## Filing mechanics

- Issue #1097 created via relay (filed-for-help marker stamped as
  always); start-record comment posted with hive:start marker.
- No workflow files touched (both records' workflow halves already
  live; this change only indexes them).

## Next-session pointers

- If the PR merges, verify the SLO bullets render and the count 1110
  survives any concurrent suite add (the #995 merge-race class: two
  PRs each green at their own head, only the combined main drifts -
  rerun check_contributing_count_drift.py after any neighbor merge).
- The alert-canary.yml slice-A re-point (PR #1095, merged Dec 17
  08:35Z) leaves #1092's slices B and C for scanner's lane.
