## SLOs (Service Level Objectives) - core targets

- **Formula CI health ≥ 99%** measured over a rolling 30-day window of merges to `main`.
  A red `main` check on `brew-ci.yml` or `validate-formulae.yml` means the next
  `brew install`/`brew upgrade` for at least one formula is very likely broken for
  end users — treat every `main` failure as a candidate incident, not routine noise.
  **One confirmed exception:** a `brew audit --strict` failure whose only
  finding is `` `version X.Y.Z` is redundant with version scanned from URL ``
  is a cosmetic lint finding tied to `goreleaserbot`'s stable-version-tag
  formula bumps, not a broken install — see the
  [Known Recurring Failure Signatures](../../runbooks/scheduled-workflow-failure/README.md#known-recurring-failure-signatures)
  table in the Scheduled Workflow Failure Runbook (confirmed at
  [#426](https://github.com/kubestellar/homebrew-tap/issues/426) and
  [#511](https://github.com/kubestellar/homebrew-tap/issues/511)).
- **Formula CI health on `ubuntu-latest` is resolved, not currently 0%:** the
  `brew-ci.yml` "untrusted tap" Linux outage described here previously
  ([#373](https://github.com/kubestellar/homebrew-tap/issues/373), escalating
  [#322](https://github.com/kubestellar/homebrew-tap/issues/322)) was fixed by
  [#487](https://github.com/kubestellar/homebrew-tap/pull/487) and confirmed
  green through [#490](https://github.com/kubestellar/homebrew-tap/pull/490)
  (both `ubuntu-latest` and `macos-latest` legs green on `main`). All three
  referenced issues are closed.
- **Formula drift health** is now re-verified daily even absent a
  `Formula/**` diff: `validate-formulae.yml` gained a daily `schedule:`
  trigger (`43 7 * * *`, offset from `brew-ci.yml`'s `17 6 * * *` and
  `fuzz.yml`'s `0 8 * * 1`), closing the gap tracked in
  [#508](https://github.com/kubestellar/homebrew-tap/issues/508). A break
  with **no matching Formula diff** — e.g. an upstream
  [`kubestellar-mcp`](https://github.com/kubestellar/kubestellar-mcp) release
  being deleted/re-tagged/pruned, a transient CDN/host 404 on the pinned
  release URL, or a yanked binary after its `sha256` was already pinned — is
  now caught by this scheduled run within the ≤15-minute detection SLO below,
  and a failed scheduled run is itself alerted on by
  [`scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  (it watches `Validate Formulae` for both `schedule` and `main`-push
  failures).
- **Time to detect a broken `main` release ≤ 15 minutes.** CI on `main` normally
  completes well within this window; a failed run should be triaged as soon as it
  is reported. An automated `workflow_run`-triggered job that files a
  `kind/bug` tracking issue on a `Homebrew CI`/`Validate Formulae` `main`
  failure (linking this doc and the
  [Scheduled Workflow Failure Runbook](../../runbooks/scheduled-workflow-failure/README.md))
  is now active at
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  (applied in #441, closing the gap previously tracked in
  [#316](https://github.com/kubestellar/homebrew-tap/issues/316)).
- **This detection window does not include a pre-merge gate for most
  `Formula/**` changes.** `goreleaserbot` pushes formula updates directly to
  `main` on every upstream release, with no associated PR or review (originally
  flagged in [#414](https://github.com/kubestellar/homebrew-tap/issues/414),
  now closed). This remains a deliberate, documented exception rather than an
  open action item: `main` is protected with the two required CI contexts
  (`brew-ci gate`, `unit tests + drift check`), force-push/deletion disabled,
  and `enforce_admins: false` as the scoped bypass that admits the bot's
  admin-PAT formula pushes, applied by the repo admin on 2026-10-09 and
  recorded in [#678](https://github.com/kubestellar/homebrew-tap/issues/678)
  (see `.github/branch-protection-policy.md` and
  [`runbooks/apply-main-branch-protection.md`](../../runbooks/apply-main-branch-protection.md)
  for the applied shape). The same admin bypass has a second consumer:
  Prow tide merges PRs with admin rights, so a PR whose required
  contexts never reported (a fork PR whose workflow-approval gate was
  never clicked - [#943](https://github.com/kubestellar/homebrew-tap/issues/943))
  can merge unvalidated in the same way; the compensating control is
  documented in CONTRIBUTING.md's "PRs from forks" section.
  `brew-ci.yml`'s `on: push` run for
  that commit is the first automated check it receives, and it runs *after*
  the change is already live to `brew install`/`brew upgrade` — so "Time to
  detect a broken release" for these bot commits starts from an
  already-user-facing state, not from a review gate, and has zero signal at
  all on whichever platform `brew-ci.yml` itself is currently degraded on
  (see the Linux outage in [#409](https://github.com/kubestellar/homebrew-tap/issues/409)).
- **Time to rollback/mitigate ≤ 2 hours** for a confirmed broken release, using the
  [Formula Rollback Runbook](../../runbooks/formula-rollback.md). Incidents exceeding
  this budget, or affecting more than a handful of users, should get a
  [postmortem](../postmortem-template.md). See
  [`docs/severity-levels.md`](../severity-levels.md) for how this budget maps to
  the P1–P4 severity field on the [incident](../../.github/ISSUE_TEMPLATE/incident.md)
  and [postmortem](../postmortem-template.md) templates.
  **This budget was missed:** the `brew-ci.yml`
  Linux "untrusted tap" outage (see above, and
  [#373](https://github.com/kubestellar/homebrew-tap/issues/373)) ran
  ~16.6 days past this 2-hour threshold — no incident issue or postmortem
  was filed until
  [`docs/postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md`](../postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md)
  ([#409](https://github.com/kubestellar/homebrew-tap/issues/409)) — but the
  outage itself is now resolved as of
  [PR #487](https://github.com/kubestellar/homebrew-tap/pull/487) (both
  `ubuntu-latest` and `macos-latest` green on `main` as of
  [run 35210250200](https://github.com/kubestellar/homebrew-tap/actions/runs/35210250200)).
  **This budget was also missed by the nightly-channel clobber incident:**
  from 2026-01-29 to 2026-12-04, every upstream nightly release overwrote
  this tap's stable-channel formula files (234 distinct clobber-days on
  `kc-agent.rb`, 127 on the `kubestellar-ops`/`kubestellar-deploy` pair), so
  `brew install`/`brew upgrade` served an untested nightly build on the
  stable channel for most of every day with no user-visible signal. The
  terminal instance (2026-12-04T05:14:49Z → 22:02:21Z, closed by the repin
  [PR #827](https://github.com/kubestellar/homebrew-tap/pull/827)) ran
  **16h48m against this 2-hour budget**, ~8.4x, and the class as a whole ran
  ~10.3 months. Root cause fixed upstream in
  [kubestellar/console#25207](https://github.com/kubestellar/console/pull/25207)
  and
  [kubestellar/kubestellar-mcp#1417](https://github.com/kubestellar/kubestellar-mcp/pull/1417)
  (both withhold `HOMEBREW_TAP_TOKEN` on nightly releases so GoReleaser skips
  the brew publish); both verified on their first nightly cycle (2026-12-05:
  no overwrite landed). The incident was P3 — installs never broke, the
  defect was channel integrity, which no SLI watched — which is exactly why
  it needed the any-level budget rule to get its
  [postmortem](../postmortems/2026-01-29-nightly-clobber-stable-channel.md)
  ([#839](https://github.com/kubestellar/homebrew-tap/issues/839)); the
  tap-side regression detector is `validate_formulae.py`'s non-fatal
  nightly-channel WARN, pinned by
  `scripts/test_nightly_channel_postmortem_drift.py`.
- **Weekly security-scan health ≥ 99%** for the scheduled `CodeQL Analysis` and
  `Scorecard analysis` runs. Both already run on a weekly `schedule:` trigger,
  and — unlike when this gap was first tracked in
  [#337](https://github.com/kubestellar/homebrew-tap/issues/337) — an
  automated alert now fires if a scheduled run itself fails to complete (as
  opposed to reporting findings), via
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  (applied in #441; also watches `Fuzzing`, `Homebrew CI`, `Validate
  Formulae`, and `Stale Issues` — see the
  [Scheduled Workflow Failure Runbook](../../runbooks/scheduled-workflow-failure/README.md)).
- **Weekly security-scan health for `Scorecard analysis` was 0% between
  `2026-09-10T05:33:06Z` and 2026-09-17**, not just unalerted: every
  `scorecard.yml` run in that window failed at the `Pull
  gcr.io/openssf/scorecard-action:v2.4.0` step, before checkout or analysis
  ever ran, with `denied: This API method requires billing to be enabled`
  — Google's deprecation of legacy `gcr.io` image hosting, not a
  KubeStellar-side regression. `CodeQL Analysis` was unaffected. The fix
  (pulling the GHCR-mirrored image) landed in the pinned reusable workflow
  `kubestellar/infra/.github/workflows/reusable-scorecard.yml`, which this
  repo now consumes via an updated pin
  (`cfe3dcacb317e67ccf3701c98bc0416a7712cfbf`); `scorecard.yml` runs on
  `main` have been green since the pin bump — see
  [#417](https://github.com/kubestellar/homebrew-tap/issues/417) for the
  failing-run evidence and fix confirmation.
- **Formula fuzz health ≥ 99%**, and detection latency for a fuzz regression should
  match the ≤ 15 minute target above. `fuzz.yml` now has a weekly `schedule:`
  trigger (`0 8 * * 1`, offset from `codeql.yml`'s `0 4 * * 1` and
  `scorecard.yml`'s `0 6 * * 1`), closing the gap tracked in
  [#337](https://github.com/kubestellar/homebrew-tap/issues/337) where nothing
  re-validated formula syntax, structure, or URL/checksum format between
  `Formula/**` diffs.
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  already watches `Fuzzing` for failed runs, so the existing alert now has a
  scheduled run to watch.
- **Stale-triage health ≥ 99%** for the scheduled `Stale Issues` run. Like the
  security scans above, `stale.yml` already runs on a daily `schedule:`
  trigger, and an automated alert now fires if the scheduled run itself fails
  (infra/runner failure, reusable-workflow breakage, permissions regression)
  via
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml)
  (applied in #441, closing the gap previously tracked in
  [#365](https://github.com/kubestellar/homebrew-tap/issues/365)).
