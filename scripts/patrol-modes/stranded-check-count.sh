# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# stranded-check-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The mode's contract docs and body moved here at its
# creation (not moved from the monolith: the monolith was already
# split, so this file follows the per-mode shape the split
# established).
#   startup_failure_patrol.sh stranded-check-count
#     The stranded-check observer (the cross-PR cancellation class,
#     issue #1147's folded operations finding, the detection half of
#     ci-maintainer's #1158): counts PR-gating checks stranded by a
#     cancelled `pull_request_target` run that is the NEWEST run of
#     its (workflow, head-branch) pair on a branch whose PR is still
#     OPEN. No existing detector can see this class - a cancelled run
#     has no conclusion the failure arms read (the canary's failure
#     window counts `failure`/`startup_failure`, list-runs and
#     event-caller-failure-count filter those same conclusions, the
#     stuck-queued window holds runs that never concluded, and
#     weekly-stale reads the newest run's AGE, which a cancelled
#     newest run satisfies as "fresh") - so a cancelled run sits
#     invisible in the Actions tab while the check it never produced
#     holds back a merge (the live evidence: #1158's seven cross-PR
#     cancellations since 2026-10-05, two of them stranding
#     `Verify PR Title` on open PRs #1154/#1155 right now, all found
#     by manual Actions-API analysis, not by any alert this
#     repository runs).
#     The discriminator (why a bare `cancelled` count is not the
#     alarm): the same-PR supersede - a newer `synchronize`/`edited`
#     event cancelling that PR's own older run - is the concurrency
#     group working as intended, and the canceller's own run always
#     follows on the same branch, so the pair's newest run is the
#     green canceller. A stranded check is the state where the newest
#     run of a pair is itself the cancelled one, and the branch's PR
#     is still open (a merged or closed PR's branch is nobody's
#     gating surface anymore).
#     The walk: one paged query over
#     `repos/<repo>/actions/runs?event=pull_request_target&created=<since>..<until>`
#     (BOTH bounds server-side, the event-caller mode's clock
#     discipline; window default 26h, overridable via
#     STRANDED_CHECK_WINDOW_HOURS), projecting each run to its
#     workflow id, head branch, head-repository owner and conclusion
#     with a `# page_runs <n>` raw-count marker for pagination (the
#     RAW count is the pagination key, the #846 class's page-ceiling
#     contract: a page-cap-exhausted walk is FATAL, never a truncated
#     clean window). The API pages newest-first, so the FIRST occurrence of
#     a (workflow, branch) pair in the walk IS that pair's newest run
#     - no per-branch re-query finds the newest. Each candidate (a
#     pair whose newest run concluded `cancelled`) is resolved by one
#     bounded `pulls?head=<owner>:<branch>&state=open` query; a
#     non-empty answer is a stranded check. <owner> is the run's OWN
#     head-repository owner (the projection's fourth field,
#     .head_repository.owner.login): this repository HAS
#     pull_request_target runs on fork heads (the Actions API serves
#     thirteen of them - test/patrol-policy-cutoff under
#     ChinesePrince07, fix/issue-858 under kr-subh, all found by
#     manual analysis), and resolving such a run against
#     REPOSITORY's owner half queries the wrong owner and silently
#     drops the candidate (pulls?head=kubestellar:fix/issue-858
#     answers zero rows while the fork PR lives under kr-subh). A
#     run with no head-repository owner (the API can omit the
#     object) falls back to REPOSITORY's owner half, the same-repo
#     default.
#     Exit contract: 0 on a successful query whether the count is
#     zero or non-zero (a non-zero count is the detected state; the
#     alarm branch belongs to the caller), exit 1 on a failed or
#     unparsable query, a non-numeric STRANDED_CHECK_WINDOW_HOURS, or
#     a page-cap-exhausted walk, with NO count line, so a dead query
#     can never read as a clean window - the same dead-query-reds-
#     the-detector polarity every mode in this script carries.
#     The workflow half is parked for a workflows-capable lane or a
#     maintainer (this lane's token cannot push workflow files): a
#     `Check for stranded checks` step of `alert-canary.yml` reading
#     the count and filing the tracker, with `STRANDED_CHECK_*` legs
#     in the CANARY_SUMMARY record. The record half HAS landed: the
#     canary-summary mode of scripts/workflow_failure_notify.sh
#     reads STRANDED_CHECK_STATUS / STRANDED_CHECK_RUN_COUNT /
#     STRANDED_CHECK_ACTION (each defaulting to the literal unknown,
#     guarded by the vocabulary and status/count and status/action
#     coherence checks the stuck legs established, case 21 of
#     scripts/test_workflow_failure_notify_canary_summary.sh), so
#     the wiring PR inherits a tested contract instead of inventing
#     one - the record-side-first order every window family took,
#     held to the unwired state in both directions by
#     scripts/test_canary_summary_stranded_wiring_doc_drift.py.
#     scripts/test_script_docstring_
#     wiring_doc_drift.py holds this header to the parked state in
#     both directions until it lands, and the landing PR flips the
#     header with it. The structural fix landed as PR #1159
#     (issue #1158): pr-verifier.yml's group is keyed on the PR
#     number, so future bursts no longer cancel across PRs; this
#     mode remains the coverage for the class (a re-introduced
#     shared group strands checks again) and for residue a burst
#     leaves behind.

