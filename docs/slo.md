# SLOs / SLIs — kubestellar/homebrew-tap

This document was split into a directory (issue
[#1256](https://github.com/kubestellar/homebrew-tap/issues/1256): the
single file sat at its 1550-line file-size-ratchet ceiling with zero
headroom, its SLOs section 1418 lines with no subsections, so the
deferred entries could not land). Every section now lives in its own
page under [`docs/slo/`](slo/README.md); that index links every
heading anchor this file used to carry:

- the introduction, the user-facing service and the SLIs table:
  [`slo/README.md`](slo/README.md)
- the core SLO targets (formula CI, drift, detection, rollback,
  security scans, fuzz, stale triage):
  [`slo/slo-core-targets.md`](slo/slo-core-targets.md)
- the structured-summary records and gates:
  [`slo/slo-structured-records.md`](slo/slo-structured-records.md)
- the patrol and canary records:
  [`slo/slo-patrol-canary-records.md`](slo/slo-patrol-canary-records.md)
- the alert layer and workflow-lint gates:
  [`slo/slo-alert-layer-and-lint.md`](slo/slo-alert-layer-and-lint.md)
- the alert-coverage gaps and formula currency:
  [`slo/slo-coverage-gaps.md`](slo/slo-coverage-gaps.md)

The `#slos-service-level-objectives` anchor this file carried (the
runbook's alert-gap pointer targets it) resolves on
[`slo/README.md`](slo/README.md#slos-service-level-objectives), which
keeps the SLOs index and the Recommendations section.

The drift suites and the census gate read the pages as one document
through `scripts/lib_slo_pages.py` (the `lib_runbook_pages.py`
shape), so a needle that moves between pages keeps passing wherever
it lands.
