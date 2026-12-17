# Postmortems Index

This directory contains the incident postmortems for `kubestellar/homebrew-tap`. Per the policy in [`docs/severity-levels.md`](../severity-levels.md#when-to-write-a-postmortem) and [`docs/slo.md`](../slo.md), a postmortem is written for any **P1** or **P2** incident, or any incident exceeding the 2-hour rollback budget regardless of severity level. New postmortems are filed using the [`docs/postmortem-template.md`](../postmortem-template.md).

| Postmortem | Date | Severity | Summary | Status |
|------------|------|----------|---------|--------|
| [`2026-08-31-brew-ci-linux-untrusted-tap.md`](2026-08-31-brew-ci-linux-untrusted-tap.md) | 2026-08-31 | P2 | `brew-ci.yml` Linux leg refused to load any formula ("untrusted tap") for ~16.6 days; zero Linux CI validation signal | RESOLVED |
| [`2026-01-29-nightly-clobber-stable-channel.md`](2026-01-29-nightly-clobber-stable-channel.md) | 2026-01-29 | P3 | Nightly goreleaser releases clobbered stable-channel formulae for ~10.3 months; channel integrity defect exceeded 2-hour rollback budget | RESOLVED |

All 2 existing postmortems are `RESOLVED`. The P2 entry (2026-08-31) required a postmortem by severity; the P3 entry (2026-01-29) qualified because its terminal instance exceeded the 2-hour rollback budget (16h48m, ~8.4× the SLO).