# The stranded-check observer (the cross-PR cancellation class, the
# detection half of #1158 - issue #1147's folded operations finding):
# counts PR-gating checks stranded by a cancelled `pull_request_target`
# run that is the newest run of its (workflow, head-branch) pair on a
# branch whose PR is still open. No existing detector can see a
# cancelled run: the failure arms read conclusions it does not have,
# and the stale arms read ages it does satisfy. The mode is preventive
# coverage for the class's next burst (#1158 recorded seven cross-PR
# cancellations since October; the weekly dependabot burst is the
# recurring source).
require REPOSITORY
# A non-numeric STRANDED_CHECK_WINDOW_HOURS would make `date -u -d`
# fail silently, the API would answer the broken window with an empty
# page, and the mode would report a clean window it never checked -
# the exact false all-clear the exit-1 contract exists to prevent (the
# LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS and EVENT_CALLER_WINDOW_HOURS
# guards, applied here the same way). Leading zeros are rejected in
# the same breath: a digit-only '08'/'09' would pass a bare digit
# guard but bash's arithmetic reads a leading-zero literal as OCTAL
# (08 is "value too great for base"), leaving the epoch unset, the
# '@${...}' since-bound expanding EMPTY and the query going out with
# no lower bound - the same false all-clear shape. '0' is rejected
# too: a zero window measures nothing (the message says positive),
# and '010' must read as ten hours, not the eight an octal read
# would silently narrow it to. The arithmetic below carries 10# as
# the belt to this braces: the guard rejects the shape, and any value
# that ever slips through still parses base 10 (the sibling modes'
# EVENT_CALLER_WINDOW_HOURS hole, out of scope for this PR, is why
# both layers exist here).
stranded_window_hours="${STRANDED_CHECK_WINDOW_HOURS:-$STRANDED_CHECK_DEFAULT_WINDOW_HOURS}"
case "$stranded_window_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: stranded-check-count: STRANDED_CHECK_WINDOW_HOURS must be a positive integer (got '${stranded_window_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
# The walk's clock is the `now` line's ISO instant (the same env
# clock every window mode reads), floored to the second, so the mode
# cannot drift onto a different clock shape. BOTH window bounds are
# stated server-side (the event-caller mode's discipline): an
# open-ended page serves the repository's NEWEST matching runs, so a
# historical by-hand query would page through every newer run first.
stranded_now_epoch="$(date -u -d "$now" +%s)"
# 10# forces base 10: an all-digit value with a leading zero must
# read as decimal hours, never as the octal literal bash's arithmetic
# would otherwise parse (the guard above rejects those shapes, this
# keeps the arithmetic honest for every shape that reaches it).
stranded_since_epoch="$(( stranded_now_epoch - 10#$stranded_window_hours * 3600 ))"
stranded_since="$(date -u -d "@${stranded_since_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
stranded_until="$(date -u -d "@${stranded_now_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
# The candidate set: newest-per-pair conclusions, read from the paged
# walk. A pair is (<workflow_id>, <head_branch>) - the same workflow
# on two branches is two pairs - keyed "<wf_id>|<branch>" (a branch
# name cannot contain "|", git ref rules forbid it, so the key splits
# back losslessly). The API pages newest-first, so the FIRST
# occurrence of a key in the walk is that pair's newest run: keys are
# only inserted when absent, a later (older) run of the same pair
# never overwrites the first. Membership is checked with the key
# wrapped in newlines (the list's own separator) so one key can never
# prefix-match another.
stranded_nl='
'
stranded_seen_keys=""
stranded_candidate_keys=""
stranded_page=1
stranded_fetched_total=0
while [ "$stranded_page" -le "$STRANDED_CHECK_MAX_PAGES" ]; do
  stranded_page_json=""
  # gh's stderr goes to a scratch file, NOT into the captured page
  # (the #1538 shape the stuck mode fixed): a gh that succeeds while
  # warning must not read as an unparsable page, and a failed query's
  # diagnostic stays exact.
  stranded_gh_stderr="$(mktemp)"
  if ! stranded_page_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/runs?event=pull_request_target&created=${stranded_since}..${stranded_until}&per_page=100&page=${stranded_page}" \
    --jq '["# page_runs \(.workflow_runs | length)"] + [.workflow_runs[] | "\(.workflow_id)|\(.head_branch)|\(.head_repository.owner.login // "")|\(.conclusion)"] | .[]' 2>"$stranded_gh_stderr")"; then
    echo "startup_failure_patrol.sh: stranded-check-count: gh api failed for repo=${REPOSITORY} page=${stranded_page} window=${stranded_since}..${stranded_until}: $(cat "$stranded_gh_stderr")" >&2
    rm -f "$stranded_gh_stderr"
    exit 1
  fi
  if [ -s "$stranded_gh_stderr" ]; then
    cat "$stranded_gh_stderr" >&2
  fi
  rm -f "$stranded_gh_stderr"
  stranded_page_runs="$(printf '%s\n' "$stranded_page_json" | sed -n 's/^# page_runs //p')"
  case "$stranded_page_runs" in
    ''|*[!0-9]*)
      echo "startup_failure_patrol.sh: stranded-check-count: unparsable page_runs marker for repo=${REPOSITORY} page=${stranded_page} (got '${stranded_page_runs}')" >&2
      exit 1
      ;;
  esac
  stranded_fetched_total=$(( stranded_fetched_total + stranded_page_runs ))
  while IFS= read -r stranded_line; do
    [ -n "$stranded_line" ] || continue
    case "$stranded_line" in
      '# '*)
        continue
        ;;
    esac
    # Each projected line is "<wf_id>|<branch>|<owner>|<conclusion>"
    # (the owner is the run's head-repository owner, empty when the
    # API omits the object). A line that does not carry all four
    # fields is an unparsable page (stub drift or a corrupt
    # response), never a silent undercount.
    case "$stranded_line" in
      *"|"*"|"*"|"*)
        ;;
      *)
        echo "startup_failure_patrol.sh: stranded-check-count: unparsable run line '${stranded_line}' for repo=${REPOSITORY} page=${stranded_page}" >&2
        exit 1
        ;;
    esac
    stranded_wf_id="${stranded_line%%|*}"
    stranded_rest="${stranded_line#*|}"
    stranded_branch="${stranded_rest%%|*}"
    stranded_rest="${stranded_rest#*|}"
    stranded_head_owner="${stranded_rest%%|*}"
    stranded_conclusion="${stranded_rest#*|}"
    stranded_key="${stranded_wf_id}|${stranded_branch}"
    # Newest-first walk: the first occurrence of a key is the pair's
    # newest run. Only insert when absent, so an older run of the
    # same pair (the benign supersede) never overwrites the newest.
    # The candidate list carries the newest run's head owner with
    # the key ("<key>|<owner>") so the resolution step resolves
    # against the owner the run actually ran from (fork heads:
    # pulls?head=<repo-owner>:<fork-branch> answers zero rows while
    # the PR lives under the fork's owner).
    case "${stranded_nl}${stranded_seen_keys}${stranded_nl}" in
      *"${stranded_nl}${stranded_key}${stranded_nl}"*)
        ;;
      *)
        stranded_seen_keys="${stranded_seen_keys}${stranded_key}${stranded_nl}"
        if [ "$stranded_conclusion" = "cancelled" ]; then
          stranded_candidate_keys="${stranded_candidate_keys}${stranded_key}|${stranded_head_owner}${stranded_nl}"
        fi
        ;;
    esac
  done <<EOFSC1
