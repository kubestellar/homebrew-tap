# telemetry session: tap #939 second-surface detector (branch telemetry/pr-surface-detector-939)

Date: 2026-12-10/11 (~23:05-04:30Z). Repo rotation: homebrew-tap
(fresh telemetry coverage; prior tap session #957/#958 same day,
which left the audit-summary record half pending tide - watched, no
action needed this session).

## Fix-before-new sweep

- /data/last-actionable.json: tap #939 actionable and unclaimed
  (quality-labeled but the wiring half is CI-observability work;
  claim relay accepted). Other tap items: #957 covered-by-PR (mine),
  #837 parked workflows-lane, #941 dedupe hold. Out-of-repo items
  not telemetry scope or claimed by other lanes.
- PR #958 (mine, prior session): OPEN, all checks green, tide
  pending. Not merged, correctly.

## The work (issue #939, the pushable remainder)

#940 landed the caveat half: both docs carry the PR-surface caveat
and test_pr_surface_caveat_matches_dorny_state pins it to the dorny
filter state. But the pin's own docstring says the caveat must come
out "once the filter (or an actionlint.yml step) covers workflow-only
diffs" - and _dorny_covers_workflows reads only validate-formulae.yml.
The #939 recommendation is an ACTIONLINT step, a shape that filter
read cannot see: a workflows-capable lane landing the step would have
left the pin demanding a caveat that is false. Mirrored drift, by
construction.

Fix: _pr_verdict_reaches_workflow_only_prs = dorny OR actionlint
step; _actionlint_runs_this_suite(workflow_text=None) keys on an
executed line invoking the suite (SUITE_INVOCATION_RE: -p pattern or
direct python3 scripts/test_...py, comments excluded). Four new
tests, synthetic-text style (workflow_text override, the
test_check_workflow_paths.py RepoTests convention - do NOT mutate
the repo tree in tests): two flip spellings, comment-only no-flip,
real-tree-no-wiring guard.

Red-first battery (all verified this session):
- detector stubbed False -> 2 flip tests fail
- regex never-matches -> 2 flip tests fail
- comment filter dropped -> comment test fails
- recommended step planted in actionlint.yml -> caveat test fails
  both docs with drop-the-caveat message (the wiring PR's cue)

Docs: both caveat paragraphs now name the workflow-paths job as the
fix and state the both-surfaces derivation (so the wiring PR knows
it must drop the caveat in the same change). Changelog fragment
fixed-pr-surface-detector-939.md.

## What remains (not this lane)

The workflow step itself (actionlint.yml workflow-paths job running
the suite) lives under .github/workflows/** - this lane's token
cannot push it. It stays specced in #939 for a workflows-capable
lane (scanner) or a maintainer. When it lands, this suite runs in
that very step, the caveat test fails both docs, and the wiring PR
drops the caveat - the flip is now reachable, which is the point.

## Local battery on the branch

713 python tests (709 + 4 new), 36 shell tests, jscpd 0 clones,
all five workflow gates green, drift suite 14 tests green. Coverage
gate: the suite is a test module, not on the 100% ratchet (test_*
files are excluded by design), so no coveragerc edit needed.
