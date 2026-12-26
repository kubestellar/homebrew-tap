# SLOs / SLIs — kubestellar/homebrew-tap

This tap has no runtime backend of its own — it ships Homebrew formulae
(`kubestellar-ops`, `kubestellar-deploy`, `kc-agent`) that resolve, at
`brew install`/`brew upgrade` time, to release artifacts published by the
upstream [`kubestellar-mcp`](https://github.com/kubestellar/kubestellar-mcp)
repository. Because `main` is served live to every `brew install` the moment a
formula change merges, CI health on `main` is the primary user-facing signal
for this repo. No exporter, metrics backend, or external data flow is added by
this document — it defines SLIs derived from existing GitHub Actions checks
and recommends how to interpret them operationally. It also links the active
`workflow_run`-based alert
([`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml),
applied in #441; see the
[Scheduled Workflow Failure Runbook](../runbooks/scheduled-workflow-failure/README.md))
that closes most of the alert gaps described below — it watches `CodeQL
Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`,
`Stale Issues`, `actionlint`, `Startup Failure Patrol`, and
`Alert Workflow Canary` (the patrol's own ordinary failures are visible to a
`workflow_run` arm, unlike the `startup_failure` runs it patrols, so a dead
patrol is not silent; the canary cannot safely watch itself — #708's
self-listing loop — so the alert workflow is the reverse-direction observer,
and `Alert Workflow Canary`'s red runs are watched by the same workflow_run
arm as every other scheduled workflow, closing
[#926](https://github.com/kubestellar/homebrew-tap/issues/926): before that
entry landed, the canary's dead-query mode was a red run with no issue filed
anywhere). The
structured per-run summary lines
described below are now applied for all three of `brew-ci.yml`, `fuzz.yml`,
and `validate-formulae.yml` (see [#479](https://github.com/kubestellar/homebrew-tap/pull/479)).
`validate-formulae.yml` gained its own `schedule:` trigger (closing
[#508](https://github.com/kubestellar/homebrew-tap/issues/508)), and
`actionlint.yml`'s weekly `schedule:` run gained alert coverage (closing
[#549](https://github.com/kubestellar/homebrew-tap/issues/549) via
[#551](https://github.com/kubestellar/homebrew-tap/pull/551)), and the
daily [`startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml)
joined the watch list when it landed, and the canary joined with it
([#926](https://github.com/kubestellar/homebrew-tap/issues/926)), so all
nine watched workflows now run on a schedule or `main`-branch push and are
covered by the alert. The patrol's own liveness (the mode where it
never runs at all, which no `workflow_run` arm can see) is covered by
the canary's patrol-liveness step
(`Check startup-failure patrol ran in last 24h` in
[`alert-canary.yml`](../.github/workflows/alert-canary.yml),
tracked in
[#837](https://github.com/kubestellar/homebrew-tap/issues/837)):
`scripts/workflow_failure_notify.sh`'s tested
`patrol-canary-run-count` / `patrol-canary-body` modes resolve the
run count and render the alarm for that step, which files the same
deduplicated `workflow-failure` issue shape when zero patrol runs
appear in 24h (a patrol that stops running re-opens the pre-patrol
blindness this document records, so the canary checks the patrol
too). The step dedups onto the same
`Workflow failure: Startup Failure Patrol` issue the alert workflow's
patrol arm files for a failing patrol run, so a dead patrol and a
failing patrol share one tracker.

**The canary's own liveness has a tested script half** (issue
[#1136](https://github.com/kubestellar/homebrew-tap/issues/1136)):
the canary is the root of the watchdog chain - it carries six
detector windows (alert-liveness, alert-failure, patrol-liveness,
weekly-stale, stuck-queued, event-caller) - but the #926
reverse-direction observer fires only on a canary run that COMPLETES
red, so a canary that stops triggering entirely (Actions-UI disable,
a `schedule:` block dropped in a refactor, GitHub's 60-day
inactivity auto-disable) produces zero events, zero issues and six
quiet windows at once. `scripts/workflow_failure_notify.sh`'s tested
`canary-liveness-count` / `canary-liveness-body` modes are the mirror
of the #837 pair with the watched file bound to
`alert-canary.yml`: the count mode reads the canary's 24h run count
through the Actions API's server-computed `total_count`
(failed-query-is-fatal), and the body mode renders the alarm naming
all six windows that die with the canary. The wiring host is the
`Check alert canary ran in last 24h` step in
`startup-failure-patrol.yml` (the patrol, a different daily scheduled
workflow, so the mutual-watch pair is loop-free by construction: an
Actions-API query triggers no `workflow_run` event, and neither
workflow lists the other in a `workflow_run` trigger). The workflow
half is wired: the step runs on every patrol run (daily `13 8 * * *`),
reads the count through the tested mode, and files through the tested
`file-alarm` mode on a zero count (deduping onto the same
`Workflow failure: Alert Workflow Canary` title the #926 watch files).
The by-hand form stays the between-schedules backstop:
`REPOSITORY=kubestellar/homebrew-tap CANARY_FILE=alert-canary.yml
scripts/workflow_failure_notify.sh canary-liveness-count` (verified
live 2026-12-19: `run_count=1`, the 06:35 UTC run).

**The patrol no longer re-files settled history** (the
2026-12-10 #945 re-filing, closed by the owner as detector replay):
`startup_failure_patrol.sh list-runs` drops every run created before
the repository Actions policy allowing `pull_request_target` was
activated (the policy API's earliest active enabling `created_at`,
falling back to the `POLICY_CUTOFF` env override and then the recorded
activation instant `2026-12-09T15:27:20Z` - loud fallbacks, never
silent, and a malformed override exits 1 rather than widening the
window). A window holding only pre-policy runs reads as a clean
window, so the burst class the SLI below counts is "at least one
**post-policy** `startup_failure` before filing" - the console
#25668 canonical fix, ported to this repository's copy (see the
runbook's 2026-12-11 record).

## User-facing service

`brew install kubestellar/tap/<formula>` and `brew upgrade kubestellar/tap/<formula>`,
for all three formulae, on macOS and Linux, amd64 and arm64.

## SLIs (Service Level Indicators)

| SLI | Definition | Source |
|-----|------------|--------|
| **Formula CI health** | Fraction of `brew-ci.yml` runs on `main` that succeed (brew audit --strict + install smoke test, per OS) | [brew-ci.yml](../.github/workflows/brew-ci.yml) run history |
| **Formula drift health** | Fraction of `validate-formulae.yml` runs on `main` that succeed (unit tests + drift check + [`verify_release_artifacts.sh`](../scripts/verify_release_artifacts.sh): sha256 + binary-presence check of all 4 `Hardware::CPU` branches per formula, including the macos-intel and linux-arm64 branches `brew-ci.yml`'s 2-runner matrix never exercises) | [validate-formulae.yml](../.github/workflows/validate-formulae.yml) run history |
| **Time to detect a broken release** | Time from a broken formula merging to `main` until CI reports failure or a `kind/bug` incident issue is filed | CI run timestamp vs. merge timestamp, or issue `created_at` |
| **Time to rollback/mitigate** | Time from incident detection to a rollback PR merged or formula pinned per the [Formula Rollback Runbook](../runbooks/formula-rollback.md) | Incident issue timeline |
| **Weekly security-scan health** | Fraction of scheduled `CodeQL Analysis` (`0 4 * * 1`) and `Scorecard analysis` (`0 6 * * 1`) runs that complete successfully | [codeql.yml](../.github/workflows/codeql.yml) / [scorecard.yml](../.github/workflows/scorecard.yml) run history; every run's `summary` job emits a `SCAN_SUMMARY:` record (status, job, language_count) via `scripts/scan_summary.sh` (dedupe checklist 1049, landed) |
| **Formula fuzz health** | Fraction of `Fuzzing` (`fuzz.yml`: syntax, structure, URL/checksum checks) runs that succeed | [fuzz.yml](../.github/workflows/fuzz.yml) run history |
| **Stale-triage health** | Fraction of scheduled `Stale Issues` (`stale.yml`, daily `0 0 * * *`) runs that complete successfully | [stale.yml](../.github/workflows/stale.yml) run history; every run's `summary` job emits a `SCAN_SUMMARY:` record (status, job) via `scripts/scan_summary.sh` (dedupe checklist 1049, landed) |
| **Formula currency** | Time from an upstream stable release (`kubestellar/kubestellar-mcp` for `kubestellar-ops`/`kubestellar-deploy`, `kubestellar/console` for `kc-agent`) to the corresponding formula commit on `main` — the missed-update direction of channel integrity, the postmortem's other half | `scripts/check_formula_currency.py` (issue [#1128](https://github.com/kubestellar/homebrew-tap/issues/1128)), run from the `validate-formulae.yml` daily schedule (the `Check formula currency against upstream releases` step); every run emits a `FORMULA_CURRENCY_SUMMARY:` record (status, formula_count, stale_count, max_behind, stale_list) |

## SLOs (Service Level Objectives)

- **Formula CI health ≥ 99%** measured over a rolling 30-day window of merges to `main`.
  A red `main` check on `brew-ci.yml` or `validate-formulae.yml` means the next
  `brew install`/`brew upgrade` for at least one formula is very likely broken for
  end users — treat every `main` failure as a candidate incident, not routine noise.
  **One confirmed exception:** a `brew audit --strict` failure whose only
  finding is `` `version X.Y.Z` is redundant with version scanned from URL ``
  is a cosmetic lint finding tied to `goreleaserbot`'s stable-version-tag
  formula bumps, not a broken install — see the
  [Known Recurring Failure Signatures](../runbooks/scheduled-workflow-failure/README.md#known-recurring-failure-signatures)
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
  [`scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
  (it watches `Validate Formulae` for both `schedule` and `main`-push
  failures).
- **Time to detect a broken `main` release ≤ 15 minutes.** CI on `main` normally
  completes well within this window; a failed run should be triaged as soon as it
  is reported. An automated `workflow_run`-triggered job that files a
  `kind/bug` tracking issue on a `Homebrew CI`/`Validate Formulae` `main`
  failure (linking this doc and the
  [Scheduled Workflow Failure Runbook](../runbooks/scheduled-workflow-failure/README.md))
  is now active at
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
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
  [`runbooks/apply-main-branch-protection.md`](../runbooks/apply-main-branch-protection.md)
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
  [Formula Rollback Runbook](../runbooks/formula-rollback.md). Incidents exceeding
  this budget, or affecting more than a handful of users, should get a
  [postmortem](postmortem-template.md). See
  [`docs/severity-levels.md`](severity-levels.md) for how this budget maps to
  the P1–P4 severity field on the [incident](../.github/ISSUE_TEMPLATE/incident.md)
  and [postmortem](postmortem-template.md) templates.
  **This budget was missed:** the `brew-ci.yml`
  Linux "untrusted tap" outage (see above, and
  [#373](https://github.com/kubestellar/homebrew-tap/issues/373)) ran
  ~16.6 days past this 2-hour threshold — no incident issue or postmortem
  was filed until
  [`docs/postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md`](postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md)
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
  [postmortem](postmortems/2026-01-29-nightly-clobber-stable-channel.md)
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
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
  (applied in #441; also watches `Fuzzing`, `Homebrew CI`, `Validate
  Formulae`, and `Stale Issues` — see the
  [Scheduled Workflow Failure Runbook](../runbooks/scheduled-workflow-failure/README.md)).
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
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
  already watches `Fuzzing` for failed runs, so the existing alert now has a
  scheduled run to watch.
- **Stale-triage health ≥ 99%** for the scheduled `Stale Issues` run. Like the
  security scans above, `stale.yml` already runs on a daily `schedule:`
  trigger, and an automated alert now fires if the scheduled run itself fails
  (infra/runner failure, reusable-workflow breakage, permissions regression)
  via
  [`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
  (applied in #441, closing the gap previously tracked in
  [#365](https://github.com/kubestellar/homebrew-tap/issues/365)).
- **Formula CI health** now has a grep-able, structured per-run outcome
  record: `brew-ci.yml`'s "Emit CI-observability summary" step (`if:
  always()`) runs `scripts/brew_ci_summary.sh` and emits a bounded
  `BREW_CI_SUMMARY:` line (job status, OS, formula counts — no exporter, no
  external data flow) per matrix OS, matching `validate_formulae.py`'s
  `VALIDATE_FORMULAE_SUMMARY:` and `verify_release_health.sh`'s
  `VERIFY_RELEASE_HEALTH_SUMMARY:`. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  `workflows` permission gap previously tracked here and in
  [#425](https://github.com/kubestellar/homebrew-tap/issues/425).
- **Formula CI health** also has a structured-summary record for the
  `brew-audit-and-install` job's own namesake step, the one every later
  per-step record in this section descends from:
  `scripts/brew_audit_all.sh` (the "brew audit --strict (all formulae)"
  step) emits a bounded `BREW_AUDIT_SUMMARY:` line
  (status/formula_count/warned_count/failed_formula — no exporter, no
  external data flow) on both the pass and fail paths, since
  [#544](https://github.com/kubestellar/homebrew-tap/pull/544)
  (2026-09-23; scripts-only, the step already ran the script). Reading
  the record when triaging a red `Homebrew CI` run: `warned_count` is
  the number of formulae absorbed by the known `redundant_version`
  false-positive tolerance ([#515](https://github.com/kubestellar/homebrew-tap/pull/515)'s
  ruling - a warning is not a failure), `failed_formula` names the
  first stem that failed outside that tolerance, and
  `failed_formula` `null` with a non-zero `warned_count` is the
  all-absorbed pass shape. The line is the step's only aggregate
  outcome record: everything above it in the log is per-formula
  `::group::` blocks. Verified live on scheduled run
  [49992296066](https://github.com/kubestellar/homebrew-tap/actions/runs/49992296066)
  (one line per matrix OS).
- **PR-gate health** (the merge-gate context `Verify PR Title` serves)
  has the matching structured-summary record for its gate:
  `scripts/verify_pr_title.sh` (the "Validate PR title" step of
  `pr-verifier.yml`) emits a bounded `VERIFY_PR_TITLE_SUMMARY:` line
  (status/title_length — no exporter, no external data flow) on both
  the accept and reject exit paths, since
  [#735](https://github.com/kubestellar/homebrew-tap/pull/735)
  (2026-10-13; scripts-only, the step's `run: scripts/verify_pr_title.sh`
  call site is unchanged, so the record needed no workflow half).
  `title_length` is a bounded integer rather than the title text
  (which may be arbitrary), so the record stays a fixed grep-able
  shape. Reading the record when triaging a red `Verify PR Title`
  check: `status` `fail` is the gate rejecting the title, and the
  record line is that rejection's only fixed-shape observable — the
  check's other output is the free-text `::error::` annotation and the
  help block, so a grep across a fork PR's awaiting-approval runs
  (where the red may have scrolled away) still finds every verdict.
  Verified live on run
  [50009565757](https://github.com/kubestellar/homebrew-tap/actions/runs/50009565757)
  (pass leg) and rejected-title run
  [49332752153](https://github.com/kubestellar/homebrew-tap/actions/runs/49332752153)
  (fail leg).
- **Formula fuzz health** has the matching structured-summary record:
  `fuzz.yml`'s "Emit CI-observability summary" step (`if: always()`, so it
  now runs even when an earlier step in the job fails) runs
  `scripts/fuzz_summary.sh` (tested in `scripts/test_fuzz_summary.sh`) and
  emits a bounded `FUZZ_SUMMARY:` line (job status and formula count — no
  exporter, no external data flow), replacing the old fixed free-text
  "Fuzzing summary" step. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  gap previously tracked in
  [#413](https://github.com/kubestellar/homebrew-tap/issues/413).
- **Formula drift health** has the matching structured-summary record for
  its unit-test step: `validate-formulae.yml`'s "Run all scripts/test_\*.py
  unit tests" step now delegates to `scripts/unittest_summary.sh` (tested in
  `scripts/test_unittest_summary.sh`), which emits a bounded
  `UNITTEST_SUMMARY:` line (status/counts only — no exporter, no external
  data flow) while preserving the full verbose `unittest` output, and
  distinguishes the "no tests ran" outcome (`unittest` exit code 5) from an
  undifferentiated non-zero exit — closing the silent-skip failure class
  tracked in #268. This was applied in
  [#479](https://github.com/kubestellar/homebrew-tap/pull/479), closing the
  gap previously tracked in
  [#425](https://github.com/kubestellar/homebrew-tap/issues/425).
- **Formula CI health** also has a structured-summary record for the
  `brew-ci.yml` tap-registration step itself:
  `scripts/brew_tap_setup.sh` (the "Set up Homebrew tap" step) now emits a
  bounded `BREW_TAP_SETUP_SUMMARY:` line (status/tap_result/trust_supported/
  tap_name — no exporter, no external data flow) before every exit path,
  matching the other `*_SUMMARY:` lines above. Before this, the step
  emitted zero log output on any branch, which is the exact gap called out
  in the
  [`brew-ci.yml` Linux "untrusted tap"](postmortems/2026-08-31-brew-ci-linux-untrusted-tap.md)
  postmortem's Action Items ("a smoke check that fails loudly instead of
  silently degrading when tap-registration behavior changes"). Applied in
  [#654](https://github.com/kubestellar/homebrew-tap/pull/654).
- **Formula CI health** also has a structured-summary record for the
  `brew-ci.yml` tap-*teardown* step, the paired counterpart to the
  tap-registration step above: `scripts/brew_untap_self.sh` (the "Untap
  self before post-cleanup" step) now emits a bounded
  `BREW_UNTAP_SELF_SUMMARY:` line (status/untap_result/uninstalled_count/
  tap_dir_action — no exporter, no external data flow) before its single
  exit path, matching the other `*_SUMMARY:` lines above. Before this, the
  step emitted zero log output on any branch — the same gap
  `scripts/brew_tap_setup.sh` had before #654, except on the teardown side
  a reader could not tell whether `brew untap` succeeded, how many
  formulae were uninstalled first, or whether the tap directory needed to
  be forcibly recreated. Closes
  [#685](https://github.com/kubestellar/homebrew-tap/issues/685).
- **Formula CI health** also has structured-summary records for the two
  remaining `brew-audit-and-install` job steps that had none:
  `scripts/brew_install_smoke.sh` (the "brew install smoke test" step) now
  emits a bounded `BREW_INSTALL_SMOKE_SUMMARY:` line
  (status/formula_count/installed_count/skipped_count), and
  `scripts/brew_test_installed.sh` (the "brew test (installed formulae)"
  step) now emits a bounded `BREW_TEST_INSTALLED_SUMMARY:` line
  (status/formula_count/tested_count/skipped_count) — no exporter, no
  external data flow. Before this, the final `BREW_CI_SUMMARY:` line's
  `installed_count` was the only structured signal for either step,
  with no way to tell how many formulae were skipped (missing
  `pull_request` release artifact, or never installed) versus actually
  attempted.
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Enforce 100% coverage gate" step:
  `scripts/coverage_gate.py` (tested in `scripts/test_coverage_gate.py`)
  now emits a bounded `COVERAGE_GATE_SUMMARY:` line
  (status/threshold/percent_covered — no exporter, no external data flow)
  before every exit path, matching the `SHELL_COVERAGE_SUMMARY:` record its
  sibling `scripts/shell_coverage_gate.sh` already emitted for the shell
  branch-coverage gate in the same job (which also emits a bounded
  `SHELL_FILE_FLOORS_SUMMARY:` line — status/files/below_floor_count/
  unenumerated_count, no exporter, no external data flow — for the
  per-file floor half of that gate, the console-kb#4149 option-B
  ruling's port, so a reader can tell the aggregate ratchet's outcome
  from the per-file ratchet's in the same log). Before this, the step's only
  outcome record was the raw `coverage report` table, so a reader had to
  open the step log to tell whether/why the 100% ratchet passed, failed,
  or could not run at all (missing `coverage` package, missing `scripts/`,
  or an upstream test failure).
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Run scripts/test_\*.sh shell regression tests"
  step: `scripts/run_shell_tests.sh` now emits a bounded
  `RUN_SHELL_TESTS_SUMMARY:` line (status/pass/fail/total — no exporter,
  no external data flow) before every exit path, matching
  `scripts/unittest_summary.sh`'s `UNITTEST_SUMMARY:` record for the
  Python-side test-discovery step in the same job. Before this, the
  runner's only outcome record was its own free-text "run_shell_tests.sh
  summary: N passed, M failed, T total" line (still emitted unchanged),
  not a grep-able, fixed-shape JSON record.
- **Formula drift health** also has a structured-summary record for the
  `validate-formulae.yml` "Enforce duplication ratchet (jscpd)" step:
  `scripts/jscpd-ratchet.mjs` (tested in `scripts/test_jscpd_ratchet.mjs`)
  now emits a bounded `JSCPD_RATCHET_SUMMARY:` line
  (status/clones/baseline/jscpd_version — no exporter, no external data
  flow) on every exit path, via `scripts/lib_emit_summary.mjs` — the Node
  owner of the shared `'<PREFIX>: {json}'` contract the bash
  (`scripts/lib_emit_summary.sh`) and Python (`scripts/lib_emit_summary.py`)
  owners already serve, held byte-identical to the Python owner by
  `scripts/test_lib_emit_summary_parity.py`. Before this, the step was the
  one gate in that job with no structured record: its only outcome record
  was the free-text "jscpd ratchet: N clone(s) found" line, while every
  sibling gate in the same job (`UNITTEST_SUMMARY`,
  `COVERAGE_GATE_SUMMARY`, `RUN_SHELL_TESTS_SUMMARY`,
  `SHELL_COVERAGE_SUMMARY`, `VALIDATE_FORMULAE_SUMMARY`,
  `VERIFY_RELEASE_ARTIFACTS_SUMMARY`) already emitted one, so a reader
  grepping `SUMMARY:` across the job log got six records and a gap.
- **Formula drift health** also has a hot-file size ratchet:
  `scripts/run_shell_tests.sh` runs `scripts/check_file_size_ratchet.sh`
  (tested in `scripts/test_check_file_size_ratchet.sh`) against
  `.github/file-size-ratchet.txt` after the shell suites (the
  [issue #1213](https://github.com/kubestellar/homebrew-tap/issues/1213)
  port of kubestellar-mcp #1800), so a PR that pushes a watched hot file
  past its recorded line-count ceiling fails `unit tests + drift check`
  in the same battery check the landing itself runs, and strict mode
  fails any over-800-line file whose row was deleted (the
  un-watch-by-deletion hole). The ratchet only tightens: a ceiling may
  be lowered any time, never raised without shrinking the file first.
  Its one known failure mode is a **seed race between two same-day
  landings** — the manifest is seeded from a base commit, a PR merged
  after that base but before the ratchet's own merge can grow a watched
  file past the seeded row, and every post-merge battery run on `main`
  then fails on a row no `main` commit ever satisfied (each PR green at
  its own head; only the combined `main` drifted). Confirmed live on
  the ratchet's first day ([#1224](https://github.com/kubestellar/homebrew-tap/issues/1224):
  #1216's rows seeded at `bf2f607` while #1223, merged 18 minutes
  earlier, had already grown both watched files past them; the same
  class fired for the count-drift gate on its first wired day,
  #970/#991). The remedy is a row reseed to the landed `main` size
  with a manifest-header provenance note — never a raise-without-shrink
  and never a row deletion (strict mode reddens the deletion). The
  runbook's "Immediate Triage" step 22 and the Known Recurring Failure
  Signatures row name the banner, the race's verify command and the
  remedy, and both documents' entries are held to the gate's wiring by
  `scripts/test_check_file_size_ratchet_doc_drift.py`, the same
  gate-family pin the count-drift and mode-env siblings carry, so a
  re-homed or renamed gate, or a doc that claims the ratchet where none
  runs, fails a test instead of leaving the docs misstating CI
  behaviour. The gate also emits its own bounded
  `FILE_SIZE_RATCHET_SUMMARY:` line
  (status/rows/failures/strict — no exporter, no external data flow) on
  every post-argument exit path via `scripts/lib_emit_summary.sh`, so
  the seed-race triage reads the row and failure counts (and whether
  the completeness arm ran) from a grep-able record instead of the
  free-text banner alone: before this, the gate was the one ratchet in
  `unit tests + drift check` with no structured record — every sibling
  gate in that job (`UNITTEST_SUMMARY`, `COVERAGE_GATE_SUMMARY`,
  `RUN_SHELL_TESTS_SUMMARY`, `SHELL_COVERAGE_SUMMARY`,
  `SHELL_FILE_FLOORS_SUMMARY`, `JSCPD_RATCHET_SUMMARY`,
  `VALIDATE_FORMULAE_SUMMARY`) already emitted one, and a
  ratchet-caused battery failure read in `RUN_SHELL_TESTS_SUMMARY` as
  `status:"fail"` with `fail:0`, indistinguishable from a suite
  failure without downloading the raw log.
- **Burst-patrol health** has the matching structured-summary record
  for the patrol itself: `scripts/startup_failure_patrol.sh` (tested in
  `scripts/test_startup_failure_patrol.patrol-summary.sh`) gained a
  `patrol-summary`
  mode that emits a bounded `PATROL_SUMMARY:` line
  (status/run_count/lookback_hours/action — no exporter, no external
  data flow) via `scripts/lib_emit_summary.sh`, the bash owner of the
  shared `'<PREFIX>: {json}'` contract, and
  `.github/workflows/startup-failure-patrol.yml` invokes it from its
  final `if: always()` step (#839), so the record appears on every exit
  path and its `action` field can report what the workflow actually did
  (filed an issue, commented, or neither). The record distinguishes a
  clean window (`pass`,
  count 0) from a detected burst (`burst`, the detected count and
  whether an issue was filed or commented on) from a failed query
  (`query_error`, run_count `unknown` — never a clean zero — and
  exit 1), so a green patrol run leaves a grep-able outcome behind and
  a dead query cannot read as a clean window; the `PATROL_STATUS`
  expression keys on the list step's outcome rather than its count for
  exactly that reason. The record's trailing **run-wide `action` leg
  is guarded** (issue
  [#1031](https://github.com/kubestellar/homebrew-tap/issues/1031),
  the same record-contract class every sibling closed for its own
  record - console #25766, docs #7932, console-kb #4197/#4238,
  kubestellar-mcp #1595, console-marketplace #1335, and this
  repository's own canary record for its two action legs, #1020 and
  #1028): the `PATROL_ACTION` env was read but never validated, so a
  typo'd binding emitted verbatim at exit 0 as a plausible-looking
  value, and the crossed pairs the workflow's own step gating can
  never produce (`burst` with `none` - a run that filed a tracker
  reading as an idle run in the one grep-able line - or `pass` with a
  filing word) emitted the same way. The mode now carries a fail-fast
  vocabulary guard (`PATROL_ACTION_VOCABULARY`, the six-member set
  the env contract documents: `none`/`issue`/`comment`/
  `clean_window`/`skipped`/`unknown`) plus status/action coherence
  keyed on the burst arm's step gating (a `pass` window pairs
  `none`/`clean_window`/`unknown`, a `burst` window pairs
  `issue`/`comment`/`unknown` - never `none`, the invisible-filing
  shape - and a `query_error` pairs `unknown`/`skipped`), so an
  out-of-vocabulary or crossed binding exits 1 before any record is
  emitted. The absent binding stays the literal `unknown` on every
  status (the one-sided rule, so a by-hand run that binds no
  `PATROL_ACTION` is unmeasured, not refused), and every pair the
  workflow's `PATROL_ACTION` expression can actually produce still
  emits unchanged. The patrol is the only detector for the
  `pull_request_target` `startup_failure` burst class (the gap entry
  below records why no `workflow_run` arm can serve), so its own
  outcome record closes the same every-sibling-emits-one gap the
  fuzz/brew-ci/unittest/jscpd records closed for their steps. The
  `list-runs` and `patrol-body` modes stay stdout-only unchanged (the
  workflow captures the former in a command substitution and greps it
  for the run count; the latter's stdout becomes the issue body).
  The `run_count` the record carries is the count of runs the list
  walk actually collected, and that walk can no longer report a
  ceiling as a window: its 10-page cap used to end a 1000+-raw-run
  window with exit 0 and no marker (the #846 page-ceiling class one
  tier up), so the record would have carried the cap as if it were
  the window; the walk now cross-checks the API's server-computed
  `total_count` for the same window (the same field the canary's
  `canary-run-count` reads) and exits 1 on a capped window it could
  not cover — which surfaces as `query_error`/run_count `unknown`
  in the record through the list step's failed outcome, not as a
  burst with a silently short count.
  The list walk's window is anchored on the shared `now` clock (the
  documented `NOW` override, the same bound discipline
  `event-caller-failure-count` and `stranded-check-count` carry -
  tracker [#1232](https://github.com/kubestellar/homebrew-tap/issues/1232)):
  the pre-#1232 mode computed its lower bound from the raw wall
  clock, so the regression suite's dated fixtures needed the wall
  clock to stay inside their asserted windows, and the 2026-12-26
  07:47 UTC scheduled run reddened the battery on a window the
  commit history never touched (a fixture time bomb: the failing
  case's own comment had bounded its freshness "for runs up to
  2026-12-26"). The window is now `now` minus `LOOKBACK_HOURS`, the
  suite pins `NOW` per fixture day, and an anchoring regression case
  (a pinned past clock with a narrow window) fails any quiet revert
  to the wall clock on the first post-revert run.
- **Burst-patrol health** also has the matching structured-summary record
  for the patrol's close-audit step ([#957](https://github.com/kubestellar/homebrew-tap/issues/957)):
  `scripts/check_burst_tracker_closes.py` (tested in
  `scripts/test_check_burst_tracker_closes.py`, with the classification
  and walk suites split out as `scripts/test_burst_close_rules.py` and
  `scripts/test_burst_api_walk.py` by issue
  [#1043](https://github.com/kubestellar/homebrew-tap/issues/1043))
  gained a `--summary` flag
  that emits a bounded `AUDIT_SUMMARY:` line
  (status/tracker_count/close_count/violation_count — no exporter, no
  external data flow) via `scripts/lib_emit_summary.py`, the Python owner
  of the shared `'<PREFIX>: {json}'` contract, closing the
  every-sibling-emits-one gap for the last repo script the patrol workflow
  runs with no record (wired 2026-12-09 by #920, after the
  `PATROL_SUMMARY` convention landed). The record distinguishes a
  successful read with reported violations (`pass` — violations are
  recorded facts, not gate regressions, so the exit stays 0) from a
  failed query (`query_error`, all three counts `unknown` — never 0 —
  and exit 1), so a green audit run leaves a grep-able outcome behind
  and a dead query cannot read as a clean audit. The flag is additive:
  every existing output contract (per-close verdict lines, the prose
  summary line, both exit codes) is byte-identical without it. The
  workflow passes the flag: `startup-failure-patrol.yml`'s
  "Audit closed burst trackers" step runs
  `python3 scripts/check_burst_tracker_closes.py --summary --audit
  "$REPOSITORY"`, so every patrol run's log carries the `AUDIT_SUMMARY:`
  line (the wiring-state suite
  `scripts/test_audit_summary_wiring_doc_drift.py` holds this entry to
  the workflow's argv in both directions).
  The audit's verdicts are also **read at audit time, not close
  time** ([#1024](https://github.com/kubestellar/homebrew-tap/issues/1024),
  the folded #1004 finding): the Actions API retains no
  conclusion-at-instant history, so a keyword close whose verifying
  run was created after the close - the live #1001 shape, closed
  2026-12-13T08:44:41Z with its run created one second later - reads
  `OK` forever on the historical read, and a verdict for a tracker
  closed within the last patrol cadence can flip on the next read
  with no close-event change (the #1015 flicker). The verdict line
  names the distinction through a bounded post-close probe
  (`the run was created <instant>, after the close; the close outran
  its verifying run by <gap>` when a success was created within the
  hour after the close) so a settled verification and an outrun one
  are distinguishable on one line; the runbook's Closing the Loop
  section carries the full rule, the probe's bound and the
  re-read-once guidance.
- **Alert-canary health** has the matching structured-summary record
  for the canary itself, landed by the workflow step that invokes it:
  `scripts/workflow_failure_notify.sh` (tested in
  `scripts/test_workflow_failure_notify_canary_summary.sh`) gained a
  `canary-summary` mode that emits a bounded `CANARY_SUMMARY:` line
  (status/run_count/window_hours/action — no exporter, no external data
  flow) via `scripts/lib_emit_summary.sh`, the bash owner of the shared
  `'<PREFIX>: {json}'` contract, the same two-half shape the patrol's
  `PATROL_SUMMARY` record took. The record distinguishes a healthy
  window (`pass`, the measured count) from the canary's alarm condition
  (`stale`, count 0 — the detected state, not a canary failure) from a
  failed query (`query_error`, run_count `unknown` — never a clean
  zero — and exit 1), so a green canary run leaves a grep-able outcome
  behind and a dead query cannot read as a healthy window. The
  `run_count` the record carries is a **window count**: the
  `canary-run-count` query reads the Actions API's server-computed
  `total_count` for its lookback window (`gh api` on the workflow's
  runs endpoint with the window passed server-side as the `created=`
  range parameter), so a busy day (2026-12-07: 182 alert-workflow runs
  in 24h) counts as 182 in the wired record. This took two steps:
  bounding the fetched page to the window server-side alone was not
  enough — a window-bounded `--limit 100` page still reported `min(
  runs_in_window, 100)`, and on 2026-12-08 the mode printed exactly
  `100` while the window held 116+ runs — so the count now comes from
  the API's own total, the #846 page-ceiling class closed for good
  before the record inherited it. The mode is invoked by the canary:
  `alert-canary.yml` carries an `if: always()` `canary-summary` step
  (the `Emit canary CI-observability summary` step, reading the
  alert-liveness and patrol-liveness steps' outcomes through their
  step ids), so every canary run's log carries the `CANARY_SUMMARY:`
  line. **The record carries all seven detector windows the summary
  step wires** (issue
  [#978](https://github.com/kubestellar/homebrew-tap/issues/978),
  the record-contract class kubestellar/console#25736 landed for its
  patrol): one canary run measures the alert-liveness window
  (`status`/`run_count`), the patrol-liveness step's outcome
  (`patrol_liveness` - the env the summary step has bound since #972
  landed; before #978 the mode never read it, a dead hand-off), the
  three weekly-cron liveness verdicts (`weekly_fresh`/`weekly_stale`/
  `weekly_error`), the alert-health window
  (`alert_failure_status`/`alert_failure_count`/
  `alert_failure_startup_count`/`alert_failure_action`, the #1067
  record half whose workflow binding landed with #1076), the
  run-that-never-starts window
  (`stuck_status`/`stuck_run_count`, the console #25737 shape; the
  mode behind the leg is regression-tested in
  `scripts/test_startup_failure_patrol.stuck.sh`, the issue #1213
  split family part), the
  event-caller window (`event_caller_status`/
  `event_caller_run_count`/`event_caller_action`, the #1111 record
  half whose workflow binding landed with #1112), and the
  stranded-check window (`stranded_check_status`/
  `stranded_check_run_count`/`stranded_check_action`, the #1147
  folded finding's record half whose workflow binding landed with
  the `Check for stranded checks` step), each
  leg defaulting to the literal `unknown` - never
  `success`/`fresh`/`0`/`clean` - when its measurement is not bound,
  so an absent leg cannot read as a measured clean window. Reading
  the record: a green canary job with `weekly_stale` non-zero or
  `stuck_status: stuck` is the canary working (the tracker the
  detected step filed is the alarm); a red one is either a dead query
  on any leg (`status: query_error`, `weekly_error` non-zero, or
  `stuck_status: query_error` - the summary step re-surfaces a
  sibling step's dead query so an `if: always()` step cannot wash it
  out) or that step's own alarm exit. **The summary step binds all
  twenty-one detector legs** (the workflow half of #978 and its
  successors: the weekly step writes its `$GITHUB_OUTPUT` tally, the
  stuck step captures `status=`/`count=` before its alarm branch,
  and the summary step's `env:` binds
  `WEEKLY_*`/`STUCK_*`/`PATROL_LIVENESS` from those step ids, plus
  the action legs `PATROL_LIVENESS_ACTION`/`STUCK_ACTION`/
  `CANARY_ACTION`, the alert-health legs `ALERT_FAILURE_*`
  wired by #1066, #1030/#1039 and #1076, the event-caller legs
  `EVENT_CALLER_*` wired by #1112, and the stranded-check legs
  `STRANDED_CHECK_*` wired by the `Check for stranded checks`
  step), so a
  leg reading `unknown` means its step genuinely did not run in that
  invocation - a skipped weekly window or a stuck step that never
  reached its outputs - never a binding that silently went missing.
  The `stranded_check_status`/`stranded_check_run_count`/
  `stranded_check_action` legs (the #1147 folded finding, whose
  record half landed record-side first as PR #1173) are bound by
  the `Check for stranded checks` step the workflows lane landed -
  the record-side-first order the stuck, alert-health and
  event-caller families took, closed when the wiring flipped
  `scripts/test_canary_summary_stranded_wiring_doc_drift.py`.
  The canary's detector steps (alert-liveness, alert-failure,
  patrol-liveness, weekly-stale, stuck, event-caller,
  stranded-check) each carry
  `if: always()` themselves
  ([#987](https://github.com/kubestellar/homebrew-tap/issues/987)),
  so a detected window that reds one step never suppresses the
  measurement of a later one - each detector's verdict is independent
  of the earlier detectors' alarm exits, and the record's legs stay
  measured (or honestly `skipped`/`unknown`) on every alarm path. The
  canary is the alerting layer's own watchdog (the one scheduled
  workflow in this repository whose green run otherwise leaves nothing
  grep-able behind but a free-text run-count echo), and the only one
  that was still running repo scripts with no structured record once
  the patrol's record landed; its own outcome record closes the same
  every-sibling-emits-one gap the fuzz/brew-ci/unittest/jscpd/patrol
  records closed for their steps. The `canary-run-count`,
  `check-existing-issue` and `canary-body` modes stay stdout-only
  unchanged (the workflow captures the first in a command substitution;
  the others' stdout feeds issue bodies). The canary's dedup read
  carries the failed-query-is-fatal policy: every filing site in
  `alert-canary.yml` delegates its dedup-then-file decision to the
  tested `file-alarm` mode (issue #1084's workflow half), whose own
  plain-capture `check-existing-issue` invocation keeps the mode's
  exit 1 fatal, so a dead dedup query reds the canary instead of reading
  as *no open issue* and filing a duplicate `workflow-failure` issue —
  the same contract the alert workflow and the patrol carry (all three
  now delegate their filing decisions to the tested `file-alarm` mode,
  issue #1084's workflow half complete across its 7 tracked sites) and
  the runbook's dead-dedup-query paragraph describes.
  `scripts/test_alert_canary_dedup_read_doc_drift.py` pins this
  paragraph to the workflow's actual read shape in both directions,
  re-arming the pending wording if any future read reintroduces a
  `| sed` pipeline between the mode and its capture. The record also
  carries the stuck arm's **action** leg (`stuck_action`, the console
  #25766 record-contract class): `none` for a measured clean window
  the arm filed nothing about, `comment`/`issue` when it commented on
  or filed the stuck tracker, defaulting to the literal `unknown` -
  never `none` - so a `stuck_status: stuck` window with
  `stuck_action: unknown` is a missing binding, not a filed-nothing.
  Both halves have landed: the stuck step writes `stuck_action=` to
  `$GITHUB_OUTPUT` on every non-error exit path (`none` on the
  measured-clean exit; on the alarm branch the filing is delegated
  to the tested `file-alarm` mode, whose own write-ahead contract
  prints `action=comment`/`action=issue` ahead of the gh call it
  describes, and the step derives its `stuck_action` leg from that
  line) and the
  summary step binds `STUCK_ACTION` from it, so every wired canary
  run carries the arm's measured action in the one grep-able record
  line (a step that died before any branch ran still reads the
  honest `stuck_action: "unknown"` - never a false `none`), held to
  the landed state in both directions by
  `scripts/test_canary_summary_stuck_action_wiring_doc_drift.py`
  (the `STUCK_ACTION_WIRED` constant flipped in the same change that
  landed the wiring). The record's trailing **run-wide
  `action` leg** is the same class's remainder (issue #1028, the half
  #1019's optional final paragraph deferred to its own finding): the
  mode has documented the `CANARY_ACTION` env since the record
  landed and its value set (`none` for a pass, `comment`/`issue`
  when it filed or commented on the alarm, `skipped` when a dead
  query skipped the alarm branches) is guarded by a fail-fast
  vocabulary check plus status/action coherence guards
  (`CANARY_ACTION_VOCABULARY`, one member wider than the stuck leg's
  - `skipped`, which the stuck arm has no query-then-skip shape to
  produce), but no workflow expression derives it from the
  alert-liveness step's filing branches. Both halves have landed: the
  alert-liveness step writes `action=` to `$GITHUB_OUTPUT` on every
  non-error exit path (`none` on the measured-pass exit; on the alarm
  branch the filing is delegated to the tested `file-alarm` mode,
  whose own write-ahead contract prints `action=comment`/
  `action=issue` ahead of the gh call it describes, and the step
  derives its `action` leg from that line) and the summary step binds
  `CANARY_ACTION` from it, so every wired canary run carries the
  arm's measured action in the one grep-able record line (a step that
  died before any branch ran still reads the honest
  `action: "unknown"` - never a false `none`), held to the landed
  state in both directions by
  `scripts/test_canary_summary_runwide_action_wiring_doc_drift.py`
  (the `CANARY_ACTION_WIRED` constant flipped in the same change that
  landed the wiring). The guards themselves derive from the constants
  they name (issue
  [#1192](https://github.com/kubestellar/homebrew-tap/issues/1192)):
  every action leg's fail-fast check calls the shared
  `in_action_vocabulary` helper with its `*_ACTION_VOCABULARY`
  constant - an exact-string membership walk over the pipe-separated
  members, the mechanical form the derivation takes because `case`
  cannot interpolate an alternation (an unquoted expansion's `|` is
  a literal pattern character, not an arm separator) - so the
  constant a refusal message interpolates is also the set the guard
  enforces; before that derivation the guards hand-copied the
  spellings into `case` arms and the widening direction (a typo'd
  member admitted to a spelling) was invisible to every gate.
  `scripts/check_action_vocabulary_derivation.py` fails with an
  `action-vocabulary derivation gate: FAIL` banner when a guard
  reverts to a hand-copied spelling, a constant loses its guard, or
  a call names the wrong leg's constant. The gate runs in
  `actionlint.yml`'s `workflow-paths` job, in the step named
  "Check canary-summary action guards derive from their
  vocabularies" beside the canary-summary leg-set gate (the workflow
  half of [issue
  #1194](https://github.com/kubestellar/homebrew-tap/issues/1194),
  whose repo-side doc-drift suite landed first), and its real-repo
  test `scripts/test_check_action_vocabulary_derivation.py` runs in
  the daily `validate-formulae` unittest discovery beside it. The
  runbook's "Immediate Triage" step 21 names the banner and the
  remedy, and this entry is held to the wiring by
  `scripts/test_check_action_vocabulary_derivation_doc_drift.py`
  (the same gate-family pin), so a re-homed or renamed gate, a doc
  that claims the unwired gate as live CI coverage, or a wiring PR
  that forgets the doc flip fails a test instead of leaving the docs
  misstating CI behaviour. The same family's
  **patrol-liveness member**
  (`patrol_liveness_action`, the leg that says what the
  patrol-liveness arm did about the dead-patrol window it measured -
  `none` for a measured healthy patrol window it filed nothing about,
  `comment`/`issue` when it commented on or filed the dead-patrol
  tracker, defaulting to the literal `unknown` - never `none` - so an
  absent binding reads as unmeasured, not as a measured
  did-nothing) follows the two-half shape its two siblings took: the
  mode reads it and guards it (fail-fast
  `PATROL_LIVENESS_ACTION_VOCABULARY` plus status/action coherence -
  a `success` outcome requires `none`, a `failure` outcome requires a
  filing action, an `unknown` outcome requires the literal
  `unknown`), because the run-wide `CANARY_ACTION` cannot carry it:
  no workflow expression derives it from the patrol-liveness step's
  filing branches, so a dead-patrol alarm that comments on its
  tracker records `patrol_liveness_action: "unknown"` one second
  after doing it. Both halves have landed: the patrol-liveness step
  writes `patrol_liveness_action=` to `$GITHUB_OUTPUT` on every
  non-error exit path (`none` on the measured-healthy exit; on the
  alarm branch the filing is delegated to the tested `file-alarm`
  mode, whose own write-ahead contract prints `action=comment`/
  `action=issue` ahead of the gh call it describes, and the step
  derives its `patrol_liveness_action` leg from that line), and the
  summary step binds
  `PATROL_LIVENESS_ACTION` to the patrol-liveness step's
  `patrol_liveness_action` output, so every wired canary run carries
  the arm's measured action in the one grep-able record line
  (held to the landed state in both directions by
  `scripts/test_canary_summary_patrol_action_wiring_doc_drift.py`,
  whose `PATROL_LIVENESS_ACTION_WIRED` constant flipped in the same
  change that landed the wiring).
- **Alert-workflow health** (the alert workflow's own job-level
  `failure` mode) has a tested detector in the canary's script layer:
  the `alert-failure-count` and `alert-failure-body` modes of
  `scripts/workflow_failure_notify.sh` (regression-tested in
  `scripts/test_workflow_failure_notify_alert_failure.sh`). The
  canary's liveness count (`canary-run-count`) is conclusions-free by
  design - the alert's runs are overwhelmingly `skipped` (the `if:`
  gate rejects the vast majority of watched completions), so
  any-conclusion-counts is the only query that answers "did it run" -
  and that same property is blind to health: an alert workflow stuck
  failing reads `run_count=100` and the canary's own outcome record
  prints `status: "pass"` while every failure alert it owes the nine
  watched workflows is offline. This repository lived exactly that
  shape on 2026-09-15/16: a 12-run failure burst (runs
  34932285931..35148794218, every run dying at the `Open new issue`
  step, [#447](https://github.com/kubestellar/homebrew-tap/issues/447)'s
  missing-checkout defect) left zero trackers, because the alert's own
  filing step is the failure path; the `startup_failure` mode is
  unreachable by physics (a `workflow_run` arm never fires for a
  source run that failed at startup, and the alert cannot watch
  itself - the #708 self-listing loop), and the patrol scopes to
  `pull_request_target` `startup_failure` bursts only. The count mode
  asks the complementary question through the same Actions API: of the
  alert's runs in the same window the liveness query reads, how many
  concluded `failure` and how many `startup_failure`, each through the
  server-computed `total_count` with the conclusion selected
  server-side (`status=`), so no page ceiling can undercount either.
  It exits 0 whatever the counts (a non-zero count is the detected
  state; the alarm branch belongs to the calling step) and 1 on a dead
  or unparsable query, so an unmeasured window can never read as a
  healthy one. The body mode renders the RUNNING-but-FAILING alarm -
  never the never-runs wording `canary-body` carries, because the
  liveness step counted these runs and a trigger hunt is provably the
  wrong response. Verified live 2026-12-16: the alert holds 13
  historical failures and zero in any recent window, so the detector
  lands while the window is clean, before the next instance. The canary's health step counts the alert workflow's own failing
  runs: `alert-canary.yml`'s `Check the alert workflow's runs are
  succeeding` step (issue #1063's workflow half) runs the count mode
  beside the liveness step every canary run, exits 0 on a measured
  clean window and alarms (exit 1, deduplicating onto the same
  `Workflow failure: Open Issue on Scheduled Workflow Failure`
  tracker title the liveness alarm files) on any in-window `failure`
  or `startup_failure`; a dead query writes `alert_failure_status=
  query_error` to its outputs before exiting 1, so an unmeasured
  window can never read as a healthy one. The both-directions wiring
  doc-drift suite `scripts/test_alert_failure_wiring_doc_drift.py`
  held this entry to the unwired state until the wiring landed and
  now holds the live-coverage wording. The by-hand form still works
  from any checkout between canary runs:
  `REPOSITORY=kubestellar/homebrew-tap ALERT_FILE=scheduled-workflow-failure-issue.yml scripts/workflow_failure_notify.sh alert-failure-count`.
  The health window's record legs (`alert_failure_status`,
  `alert_failure_count`, `alert_failure_startup_count` and
  `alert_failure_action`, the #1019 family's alert-health member) have
  landed script-side: the `canary-summary` mode reads them, guards
  them (fail-fast vocabulary, non-negative-integer counts,
  status/count and status/action coherence) and emits them between the
  weekly and stuck legs. Both halves have landed: the summary step's
  `env:` binds all four legs from the health step's `$GITHUB_OUTPUT`
  on every exit path, so every wired canary run carries the health
  window's measured state in the one grep-able record line (held to
  the wired state in both directions by
  `scripts/test_canary_summary_alert_failure_wiring_doc_drift.py`,
  whose `ALERT_FAILURE_LEGS_WIRED` constant flipped in the same
  change that landed the bindings).
- **Alert-dispatch health** (the alert layer's dispatch workflow
  itself) has the matching structured-summary record, script-side:
  `scripts/alert_issue_summary.sh` (issue
  [#1113](https://github.com/kubestellar/homebrew-tap/issues/1113),
  the console-marketplace #1428 class's tap instance, regression-
  tested in `scripts/test_alert_issue_summary.sh`) emits one bounded
  `ALERT_ISSUE_SUMMARY:` line (status/job/action/watched_count — no
  exporter, no external data flow) via
  `scripts/lib_emit_summary.sh`, the bash owner of the shared
  `'<PREFIX>: {json}'` contract. The `action` leg is the record's
  reason to exist: the dispatch job already delegates its whole
  filing decision to the tested `file-alarm` mode, whose write-ahead
  `action=comment|issue` line (#1028's rule) the step captures into a
  shell variable and never republishes — so on a firing run (verified
  live 2026-12-18 on run 49088667281, which commented on tracker
  #1001: zero `SUMMARY: {` lines in the whole run log) the one
  observable that says what the run did dies in the step log. The
  record also names the checked-nothing class: the workflow's
  lifetime runs are overwhelmingly `skipped` (the newest 600 all are
  — the `if:` gate correctly rejects green watched completions), and
  a skipped run produces zero log lines, so "the alert saw a green
  run and correctly did nothing" and "the gate drifted so far it
  admits nothing" read identically from the Actions tab. The
  `action` leg's absent word is the literal `unknown` — never `none`
  — so a gated-out job and a measured did-nothing stay
  distinguishable; `watched_count` is derived at run time from the
  workflow's own `on.workflow_run.workflows:` watch list (never a
  pasted constant, the #810 lesson). **The record is live**: the
  `alert-issue-summary` job of
  `scheduled-workflow-failure-issue.yml` (a `needs: [open-issue]` +
  `if: always()` sibling job — moved out of the `open-issue` job by
  [#1124](https://github.com/kubestellar/homebrew-tap/issues/1124),
  because a step-level `if: always()` cannot cross a job-level gate
  and every green watched completion skipped the whole job, leaving
  zero log lines — binding `JOB_STATUS` from
  `needs.open-issue.result`, `JOB_NAME=alert-issue`, and
  `ALERT_ISSUE_ACTION` from the `open-issue` job's re-published
  `alert_issue_action` output, the same #1019-family re-prefix every
  canary detector step applies) invokes the script on every
  workflow_run completion, so a firing, failing or
  correctly-gated-out run each leaves one grep-able record line
  behind. `scripts/test_alert_issue_summary_wiring_doc_drift.py`
  holds this entry to the wired state in both directions: a change
  that unwires the step must restore the pending sentence in the
  same change.
- **Failure-signal drift health** has a derivation gate for the
  alerting layer's coverage lists:
  `scripts/test_scheduled_workflow_failure_signal_drift.py` (issue #932,
  the tap instance of the class ruled on in
  kubestellar/console-marketplace#1200) derives the scheduled-workflow
  set from the workflow tree (a top-level `schedule:` block under
  `on:`) and checks all three hand-maintained failure-signal lists
  against it, both directions: the alert workflow's
  `on.workflow_run.workflows:` watch list (every scheduled workflow
  watched; every watched name a real workflow), the invariants suite's
  `EXPECTED_WATCHED_WORKFLOWS` set (equal to the derived set, so list
  and copy cannot drift together), and this document's alert-watch
  paragraph plus the runbook's When-to-Use trigger bullets (every
  watched name enumerated; the "all nine watched workflows" count
  claim matching the tree). It landed warning-only per the owner
  ruling on that proposal ("do it, as a warning-only gate first (one
  release), then enforce") and flipped to enforcing on 2026-12-10,
  after the gate survived a green release window (the scheduled
  07:48 UTC run and the 08:31 UTC main-push run both green): a
  mismatch now fails the suite. The `WARNING_ONLY = False` constant
  in the suite records the completed enforcement step. **One
  PR-surface caveat** ([#939](https://github.com/kubestellar/homebrew-tap/issues/939)):
  the gate's verdict is produced only by `validate-formulae.yml`'s
  unit-test job, whose dorny `detect-changes` filter carries no
  `.github/workflows/**` entry, so a workflow-file-only PR — the
  instance-five shape — skips that job and merges without seeing the
  verdict; the gate reaches such changes only on the daily scheduled
  run and the post-merge push. The #939 fix is to run this suite from
  `actionlint.yml`'s `workflow-paths` job (the job that always runs
  on workflow-file PRs), and the suite derives its caveat from both
  surfaces, so the wiring PR that lands the step must drop this
  caveat in the same change. Treat a
  `scheduled-workflow failure-signal drift gate` failure as instance
  five of the #441/#551/#620/#926 class: add the missing display name
  to the watch list and the lockstep edits the invariants suite and
  this paragraph pin.
- **Workflow-lint health** has the matching structured-summary record for
  the third `actionlint.yml` job: the `workflow-paths` job ("path filters
  cover invoked files", the gate added in #793) already ran
  `scripts/actionlint_summary.sh`, but the script's count table predated
  the job, so its `ACTIONLINT_SUMMARY:` line reported a literal
  `file_count:0` on every run since the job was added. The script now
  counts the workflow files that job's gate iterates, so its record
  matches the `actionlint`/`shellcheck` jobs' records (status/job/counts
  only — no exporter, no external data flow). Applied in
  [#811](https://github.com/kubestellar/homebrew-tap/pull/811), closing
  [#810](https://github.com/kubestellar/homebrew-tap/issues/810).
- **Workflow-lint health** also has a gate for GitHub's 360-minute default
  job timeout: the `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_timeouts.py` (tested in
  `scripts/test_check_workflow_timeouts.py`) as a sibling of its
  path-filter gate, so a normal job added without a `timeout-minutes:` cap
  fails the `path filters cover invoked files` check with a
  `workflow job-timeout gate: FAIL` banner instead of silently inheriting
  the 360-minute default (the gap tracked in
  [#806](https://github.com/kubestellar/homebrew-tap/issues/806), after
  #788/#789 had to cap `codeql.yml` and `pr-verifier.yml` by hand when a
  hung job billed a runner for six hours). Reusable-workflow callers
  are exempt by construction (GitHub rejects the key on a calling job),
  so their caps live in the reusable workflows themselves
  (`kubestellar/infra` for this tap, per #806's design). The gate
  and its wiring landed in
  [#807](https://github.com/kubestellar/homebrew-tap/pull/807) and
  [#812](https://github.com/kubestellar/homebrew-tap/pull/812). The
  runbook's "Immediate Triage" step 8 names the banner and the remedy,
  and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_timeouts_doc_drift.py`, the gate-family
  pin the action-pin and push-concurrency siblings now share.
- **Workflow-lint health** also has a gate for mistyped action pins: the
  `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_action_pins.py` (tested in
  `scripts/test_check_workflow_action_pins.py`) as a sibling of its
  path-filter and job-timeout gates, so an action pinned to two
  different commit SHAs across this repository's workflows fails the
  `path filters cover invoked files` check with a
  `workflow action-pin gate: FAIL` banner instead of reaching a
  scheduled run on `main` (the gap tracked in
  [#842](https://github.com/kubestellar/homebrew-tap/issues/842), where
  one hex digit of an `actions/checkout` pin in
  `startup-failure-patrol.yml` was mistyped and the patrol's own run
  failed `startup_failure` with an un-actionable `Unable to resolve
  action` error before its first step: a typo class actionlint cannot
  see, since a 40-hex-digit string is a syntactically valid ref). The
  gate aggregates every `uses:` SHA pin per action across all workflow
  files and fails on any disagreement; floating tags remain
  Scorecard's concern, not this gate's. The runbook's "Immediate
  Triage" step 9 names the banner and the remedy, and both documents'
  entries are held to the wiring by
  `scripts/test_check_workflow_action_pins_doc_drift.py` (the
  gate-family pin the job-timeout gate established), so a re-homed or
  renamed gate fails a test instead of leaving the docs misstating CI
  behaviour.
- **Workflow-lint health** also has a gate for push-burst run waste: the
  `workflow-paths` job of `actionlint.yml` runs
  `scripts/check_workflow_concurrency.py` (tested in
  `scripts/test_check_workflow_concurrency.py`) as a sibling of its
  path-filter, job-timeout and action-pin gates, so a workflow
  triggered by `push` that omits a top-level `concurrency:` group or
  its `cancel-in-progress: true` fails the
  `path filters cover invoked files` check with a
  `workflow push-concurrency gate: FAIL` banner instead of silently
  running duplicate analyses on heads a later commit supersedes (the
  gap tracked and closed by
  [#869](https://github.com/kubestellar/homebrew-tap/issues/869),
  which landed with the script half in
  [#870](https://github.com/kubestellar/homebrew-tap/pull/870):
  `scorecard.yml` was the last bare push-triggered workflow, and
  goreleaserbot's per-formula push bursts — one commit per formula,
  seconds apart — produced seven overlapping Scorecard pairs in 30
  push runs). Scope is `push` only: a `pull_request`-triggered
  workflow keyed on `github.ref` sees one ref per branch, where a
  cancel-in-progress group buys nothing. The script half landed in
  [#870](https://github.com/kubestellar/homebrew-tap/pull/870) and the
  wiring landed with the `scorecard.yml` group it made green. The
  runbook's "Immediate Triage" step 10 names the banner and the
  remedy, and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_concurrency_doc_drift.py` (the same
  gate-family pin `scripts/test_check_workflow_timeouts_doc_drift.py`
  established), so a re-homed or renamed gate fails a test instead of
  leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a parity gate for the two copies of
  each PR-relevant path list: `brew-ci.yml` and `validate-formulae.yml`
  each carry the same list twice — the `on.push.paths` filter that
  decides whether a push to `main` re-runs the workflow, and the
  `dorny/paths-filter` `filters: |` block whose `any` output the
  `detect-changes` job uses to decide whether the main job runs on a
  `pull_request`. Nothing kept the two hand-synced copies equal: the
  drift already fired twice (#722 grew `push.paths` without the dorny
  list, and #731 filed the same two entries for the dorny half), and a
  third one-sided edit would again let a PR that touches only a
  brew-relevant helper skip `brew audit + install smoke test` on its
  own PR. `scripts/check_workflow_paths.py --pr-filter-parity` (same
  module as the path-filter gate, tested in
  `scripts/test_check_workflow_paths.py`) fails with a
  `workflow PR-filter parity gate: FAIL` banner while the two lists in
  one workflow disagree, naming each side's extra entries. The mode
  is live CI coverage: the `workflow-paths` job of `actionlint.yml`
  runs `scripts/check_workflow_paths.py --pr-filter-parity` (banner:
  `workflow PR-filter parity gate: FAIL`), whose own `paths:` filter
  covers `.github/workflows/**`, so a workflow-file-only PR — the
  exact PR shape that produces the drift — runs it on its own PR.
  `validate-formulae.yml`'s unit-test arm still runs the mode where
  its dorny filter matches, and the mode can be reproduced locally
  with `python3 scripts/check_workflow_paths.py --pr-filter-parity`.
  The wiring landed in
  [#883](https://github.com/kubestellar/homebrew-tap/pull/883) per
  the spec folded into the then-open
  [#869](https://github.com/kubestellar/homebrew-tap/issues/869),
  which closed as complete when #870 merged (the script half and the
  folded spec landed in
  [#866](https://github.com/kubestellar/homebrew-tap/pull/866) and
  [#851](https://github.com/kubestellar/homebrew-tap/issues/851));
  #869 is the closed record of the wiring, not an open tracker.
  The docs' wording is pinned in both directions by
  `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`,
  the same discipline the weekly-stale and patrol-liveness entries
  follow, so this clause tracks the wiring state.
- **Workflow-lint health** also has a count-drift gate:
  `scripts/check_contributing_count_drift.py` (tested in
  `scripts/test_check_contributing_count_drift.py`) fails with a
  `contributing-count-drift:` banner when CONTRIBUTING.md's
  local-gates suite counts no longer equal the suites themselves
  (the tap instance of the class accepted as
  [console#25685](https://github.com/kubestellar/console/issues/25685)
  option A; filed here as
  [#969](https://github.com/kubestellar/homebrew-tap/issues/969),
  where 676 claimed vs 732 actual had stood for two days). The gate
  recomputes each count the way the doc's own sentence describes it
  (unittest's discover-and-count for `scripts/test_*.py`,
  `run_shell_tests.sh` discovery for `scripts/test_*.sh`), so a PR
  that adds a test file without touching CONTRIBUTING.md fails its
  own CI run instead of drifting until the next manual recount;
  both directions fail (a doc that overstates and one that
  understates). The gate's script half landed in
  [#970](https://github.com/kubestellar/homebrew-tap/pull/970) and
  the workflow half — the `workflow-paths` job of `actionlint.yml`
  running it as a sibling of its five earlier gates, with
  `CONTRIBUTING.md` added to that workflow's path filters — landed
  in [#997](https://github.com/kubestellar/homebrew-tap/pull/997),
  after which the gate fired on `main` within the hour on the
  #970/#991 merge race (tracker
  [#995](https://github.com/kubestellar/homebrew-tap/issues/995):
  both PRs green at their own heads, only the combined `main`
  carried a stale count). The runbook's "Immediate Triage" step 12
  names the banner and the remedy, and both documents' entries are
  held to the wiring by
  `scripts/test_check_contributing_count_drift_doc_drift.py` (the
  gate-family pin the timeout gate established), so a re-homed or
  renamed gate fails a test instead of leaving the docs misstating
  CI behaviour.
- **Workflow-lint health** also has a mode-env gate:
  `scripts/check_workflow_mode_env.py` (tested in
  `scripts/test_check_workflow_mode_env.py`) fails with a
  `workflow mode-env gate: FAIL` banner when a workflow step invokes
  a mode of `workflow_failure_notify.sh` or
  `startup_failure_patrol.sh` whose `require` list names an env var
  the step neither binds in its `env:` block nor exports in its run
  block, and that is not in the runner's default env, so the mode
  would refuse at run time ("missing required env var") on the
  branch that reaches it — the class that fired twice in production
  and was found only by reddened scheduled runs after merge
  ([#982](https://github.com/kubestellar/homebrew-tap/issues/982)'s
  credential-less re-query,
  [#983](https://github.com/kubestellar/homebrew-tap/issues/983)'s
  never-exported `WEEKLY_FILE`). The gate extracts each mode's
  `require` list from the scripts and the step's supplied set from
  three sources (`env:` block keys, run-block `export` names, and
  the runner's documented default env — the set review added when
  the gate's first cut flagged the canary's two liveness steps for
  `GITHUB_SERVER_URL`/`GITHUB_RUN_ID`, which the runner sets on
  every step). The gate's script half landed in
  [#991](https://github.com/kubestellar/homebrew-tap/pull/991) and
  the workflow half — the `workflow-paths` job of `actionlint.yml`
  running it as a sibling of its six earlier gates — landed in
  [#1008](https://github.com/kubestellar/homebrew-tap/pull/1008).
  The runbook's "Immediate Triage" step 13 names the banner and the
  remedy, and both documents' entries are held to the wiring by
  `scripts/test_check_workflow_mode_env_doc_drift.py` (the same
  gate-family pin), so a re-homed or renamed gate fails a test
  instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a download-digest gate:
  `scripts/check_workflow_download_digests.py` (tested in
  `scripts/test_check_workflow_download_digests.py`) fails with a
  `workflow download-digest gate: FAIL` banner when a workflow step
  fetches a release asset or installer script at run time and executes
  it without verifying a digest in the same step — the class #527
  filed (mutable tag plus no integrity check on the actionlint
  bootstrap), #528 half-fixed by pinning the installer *script* URL
  while explicitly deferring the digest check, and #1009's ruling
  (option A) closed with both the site pin (the actionlint bootstrap
  now fetches the tarball directly and checks `${ACTIONLINT_SHA256}`
  through `sha256sum -c`) and this standing check, because the class
  had already propagated into two sibling repos through porting — the
  propagation shape per-site fixes fail to stop. The gate's script
  half, its site pin and its workflow wiring landed together in the
  #1009 change. The runbook's "Immediate Triage" step 14 names the
  banner and the remedy, and both documents' entries are held to the
  wiring by `scripts/test_check_workflow_download_digests_doc_drift.py`
  (the same gate-family pin), so a re-homed or renamed gate fails a
  test instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a step-output gate:
  `scripts/check_workflow_step_outputs.py` (tested in
  `scripts/test_check_workflow_step_outputs.py`) fails with a
  `workflow step-output gate: FAIL` banner when a workflow step reads
  a `steps.<id>.outputs.<key>` expression whose key no step of that
  workflow writes to `$GITHUB_OUTPUT` (or whose id no step declares) -
  the class the live instance carried on `main` until #1034's fix:
  `alert-canary.yml`'s summary step had bound `RUN_COUNT` from
  `steps.alert-liveness.outputs.run_count` since the #971 wiring
  (2026-12-11), the alert-liveness step had never written a
  `run_count` output, and the binding's `|| 'unknown'` fallback fired
  on every canary run since - verified on the Dec-14 06:59 UTC run's
  env group (`RUN_COUNT: unknown`) while the record's `run_count`
  read its value only because the step re-queried the Actions API,
  a second authenticated query per run that existed to paper over
  the dead hand-off. The gate reads the three write shapes the tree
  carries (single-line `echo "key=..."`, the multi-line
  `{ ... } >> "$GITHUB_OUTPUT"` tally block, and the passthrough of a
  captured mode stdout, credited through the mode's own emitted-key
  lines) and the two read shapes (`env:` bindings and `if:`/`run:`
  expressions), from executed lines only. The gate runs in
  `actionlint.yml`'s `workflow-paths` job (the "Check step-output
  reads resolve to real writes" step, beside the mode-env gate that
  covers the env half of the same hand-off), and its real-repo test
  also runs through the daily `validate-formulae` unittest discovery
  ([issue #1034](https://github.com/kubestellar/homebrew-tap/issues/1034)
  landed both halves: the gate itself in PR #1035, the wiring and the
  one-line `run_count` write in its follow-up). The runbook's
  "Immediate Triage" step 15 names the banner
  and the remedy, and both documents' entries are held to the wiring
  by `scripts/test_check_workflow_step_outputs_doc_drift.py`, so a
  re-homed or renamed gate, a doc that claims the unwired gate as
  live CI coverage, or a wiring PR that forgets the doc flip fails a
  test instead of leaving the docs misstating CI behaviour.
- **Workflow-lint health** also has a mode-arm lockstep gate:
  `scripts/check_mode_arm_lockstep.py` (tested in
  `scripts/test_check_mode_arm_lockstep.py`) fails with a
  `mode-arm lockstep: FAIL` banner when either dispatch script's
  unknown-mode error string and its `case "$mode"` arm set differ in
  either direction - a new arm whose name is missing from the
  `*)` arm's expected list (a caller passing it gets an error
  message that denies the mode exists), or a stale name for a
  removed arm - the class issue
  [#1042](https://github.com/kubestellar/homebrew-tap/issues/1042)
  filed after finding the suites spot-check the error string by
  name (3 of 11 names in the notify suites, 1 of 5 in the patrol
  suite) and nothing derives the lockstep, the same derivation gap
  the parked
  [console-marketplace#1379](https://github.com/kubestellar/console-marketplace/issues/1379)
  proposal names for the patrol family. The gate's arm parser is the
  nested-case-aware walk `check_workflow_mode_env.py` established,
  reduced to arm names. The gate runs in
  `actionlint.yml`'s `workflow-paths` job, in the step named
  "Check dispatch mode arms match the error strings" beside the
  mode-env and step-output gates (wired in the gate's own issue
  [#1042](https://github.com/kubestellar/homebrew-tap/issues/1042)),
  and its real-repo test
  `scripts/test_check_mode_arm_lockstep.py` runs in the daily
  `validate-formulae` unittest discovery beside it. The runbook's
  "Immediate Triage" step 16 names the banner and the remedy, and
  both documents' entries are held
  to the wiring by
  `scripts/test_check_mode_arm_lockstep_doc_drift.py` (the same
  gate-family pin), so a re-homed or renamed gate, a doc that
  claims the unwired gate as live CI coverage, or a wiring PR that
  forgets the doc flip fails a test instead of leaving the docs
  misstating CI behaviour.
- **Alert-coverage gap for `pull_request_target` `startup_failure` bursts
  (was unalerted; now patrolled):** correlated
  `pull_request_target` `startup_failure` bursts (all four such workflows
  failing with zero jobs, zero check runs and 404 logs on one PR event,
  while every `pull_request`-triggered workflow on the same head SHA stays
  green) were **not alerted on** from first observation until the
  scheduled Actions-API patrol landed
  ([`startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml),
  which files a deduplicated `workflow-failure` issue from a daily
  26-hour-lookback query of the Actions API). The patrol is detection
  only; classification still follows the runbook's response ladder
  (verify the signature, corroborate against siblings, no workflow churn
  on an externally correlated burst). First
  observed in this repository on 2026-12-04 06:43:51 UTC on
  PR [#807](https://github.com/kubestellar/homebrew-tap/pull/807)'s head;
  the event did not stay a short transient — **every** `pull_request_target`
  run that day failed (22 of 22 in this repository, 06:43:51Z through at
  least 12:44:26Z), same-minute correlated with sibling `kubestellar/*`
  repositories across an org-wide window that began at 02:54:36Z, ran past
  12:46Z, and hit 100% of checked sibling runs too — an external condition
  on GitHub's privileged dispatch path, not a repo-local defect (evidence
  and the response ladder:
  [Scheduled Workflow Failure Runbook — incident
  class](../runbooks/scheduled-workflow-failure/incident_class_correlated.md)).
  Merge safety was never at risk (both required checks run on
  `pull_request` and were green on every affected head), so the cost of the
  gap is misdirected triage time, not user impact — and paging on every
  external burst would alert on a condition this repository cannot act on
  beyond the runbook's response steps. The runbook names the exact
  escalation criterion for proposing detection (a burst recurring at a rate
  that materially delays PR processing — crossed by the full-day,
  100%-failure 2026-12-04 event, on which the PR-title check, greetings and
  both Copilot conveniences ran on zero PR events) and records the
  constraint proven in
  [kubestellar/console-kb#3980](https://github.com/kubestellar/console-kb/issues/3980):
  a `workflow_run`-triggered arm in
  [`scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
  can never observe these runs (GitHub does not start the downstream run for
  a `startup_failure` source), so the only viable detector is a scheduled
  Actions-API patrol, which lives under `.github/workflows/` and needs a
  workflows-capable lane or maintainer to land. That patrol has since
  landed as
  [`startup-failure-patrol.yml`](../.github/workflows/startup-failure-patrol.yml)
  (daily 08:13 UTC, 26-hour lookback, deduplicated `workflow-failure`
  issue), so the gap entry above records the pre-patrol state and the
  constraint that ruled out the `workflow_run`-arm alternative; the
  patrol's query, window filter and body rendering are regression-tested
  in `scripts/startup_failure_patrol.sh`
  (`scripts/test_startup_failure_patrol.list-runs.sh`, the split family
  part that carries them). One property of that
  coverage is worth reading before relying on it during a burst: the
  26-hour lookback is measured **from run time**, so the patrol's record
  of a burst is only as complete as its own run cadence — every day the
  patrol does not run (a failed run, a dead schedule, a fix awaiting the
  next cron) permanently drops that day's pre-~06:13 UTC runs from every
  future window. On 2026-12-05 the patrol's first scheduled run failed
  before its first step (mistyped action pin, #842) and the fix
  (PR #843) was not followed by a `workflow_dispatch` run, so the last 17
  in-class runs of the 2026-12-04 outage will never appear in any
  auto-filed burst issue. The patrol's first completed run (2026-12-06
  08:19 UTC, filing #867) then demonstrated both halves of the property
  in one day: it detected the live recurrence (112 in-class runs across
  17 branches, still externally correlated), and it also showed what the
  missing dispatch cost: the 65 in-class runs between the #843 fix and
  that cron sat unwatched by the only detector for ~19.5 hours because
  the fix was again left to the next cron rather than dispatched (the
  runbook's 2026-12-06 recurrence record carries both figures). The
  runbook's Closing the Loop section carries the dispatch-and-verify
  rule that prevents a recurrence; the 2026-12-06 event is its first
  recorded violation. The burst itself ended **2026-12-09** by
  root-cause remedy (repository Actions policy 28097 re-allowing
  `pull_request_target`; first healthy start 15:38:49Z, first
  `success` 16:38:00Z, last in-class run 14:54:44Z), the owner closed
  the count-record tracker #906 at 15:40:12Z on that evidence, and the
  record is finalized, not rotated: no successor tracker is open, the
  2026-12-10 patrol files a fifth tracker for the burst's tail
  (expected, not a regression), and the first clean window is the
  2026-12-11 08:13 UTC run (the runbook's fifth-day record carries the
  boundary runs and the close-audit ruling).
- **Alert-coverage gap for weekly workflows that stop running (was
  unwatched; script half landed, now wired):** four workflows in
  this repository run on a weekly cron — `codeql.yml` (Mon 04:00 UTC),
  `scorecard.yml` (Mon 06:00), `fuzz.yml` (Mon 08:00) and `actionlint.yml`
  (Mon 12:00) — and the scheduled-workflow-failure alert fires only on
  `workflow_run` `completed` events. A weekly workflow that stops
  triggering entirely (disabled in the Actions UI, `schedule:` dropped in
  a refactor, or GitHub's 60-day scheduled-workflow inactivity
  auto-disable) produces zero events, so the alert cannot see it; the
  canary's 24h liveness check watches only
  `scheduled-workflow-failure-issue.yml` itself (and the patrol since
  the #837 wiring landed — both near-daily); and this document's
  "fraction of scheduled runs that succeed" SLI is vacuous with no runs
  in the denominator. A weekly period also means up to seven days of
  blindness before a human could even suspect the loss. The historical
  instance: `actionlint.yml`'s weekly schedule landed Sunday 2026-09-20
  ([#517](https://github.com/kubestellar/homebrew-tap/pull/517)) and its
  first scheduled run was 2026-09-28 — the missing Monday produced no
  signal anywhere, and only a later audit reading the run history
  noticed. `scripts/workflow_failure_notify.sh` gained the tested
  `weekly-stale` / `weekly-stale-body` modes (pinned by
  `scripts/test_workflow_failure_notify_weekly_stale.sh`, red-first
  verified): `weekly-stale` resolves one weekly workflow's newest run of
  any event and prints a single `verdict=fresh|stale  age_hours=<A>
  limit_hours=<P+G>  created_at=<ISO>` line (period default 168h + 60h
  grace; a failed query is fatal, exit 1, never a verdict; a workflow
  with no runs at all prints `stale` with `age_hours=unknown`, never
  fresh), and `weekly-stale-body` renders the single-line alarm body
  carrying the weekly-cadence context. The modes are invoked by the canary: the
  `Check weekly workflows are not stale` step in
  `.github/workflows/alert-canary.yml` (the natural home: it is already
  the daily watchdog, and a fresh-check on all four files costs four
  API calls in the same run) resolves each of the four files' verdict
  and files or comments on a deduplicated per-file tracker when the
  verdict is stale, so a canary run's log carries all four
  `verdict=` lines.
- **Formula currency** (the missed-update direction of channel
  integrity, issue
  [#1128](https://github.com/kubestellar/homebrew-tap/issues/1128)) has
  its detector script half:
  `scripts/check_formula_currency.py` (regression-tested in
  `scripts/test_check_formula_currency.py`, 37 cases) compares every
  formula's pinned `version` - read through
  `scripts/formula_parser.py`, the single `.rb` parsing owner this
  repository mandates - against its upstream repository's newest
  stable (non-prerelease, non-nightly) releases, queried through the
  read-only GitHub API with the same `subprocess.run` touchpoint
  `scripts/lib_burst_api_walk.py`'s `_gh_api` established, one query
  per distinct upstream repository. A formula more than one stable
  release behind (the threshold absorbing the same-day publish lag
  the git history shows; `BEHIND_THRESHOLD`, default 1) is the stale
  verdict: the release exists, the artifacts exist, and the
  brew-publish leg that should have landed the formula commit
  silently did not - the direction the nightly-clobber postmortem's
  detection findings name for the channel that never even had the
  WARN ("wrong content lands" is `validate_formulae.py`'s
  non-fatal nightly-channel WARN; "update never lands" is this
  check). Every run emits one bounded `FORMULA_CURRENCY_SUMMARY:`
  line (status/formula_count/stale_count/max_behind/stale_list - no
  exporter, no external data flow) via `scripts/lib_emit_summary.py`,
  the Python owner of the shared `'<PREFIX>: {json}'` contract, and
  the exit polarity is the failed-query-is-fatal rule every detector
  here carries: `ok` exits 0, `stale` exits 1 (a detected state, the
  WARN the issue's detect-and-record-first discipline asks for, not
  a gate regression), and a dead or unparsable query, a truncated
  stable list, a formula from an unmapped upstream or an unmeasurable
  gap exits 1 with `status: query_error` and every count the literal
  `unknown` - never 0 - so an unmeasured window can never read as a
  current one. `scripts/test_formula_currency_doc_drift.py` pins the
  SLI row above to the script and its record in both directions.
  **The workflow half is wired** (issue #1139 landed it): the
  `Check formula currency against upstream releases` step in
  `validate-formulae.yml`'s `unit tests + drift check` job runs the
  detector on the daily `43 7 * * *` schedule and on every
  push/pull_request path that already runs the drift checks - the
  workflow runs daily for exactly this class of time-passing drift,
  and its `permissions: contents: read` covers the releases read.
  The by-hand form stays the between-schedules backstop the doc
  has always taught:
  `python3 scripts/check_formula_currency.py --check kubestellar/homebrew-tap`
  (verified live 2026-12-18: `status:"ok"`, `formula_count:3`,
  `max_behind:0` - all three formulae current against
  `v0.9.27`/`v0.4.2`).
- **Alert-coverage gap for the seven event-triggered reusable-caller
  workflows (script half landed, now wired):** `add-help-wanted.yml`
  ("Add Help Wanted Label", `issues: labeled`), `assignment-helper.yml`
  ("Assignment Helper", `issue_comment: created`), `copilot-dco.yml`
  ("Copilot DCO", `pull_request`), `feedback.yml` ("Feedback Wanted",
  `pull_request: closed`), `label-helper.yml` ("Label Helper",
  `issue_comment: created`), `greetings.yml` ("Greetings", `issues` +
  `pull_request_target`) and `ai-fix.yml` ("AI Fix with Copilot",
  `issues` + `pull_request_target` + `workflow_dispatch`) delegate
  their entire job body to
  `kubestellar/infra` reusables at pinned SHA `220beeeb`, and every
  startup-failure detector in this repository is structurally blind
  to them: the alert workflow's `workflow_run` arm can never observe
  a `startup_failure` source (GitHub does not start the downstream
  run, the console-kb#3980 constraint), `list-runs` filters to the
  `pull_request_target` burst class by design (an **event-scoped**
  filter — the projection selects `.event == "pull_request_target"`,
  so a dual-trigger caller's `issues`-event runs are dropped exactly
  like a pure event caller's runs, the boundary the
  [#1132](https://github.com/kubestellar/homebrew-tap/issues/1132)
  widening corrected by keying class membership on the event: a
  workflow carrying `pull_request_target` is excluded only when that
  is its sole event trigger, so `greetings.yml` and `ai-fix.yml` are
  table members since the widening, the same class rule the mcp
  (#1716) and console-marketplace (#1440) sibling fixes landed), the
  weekly-stale liveness table watches `schedule:`-bearing files only,
  and the stuck-queued window holds runs that never concluded. The
  class hit this repository on **2026-07-03 01:40–03:15 UTC** — four
  runs (`add-help-wanted` ×2, `assignment-helper` ×2, each concluding
  `startup_failure` with zero jobs) riding the org-wide
  permissions-reshape window console records as its
  [#20190](https://github.com/kubestellar/console/issues/20190)
  instance (88 `feedback` + 39 `label-helper` runs there over 3.25
  days, found by a chance audit, not a detector) — and the same
  June-30..July-3 window held four Greetings `issues`-event
  `startup_failure` runs (2026-06-30T05:12:25Z through
  2026-07-01T21:59:07Z, run ids 28421904595, 28470488157,
  28484478197, 28550492997, each verified zero-job) the five-member
  table counted as zero. Nothing fired here:
  the four runs were found by the Actions-API query the landed mode
  automates. The script half has landed:
  `scripts/startup_failure_patrol.sh`'s `event-caller-failure-count`
  mode (eleven red-first cases plus the e10a warn-arm case in
  `scripts/test_startup_failure_patrol.event-caller.sh`, e1–e11) counts the watch
  table's (`EVENT_CALLER_WATCH_TABLE`) runs concluded
  `startup_failure` in a 26-hour window (`EVENT_CALLER_WINDOW_HOURS`,
  overridable), with both window bounds stated server-side, the name
  filter riding the `--jq` projection, pagination on each page's raw
  count, and a page-cap-exhausted walk fatal — and
  `scripts/test_event_caller_watch_table_doc_drift.py` pins the watch
  table to the seven workflow files in both directions (a deleted
  file leaves a stale entry; an un-enumerated event-triggered infra
  caller lands un-enumerated, and the two dual-trigger members are
  held in the table against a re-application of the old file-scoped
  exclusion). The workflow half has landed too: the
  `Check for event-caller startup failures` step of
  `alert-canary.yml` reads the count and files on a detected window
  with the same dedup and `file-alarm` shape the stuck step carries,
  and the summary record binds the `EVENT_CALLER_*` legs from the
  step's outputs (issue #1110's wiring half). The record legs carry
  the same contract the script half established —
  `scripts/workflow_failure_notify.sh`'s `canary-summary` mode reads
  `EVENT_CALLER_STATUS` / `EVENT_CALLER_RUN_COUNT` /
  `EVENT_CALLER_ACTION` (each defaulting to the literal `unknown`,
  guarded by the vocabulary and status/count and status/action
  coherence checks the stuck legs established, case 20 of
  `scripts/test_workflow_failure_notify_canary_summary.sh`), and
  `scripts/test_canary_summary_event_caller_wiring_doc_drift.py`
  pins both halves to the wired state. The manual triage shape is
  the runbook's 18th numbered triage step
  ([Immediate Triage](../runbooks/scheduled-workflow-failure/immediate_triage.md)),
  and the by-hand command remains the between-runs backstop. This is
  the tap port of console-kb#4311 / console#26039; the class is
  org-wide because all five files are near-identical across the
  kubestellar repositories (the two dual-trigger members are
  near-identical across the siblings too — docs#8092 is the docs
  instance of the same boundary gap).
- **Alert-canary health** has the same gap shape for the state class
  no conclusion-based arm can see: a **cancelled** run. The
  cross-PR cancellation defect
  ([#1158](https://github.com/kubestellar/homebrew-tap/issues/1158),
  `pr-verifier.yml`'s `github.ref` concurrency group collapsing every
  `pull_request_target` run into one shared group) stranded the
  `Verify PR Title` check on open PRs #1154/#1155 at the 2026-12-21
  07:49Z dependabot burst, and nothing noticed: the canary's failure
  window counts `failure`/`startup_failure` conclusions (a cancelled
  run has neither), the patrol's `list-runs` and
  `event-caller-failure-count` modes filter those same conclusions,
  `stuck-queued-count` holds runs that never concluded, and
  `weekly-stale` reads the newest run's age — which a cancelled
  newest run satisfies as fresh. Seven cross-PR cancellations sat in
  the Actions tab between 2026-10-05 and 2026-12-21 before a manual
  Actions-API analysis found them. The script half has landed:
  `scripts/startup_failure_patrol.sh`'s `stranded-check-count` mode
  (twenty-two red-first cases plus the sc10a warn-arm case in
  `scripts/test_startup_failure_patrol.stranded.sh`, sc1-sc22) counts
  (workflow, head-branch) pairs whose **newest** run concluded
  `cancelled` **and** whose branch still has an **open PR** — the
  same-PR supersede is excluded by construction (the walk is
  newest-first and only a pair's first-seen run counts, so a
  superseded pair's newest run is the green canceller), with both
  window bounds stated server-side, pagination on each page's raw
  count, and a page-cap-exhausted walk fatal. The open-PR resolution
  reads each run's **own head-repository owner** (this repository
  carries thirteen `pull_request_target` runs on fork heads —
  `test/patrol-policy-cutoff` under ChinesePrince07,
  `fix/issue-858` under kr-subh — so resolving a fork head against
  the repository owner would query the wrong owner and silently drop
  the strand), and an octal-shaped or zero
  `STRANDED_CHECK_WINDOW_HOURS` is rejected loudly rather than
  octal-read by the arithmetic. The workflow half is landed: the
  `Check for stranded checks` step of `alert-canary.yml` reads the
  count (the tested stranded-check-count mode) and files on a
  detected window, with `STRANDED_CHECK_STATUS`/
  `STRANDED_CHECK_RUN_COUNT`/`STRANDED_CHECK_ACTION` legs in the
  summary record (the record half landed first: the
  `canary-summary` mode reads the three legs, each defaulting to
  the literal `unknown`, guarded by the vocabulary and
  status/count and status/action coherence checks the stuck legs
  established, case 21 of
  `scripts/test_workflow_failure_notify_canary_summary.sh`), the
  record-side-first order every window family took.
  `scripts/test_stranded_check_wiring_doc_drift.py` held both docs
  to the unwired state in both directions until the step landed,
  and the mode header is held by the fourth site of
  `scripts/test_script_docstring_wiring_doc_drift.py` (the #1152
  class's pin). The manual triage shape is the runbook's 19th
  numbered triage step, and the by-hand command remains the
  between-runs backstop. The structural fix has landed: PR #1159
  (issue #1158) re-keyed `pr-verifier.yml`'s group on the PR
  number, so future bursts no longer cancel across PRs; the mode
  stays as the class's coverage (a re-introduced shared
  `pull_request_target` group, on this workflow or any other,
  strands checks again) and for residue a burst leaves behind.

## Recommendations (no backend configured)

No observability backend (metrics/tracing exporter) is confirmed for this repository,
and none is added here. If one is adopted in the future, the SLIs above map cleanly to:

- A counter/ratio of `brew-ci.yml` and `validate-formulae.yml` conclusions per run,
  labeled by workflow and OS.
- A duration metric from merge timestamp to first failing check, for detection latency.
- A duration metric from incident issue `created_at` to rollback PR `merged_at`, for
  mitigation latency.

Until a backend is confirmed, these SLIs should be reviewed manually from GitHub Actions
run history and incident issue timelines.