$stranded_page_json
EOFSC1
  # A page that came back short is the last page: the API has no
  # more matching runs. The RAW page count (all
  # pull_request_target runs the API returned, before any
  # grouping) is compared against 100 so a full page still pages on.
  if [ "${stranded_page_runs:-0}" -lt 100 ]; then
    break
  fi
  stranded_page=$(( stranded_page + 1 ))
done
# Cap-exhausted walk: fatal, with the numbers the contract names.
# The candidate count so far is deliberately NOT printed as run_count
# (the alarm contract reads run_count as a measured window; a capped
# one is a truncated measurement, and its missing pages could hold
# the canceller that would de-strand a candidate - the exact false
# alarm the #846 class's contract forbids, inverted).
if [ "$stranded_page" -gt "$STRANDED_CHECK_MAX_PAGES" ]; then
  echo "startup_failure_patrol.sh: stranded-check-count: page cap exhausted for repo=${REPOSITORY} window=${stranded_since}..${stranded_until}: fetched ${STRANDED_CHECK_MAX_PAGES} full pages (${stranded_fetched_total} raw runs) without a partial page; raise STRANDED_CHECK_MAX_PAGES (currently ${STRANDED_CHECK_MAX_PAGES} pages x 100 runs) so the mode reports the whole window - a truncated window must never read as a clean one (#846's page-ceiling class)" >&2
  exit 1
