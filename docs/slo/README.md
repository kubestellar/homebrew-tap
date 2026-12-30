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
([`.github/workflows/scheduled-workflow-failure-issue.yml`](../../.github/workflows/scheduled-workflow-failure-issue.yml),
applied in #441; see the
[Scheduled Workflow Failure Runbook](../../runbooks/scheduled-workflow-failure/README.md))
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
daily [`startup-failure-patrol.yml`](../../.github/workflows/startup-failure-patrol.yml)
joined the watch list when it landed, and the canary joined with it
([#926](https://github.com/kubestellar/homebrew-tap/issues/926)), so all
nine watched workflows now run on a schedule or `main`-branch push and are
covered by the alert. The patrol's own liveness (the mode where it
never runs at all, which no `workflow_run` arm can see) is covered by
the canary's patrol-liveness step
(`Check startup-failure patrol ran in last 24h` in
[`alert-canary.yml`](../../.github/workflows/alert-canary.yml),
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
the canary is the root of the watchdog chain - it carries nine
detector windows (alert-liveness, alert-failure, patrol-liveness,
weekly-stale, stuck-queued, event-caller, stranded-check,
stuck-inprogress, cancelled-failure) - but the #926 reverse-direction observer fires only on a canary run that COMPLETES
red, so a canary that stops triggering entirely (Actions-UI
disable, a dropped `schedule:` block, GitHub's 60-day
inactivity auto-disable) produces zero events, zero issues and
nine quiet windows at once. `scripts/workflow_failure_notify.sh`'s
tested `canary-liveness-count` / `canary-liveness-body` modes are the mirror
of the #837 pair with the watched file bound to
`alert-canary.yml`: the count mode reads the canary's 24h run count
through the Actions API's server-computed `total_count`
(failed-query-is-fatal), and the body mode renders the alarm naming
all nine windows that die with the canary. The wiring host is the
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
| **Formula CI health** | Fraction of `brew-ci.yml` runs on `main` that succeed (brew audit --strict + install smoke test, per OS) | [brew-ci.yml](../../.github/workflows/brew-ci.yml) run history |
| **Formula drift health** | Fraction of `validate-formulae.yml` runs on `main` that succeed (unit tests + drift check + [`verify_release_artifacts.sh`](../../scripts/verify_release_artifacts.sh): sha256 + binary-presence check of all 4 `Hardware::CPU` branches per formula, including the macos-intel and linux-arm64 branches `brew-ci.yml`'s 2-runner matrix never exercises) | [validate-formulae.yml](../../.github/workflows/validate-formulae.yml) run history |
| **Time to detect a broken release** | Time from a broken formula merging to `main` until CI reports failure or a `kind/bug` incident issue is filed | CI run timestamp vs. merge timestamp, or issue `created_at` |
| **Time to rollback/mitigate** | Time from incident detection to a rollback PR merged or formula pinned per the [Formula Rollback Runbook](../../runbooks/formula-rollback.md) | Incident issue timeline |
| **Weekly security-scan health** | Fraction of scheduled `CodeQL Analysis` (`0 4 * * 1`) and `Scorecard analysis` (`0 6 * * 1`) runs that complete successfully | [codeql.yml](../../.github/workflows/codeql.yml) / [scorecard.yml](../../.github/workflows/scorecard.yml) run history; every run's `summary` job emits a `SCAN_SUMMARY:` record (status, job, language_count) via `scripts/scan_summary.sh` (dedupe checklist 1049, landed) |
| **Formula fuzz health** | Fraction of `Fuzzing` (`fuzz.yml`: syntax, structure, URL/checksum checks) runs that succeed | [fuzz.yml](../../.github/workflows/fuzz.yml) run history |
| **Stale-triage health** | Fraction of scheduled `Stale Issues` (`stale.yml`, daily `0 0 * * *`) runs that complete successfully | [stale.yml](../../.github/workflows/stale.yml) run history; every run's `summary` job emits a `SCAN_SUMMARY:` record (status, job) via `scripts/scan_summary.sh` (dedupe checklist 1049, landed) |
| **Formula currency** | Time from an upstream stable release (`kubestellar/kubestellar-mcp` for `kubestellar-ops`/`kubestellar-deploy`, `kubestellar/console` for `kc-agent`) to the corresponding formula commit on `main` — the missed-update direction of channel integrity, the postmortem's other half | `scripts/check_formula_currency.py` (issue [#1128](https://github.com/kubestellar/homebrew-tap/issues/1128)), run from the `validate-formulae.yml` daily schedule (the `Check formula currency against upstream releases` step); every run emits a `FORMULA_CURRENCY_SUMMARY:` record (status, formula_count, stale_count, max_behind, stale_list) |

## SLOs (Service Level Objectives)

The objectives live in five pages, split the
[`lib_runbook_pages`](../../scripts/lib_runbook_pages.py) way (issue
[#1256](https://github.com/kubestellar/homebrew-tap/issues/1256)) so
each concern group can grow without reddening the file-size ratchet
the doc's own hot-file row watches. Every heading anchor the single
file carried resolves on the page that now holds its text:

- [Core SLO targets](slo-core-targets.md) - the health percentages,
  detection and rollback budgets for formula CI, drift, security
  scans, fuzz and stale triage.
- [Structured-summary records and gates](slo-structured-records.md) -
  the per-run `*_SUMMARY:` records and the drift gates that redden
  `unit tests + drift check` for formula CI, fuzz, drift, PR-gate and
  the hot-file size ratchet.
- [Patrol and canary records](slo-patrol-canary-records.md) - the
  burst-patrol and alert-canary record families.
- [Alert layer and workflow-lint gates](slo-alert-layer-and-lint.md) -
  alert-workflow, alert-dispatch, failure-signal drift health and the
  workflow-lint gate family.
- [Alert-coverage gaps and formula currency](slo-coverage-gaps.md) -
  the recorded alert-coverage gaps (startup_failure bursts,
  weekly-stale, event-callers, the state class) and the formula
  currency budget.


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
