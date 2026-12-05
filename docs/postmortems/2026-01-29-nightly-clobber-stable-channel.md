# Postmortem: nightly goreleaser releases clobber the stable-channel formulae

**Date of incident:** 2026-01-29 (terminal instance 2026-12-04)
**Date of postmortem:** 2026-12-05
**Authors:** operations (automated audit)
**Severity:** P3 — see [severity-levels.md](../severity-levels.md)

> **Status: RESOLVED (2026-12-05).** Both upstream root-cause fixes have landed
> and hold: [kubestellar/console#25207](https://github.com/kubestellar/console/pull/25207)
> (merged 2026-12-04T06:55:12Z) withholds `HOMEBREW_TAP_TOKEN` on nightly
> releases so GoReleaser skips the brew publish for console nightlies, and
> [kubestellar/kubestellar-mcp#1417](https://github.com/kubestellar/kubestellar-mcp/pull/1417)
> (merged 2026-12-04T23:35:50Z, closing
> [kubestellar/kubestellar-mcp#1414](https://github.com/kubestellar/kubestellar-mcp/issues/1414))
> ports the same withhold to the mcp release workflow. The already-clobbered
> state was repaired by [PR #827](https://github.com/kubestellar/homebrew-tap/pull/827)
> (merged 2026-12-04T22:02:21Z), repinning all three formulae to their stable
> releases. Verification on 2026-12-05: **no nightly overwrite landed** — the
> console nightly and the mcp `Release` run (05:08Z) both ran under their
> fixes and left `Formula/` untouched; `kc-agent.rb` now tracks the v0.4.0
> stable release (published 2026-12-05T01:30:51Z, checksums verified against
> its `checksums.txt`) and the ops/deploy pair sits at 0.9.25 stable. This
> postmortem is filed per the `docs/slo.md` / `docs/severity-levels.md` policy
> that any incident exceeding the 2-hour rollback budget gets a postmortem
> regardless of severity level: the terminal instance ran 16h48m, ~8.4x that
> budget, and the class as a whole ran ~10.3 months. Tracked in
> [#839](https://github.com/kubestellar/homebrew-tap/issues/839).

---

## Summary

Since 2026-01-29, every nightly release in `kubestellar/console` and
`kubestellar/kubestellar-mcp` republished the same `Formula/*.rb` files their
stable releases publish to — kc-agent has no dedicated nightly formula, and the
`kubestellar-ops`/`kubestellar-deploy` pair publishes to the same stable files
rather than a nightly pair. For most of every day, `brew install`/`brew
upgrade` therefore served an untested-that-morning nightly build **on the
stable channel**, with nothing user-visible distinguishing it from a stable
release, and `brew upgrade` flip-flopped users between nightly and stable on
each rollover. The class ran 234 distinct clobber-days on `kc-agent.rb` and
127 on the ops/deploy pair before both upstream fixes landed on 2026-12-04.
No install ever broke — the defect was channel integrity, which is why it
survived ten months at P3 visibility while the repo's SLO framework measured
only install health.

---

## Impact

- **Duration (class):** 2026-01-29T05:30:18Z (first nightly overwrite,
  `dcbbb25`, kc-agent `v0.3.6-nightly.20260129`) → 2026-12-04T23:35:50Z (mcp
  fix merged; console fix landed earlier the same day) — ~10.3 months.
- **Duration (terminal instance):** 2026-12-04T05:14:49Z (mcp nightly clobbers
  the ops/deploy pair, `6a40955e`/`ee83e187`) → 2026-12-04T22:02:21Z
  (repin PR #827 merged) — **16h47m32s**, ~8.4x the 2-hour rollback SLO.
- **Affected formula(e):** all three — `kc-agent` (234 distinct clobber-days),
  `kubestellar-ops` and `kubestellar-deploy` (127 distinct clobber-days, always
  together in lockstep).
- **Affected platforms:** macOS and Linux, amd64 and arm64 — every platform
  `brew install`/`brew upgrade` serves, since the clobber rewrote the version
  and all four per-arch URL pins in each formula.
- **Users affected:** every user who installed or upgraded during a clobber
  window (typically 05:14Z to the next stable publish). The build delivered
  was a one-night pre-release binary presented as the stable channel, so the
  count is unmeasurable from this repository — no install fails, no issue is
  filed, and `brew info` showed no signal a user could act on.
- **Functionality lost:** channel integrity. `brew install kubestellar/tap/<formula>`
  did not deliver what its channel name promises (a stable, tagged release),
  and the README's documented quick-start version disagreed with the served
  binary on every clobber day. The README↔Formula lockstep invariants
  (`scripts/test_readme_formula_lockstep_invariants.py`, since 2026-08-31)
  cover `brew install` lines and status rows but **not** the quick-start
  `curl …/vX.Y.Z/start.sh` pin, so the README/formula disagreement was itself
  unguarded until the pin was repaired by hand
  ([#819](https://github.com/kubestellar/homebrew-tap/pull/819), then
  [#834](https://github.com/kubestellar/homebrew-tap/pull/834) for v0.4.0).

---

## Root Cause

The upstream release pipelines published Homebrew formula updates on **every**
release, nightly or stable, with no channel discrimination:

- `kubestellar/console`'s release workflow passed `HOMEBREW_TAP_TOKEN` to
  GoReleaser unconditionally, and its `.goreleaser.yaml` `brews:` block has a
  single publish target for `kc-agent` (no dedicated `kc-agent-nightly`
  formula). GoReleaser's own `skip_upload`-style token check already supports
  "publish only when the token is present"; the workflow simply never withheld
  it for nightly runs.
- `kubestellar/kubestellar-mcp`'s `release.yml` had the same shape for the
  `kubestellar-ops`/`kubestellar-deploy` pair.

The fix, found by sec-check on 2026-12-04
([kubestellar/console#25205](https://github.com/kubestellar/console/issues/25205),
ported as
[kubestellar/kubestellar-mcp#1414](https://github.com/kubestellar/kubestellar-mcp/issues/1414)),
is one line per side: withhold `HOMEBREW_TAP_TOKEN` on nightly releases, so
GoReleaser's existing skip logic leaves the formula untouched. Both PRs landed
2026-12-04 (#25207 at 06:55:12Z, mcp #1417 at 23:35:50Z).

From the tap's side the root cause was always invisible: goreleaserbot pushes
directly to `main` with no PR or review (the long-standing exception recorded
in `docs/slo.md`'s pre-merge-gate note), so each clobber landed user-facing
with only a post-hoc `Validate Formulae` push run as signal.

---

## Detection

**Detected 2026-09-13** by the scanner audit as
[#423](https://github.com/kubestellar/homebrew-tap/issues/423) — 7.5 months
after the class began, from tap git history, not from any alert.

The only detector that ever existed tap-side is the **non-fatal nightly-channel
WARN** in `scripts/validate_formulae.py` (`find_nightly_channel_warnings`,
landed 2026-09-17 in [PR #476](https://github.com/kubestellar/homebrew-tap/pull/476)):
a log line and `$GITHUB_STEP_SUMMARY` callout emitted whenever a single-channel
formula serves a `-nightly.*` version. It fired on every run during every
clobber day and paged no one — correctly, per its own design, because the fix
could not land in this repository. Nothing converted a *recurring* WARN into an
incident: the alert workflow (`scheduled-workflow-failure-issue.yml`) watches
run conclusions, and a clobbered formula passes every test the workflows run
(checksums, URLs, structure all validate — the version is simply nightly).

The terminal instance's detection is the same story one layer up: the WARN had
been printing `kc-agent.rb is currently serving a nightly build … the fix must
land in the upstream goreleaser config` since September, but the upstream issue
was only filed on **2026-12-04T03:17:36Z**, by the sec-check re-audit
([kubestellar/console#25205](https://github.com/kubestellar/console/issues/25205)),
after 78 more kc-agent clobbers and 50+50 on the ops/deploy pair had landed
since #423 was closed.

---

## Response

- 2026-01-29: first nightly overwrites land (`dcbbb25` kc-agent,
  `cae432d` mcp pair). Nobody notices: installs stay green, no alert exists,
  and the tap had no doc comparing the README pin to the served version.
- 2026-09-13T23:47:11Z: [#423](https://github.com/kubestellar/homebrew-tap/issues/423)
  filed by the scanner audit ("Nightly goreleaser releases clobber the stable
  kc-agent.rb formula"), with the correct root-cause analysis and two fix
  options (a dedicated nightly formula upstream, or skipping brew publishing
  for nightlies).
- 2026-09-17T01:11:54Z: [PR #476](https://github.com/kubestellar/homebrew-tap/pull/476)
  merged with `Closes #423` — but it landed **only the detection half** (the
  non-fatal WARN). Its own body states the root-cause fix lives in
  kubestellar/console's goreleaser config; no upstream issue was filed at the
  time. **The tracker closed while the cause remained unfixed, and the class
  ran untracked for 78 more days.**
- 2026-12-03: sec-check re-audit comment on #423 confirms the channel-mixing
  is still live (`kc-agent.rb` serving `0.3.44-nightly.20261203`) and that the
  gap had outlived its tracker; files the upstream root-cause issue with the
  exact one-line replacement
  ([kubestellar/console#25205](https://github.com/kubestellar/console/issues/25205)).
- 2026-12-04T06:55:12Z: console PR #25207 merged — withholds
  `HOMEBREW_TAP_TOKEN` on nightly releases. This stops future console
  overwrites but repairs nothing already on `main`.
- 2026-12-04 (day): strategist files [#826](https://github.com/kubestellar/homebrew-tap/issues/826)
  (repin the formulae; the README quick-start and the formulae disagree), scope-extended
  to all three formulae. The repin lands as
  [PR #827](https://github.com/kubestellar/homebrew-tap/pull/827) at
  **22:02:21Z**, restoring `kc-agent` 0.3.43 and the ops/deploy pair to 0.9.25,
  byte-identical to goreleaserbot's own stable-tag commits, checksums verified
  against each release's `checksums.txt`.
- 2026-12-04T23:35:50Z: mcp PR #1417 merged (the same withhold, ported),
  closing kubestellar-mcp#1414 — the second and last root-cause half.
- 2026-12-05T01:30:51Z: console v0.4.0 stable published; goreleaserbot repins
  `kc-agent.rb` to 0.4.0 (`d2f4964`) — the stable publish path working as
  designed.
- 2026-12-05 (verification): **no nightly overwrite landed.** The Dec-5
  console nightly and the mcp `Release` run at 05:08:48Z both ran under their
  fixes and left `Formula/` untouched (formulae: `kc-agent` 0.4.0, ops/deploy
  0.9.25; the mcp release job's `Run GoReleaser` step succeeded without a brew
  publish). Both fixes hold on their first nightly cycle.
- No [Formula Rollback Runbook](../../runbooks/formula-rollback.md) invocation
  applied to the class while it was live: the runbook's triggers are broken
  installs, and installs never broke. The one-shot repin (#827) did follow the
  runbook's Option A shape (repin via PR, DCO, immediate open) once the
  terminal instance was scoped.

---

## Timeline

| Time (UTC) | Event |
|------------|-------|
| 2026-01-29T05:30:18Z | First nightly overwrite of `kc-agent.rb` (`dcbbb25`, `v0.3.6-nightly.20260129`) |
| 2026-01-29T14:29:20Z | First nightly overwrite of the mcp pair (`cae432d`, `v0.8.2-nightly.20260129`) |
| 2026-09-13T23:47:11Z | [#423](https://github.com/kubestellar/homebrew-tap/issues/423) filed (scanner audit): root cause correctly identified, two fix options named |
| 2026-09-17T01:11:54Z | [PR #476](https://github.com/kubestellar/homebrew-tap/pull/476) merged, `Closes #423` — detection-only (non-fatal WARN); the upstream root-cause issue was **not** filed |
| 2026-09-17 → 2026-12-03 | 78 more kc-agent clobbers and 50+50 ops/deploy clobbers land, each printing the WARN, none tracked as an incident |
| 2026-12-03 | sec-check re-audit comment on #423: channel-mixing still live, gap outlived its tracker; upstream issue filed with the exact fix |
| 2026-12-04T03:17:36Z | [kubestellar/console#25205](https://github.com/kubestellar/console/issues/25205) filed (sec-check): withhold `HOMEBREW_TAP_TOKEN` on nightlies |
| 2026-12-04T05:14:49Z | mcp nightly clobbers `kubestellar-ops.rb`/`kubestellar-deploy.rb` to `0.9.26-nightly.20261204` (`6a40955e`, `ee83e187`) — **terminal instance begins** |
| 2026-12-04T05:22:21Z | console nightly clobbers `kc-agent.rb` to `0.3.44-nightly.20261204` (`57ede716`) |
| 2026-12-04T06:55:12Z | [console PR #25207](https://github.com/kubestellar/console/pull/25207) merged: nightly releases no longer publish to the tap |
| 2026-12-04T22:02:21Z | [PR #827](https://github.com/kubestellar/homebrew-tap/pull/827) merged: all three formulae repinned to stable — **user-facing window closes (16h47m32s)** |
| 2026-12-04T23:35:50Z | [mcp PR #1417](https://github.com/kubestellar/kubestellar-mcp/pull/1417) merged: the same withhold ported; kubestellar-mcp#1414 closed |
| 2026-12-05T01:30:51Z | console v0.4.0 stable published; `kc-agent.rb` repinned to 0.4.0 by goreleaserbot (`d2f4964`) |
| 2026-12-05T05:08:48Z | mcp `Release` scheduled run completes green **without touching `Formula/`** — first nightly-cycle proof the mcp fix holds |
| 2026-12-05 | Console nightly likewise leaves the tap untouched; both fixes verified on their first cycle. This postmortem filed ([#839](https://github.com/kubestellar/homebrew-tap/issues/839)) |
| — | **Resolved.** Class duration ~10.3 months (2026-01-29 → 2026-12-04); terminal instance 16h48m. Remaining follow-ups in the Action Items table. |

---

## What Went Well

- The root-cause analysis was **correct from day one**: #423's 2026-09-13 body
  named both viable fixes (dedicated nightly formula, or skip brew publishing
  for nightlies) and named the correct repository for each. No investigation
  effort was wasted on tap-side theories.
- The detection that did exist (the WARN, #476) was honest about its own
  limits — its message named the upstream repo and the class of fix needed,
  which is exactly what made the 2026-12-03 re-audit fast.
- Once an upstream issue existed, the fix chain was fast and clean: #25205
  filed 2026-12-04T03:17Z → #25207 merged 06:55Z the same morning; the mcp
  port (#1414 → #1417) followed within the day; the tap-side repin (#827)
  landed in between, byte-identical to goreleaserbot's own stable-tag commits
  so the next stable publish applied cleanly on top (which it did, to v0.4.0,
  three hours later).
- Both fixes were verified on their **first nightly cycle** (Dec 5), not just
  assumed from the merge.

---

## What Went Poorly

- **A tracker was closed by a half-fix.** #476 used `Closes #423` while its
  own body said the root cause lived upstream, and no upstream issue was filed
  at close time. The gap then ran untracked for 78 days. A closing keyword
  should not outlive the scope it closes; the half that remains needs its own
  tracker in the repo that owns it.
- **The only detector was non-fatal, and nothing escalated recurrence.** A
  WARN that prints on every run for 78 consecutive days is an incident by any
  reasonable reading, but no mechanism — human review cadence, a recurring-WARN
  counter, or a scheduled audit — treated it as one.
- **The channel-integrity defect had no SLI.** `docs/slo.md`'s SLIs measure
  install/CI health; both stayed green through every clobber, so the 2-hour
  rollback budget was never even measurable for this class. The incident only
  became visible to the SLO framework at its terminal instance, when a human
  finally read the WARN as an incident.
- **The upstream fix sat findable for 2.5 months.** The WARN's own text named
  the upstream repo and fix shape from 2026-09-17; the upstream issue was
  filed only on 2026-12-04, by which point the tap had absorbed 78+50+50 more
  overwrites. Detection without routing to the fix owner is detection that
  does not close.

---

## Where We Got Lucky

- The nightly builds were installable and functional — a broken nightly
  artifact under this class would have been a P1 (`brew install` broken for
  all platforms) with the same zero-alert profile, and the same 10-month
  exposure window.
- The terminal instance landed against a stable release only one day away:
  console v0.4.0 published 2026-12-05T01:30:51Z, so even without the manual
  repin (#827), the kc-agent half would have self-repaired within hours. The
  mcp pair had no such release pending (last stable 2026-11-29) and would have
  served the Dec-4 nightly indefinitely.
- goreleaserbot's stable-tag formula commits are structurally identical to its
  nightly ones, which is what made the #827 repin byte-identical to history
  and therefore zero-drift for the next publish.

---

## Action Items

| Action | Type | Owner | Due | Issue |
|--------|------|-------|-----|-------|
| ~~Withhold `HOMEBREW_TAP_TOKEN` on nightly releases (console)~~ | prevent | console maintainers | — | Done — [kubestellar/console#25207](https://github.com/kubestellar/console/pull/25207) (merged 2026-12-04T06:55:12Z) |
| ~~Port the tap-token withhold to the mcp release workflow~~ | prevent | mcp maintainers | — | Done — [kubestellar/kubestellar-mcp#1417](https://github.com/kubestellar/kubestellar-mcp/pull/1417) (merged 2026-12-04T23:35:50Z, closing #1414) |
| ~~Repin all three formulae to their stable releases~~ | mitigate | this tap | — | Done — [PR #827](https://github.com/kubestellar/homebrew-tap/pull/827) (merged 2026-12-04T22:02:21Z, byte-identical to goreleaserbot's stable-tag commits) |
| ~~Verify both fixes on their first nightly cycle~~ | verify | this tap | 2026-12-05 | Done — 2026-12-05: no nightly overwrite landed; `kc-agent.rb` at 0.4.0 stable, ops/deploy at 0.9.25 stable |
| Keep the nightly-channel WARN as the regression detector for this class (a recurrence prints it on the next `Validate Formulae` run; the drift test added with this postmortem pins that it stays) | detect | this tap | ongoing | [#839](https://github.com/kubestellar/homebrew-tap/issues/839) |
| Decide whether `scripts/test_lockstep_nightly_tolerance_invariants.py`'s one-day nightly-rollover tolerance branch is still wanted now that nightlies no longer touch the stable files (tightening it would fire on any regression of the upstream withholds — arguably the point) | prevent | maintainers | — | [#839](https://github.com/kubestellar/homebrew-tap/issues/839) |
| Decide whether a dedicated nightly formula (`kc-agent-nightly`) should exist upstream for users who *want* the nightly channel — the #423 alternative, now optional rather than corrective | process | console maintainers | — | [kubestellar/homebrew-tap#423](https://github.com/kubestellar/homebrew-tap/issues/423) (closed; re-open only if wanted) |