fi
# stranded_urlencode <string> - percent-encode <string> for ONE query
# parameter value (issue #1166, the console-kb buildPullsByHeadUrl
# encodeURIComponent port the tap mode dropped). The head_branch is an
# outside PR author's chosen git ref name: git ref rules allow & = ? #
# + % (only space, ~ ^ : ? [ \, .., @{ and a trailing .lock are
# forbidden), and jq's string interpolation carries them through
# verbatim, so an unencoded branch named `evil&state=closed` makes the
# resolution query read
#   pulls?head=<owner>:evil&state=closed&state=open&per_page=1
# and GitHub honors the FIRST duplicate query parameter (verified live
# against this repository, read-only): state flips to closed, the open
# PR reads as absent, the candidate drops from the count and the mode
# prints run_count=0 - a false clean window for the exact class this
# mode exists to detect. Encoding the reserved set makes the branch
# inert: %26state%3Dclosed is one literal head value, not a second
# parameter. The encoded form answers identically for every legal
# branch name (verified live: head=kr-subh:fix%2Fissue-858 returns the
# same row the raw form does, and gh's own client accepts both; only
# the encoded form is correct for EVERY caller, the URI-spec argument
# the kb sibling records on its own builder). The space-only replace
# shape is deliberately NOT used: spaces are already impossible in a
# git ref, and the reserved set below is what actually changes the
# query's meaning. printf %s, not echo: a branch like `-n` must never
# read as a flag. sed over a byte stream, not bash ${var//}: a literal
# & in a replacement is special under bash 5.2's patsub_replacement,
# and the replacements here contain % (md_escape_field's rule).
stranded_urlencode() {
  printf '%s' "$1" | sed \
    -e 's/%/%25/g' \
    -e 's/&/%26/g' \
    -e 's/+/%2B/g' \
    -e 's/?/%3F/g' \
    -e 's/#/%23/g' \
    -e 's/;/%3B/g' \
    -e 's/:/%3A/g' \
    -e 's/=/%3D/g'
}
# Open-PR resolution: one bounded query per candidate. A non-empty
# answer (the API returns the open PR rows) is a stranded check; an
# empty array is a benign supersede on a closed or merged PR's
# branch. The query resolves against the run's OWN head owner (the
# candidate line's third field: a fork-head run's PR lives under the
# fork's owner, and pulls?head=<repo-owner>:<fork-branch> answers
# zero rows, silently dropping the candidate), falling back to
# REPOSITORY's owner half when the run carried no head owner (the
# same-repo default). The failed query is fatal like the walk's own
# (a dead resolution query must not read as "no open PR" - the
# candidate would be dropped from the count, and the count is the
# alarm). The head value is percent-encoded (issue #1166, the
# stranded_urlencode contract above): the branch is attacker-chosen
# and rides inside ONE query parameter, so no character of it may
# reach the URL as a parameter separator.
stranded_count=0
while IFS='|' read -r stranded_wf_key stranded_branch stranded_head_owner; do
  [ -n "$stranded_wf_key" ] || continue
  stranded_owner="${stranded_head_owner:-${REPOSITORY%%/*}}"
  stranded_pr_stderr="$(mktemp)"
  if ! stranded_pr_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/pulls?head=$(stranded_urlencode "${stranded_owner}:${stranded_branch}")&state=open&per_page=1" \
    --jq 'length' 2>"$stranded_pr_stderr")"; then
    echo "startup_failure_patrol.sh: stranded-check-count: gh api failed resolving open PR for branch=${stranded_branch} repo=${REPOSITORY}: $(cat "$stranded_pr_stderr")" >&2
    rm -f "$stranded_pr_stderr"
    exit 1
  fi
  if [ -s "$stranded_pr_stderr" ]; then
    cat "$stranded_pr_stderr" >&2
  fi
  rm -f "$stranded_pr_stderr"
  case "$stranded_pr_json" in
    ''|*[!0-9]*)
      echo "startup_failure_patrol.sh: stranded-check-count: unparsable open-PR answer '${stranded_pr_json}' for branch=${stranded_branch} repo=${REPOSITORY}" >&2
      exit 1
      ;;
  esac
  if [ "$stranded_pr_json" -gt 0 ]; then
    stranded_count=$(( stranded_count + 1 ))
  fi
done <<EOFSC2
$stranded_candidate_keys
EOFSC2
printf 'run_count=%s\n' "$stranded_count"
