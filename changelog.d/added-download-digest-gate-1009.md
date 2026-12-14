- Added the run-time download-digest gate (#1009, option A): the
  actionlint bootstrap in `.github/workflows/actionlint.yml` now fetches
  the actionlint v1.7.7 linux_amd64 tarball directly and verifies its
  sha256 (`023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757`,
  from the release's own checksums file, re-verified against a fresh
  download) instead of running the upstream installer that piped the
  tarball into `tar` with no digest check anywhere on the path - the
  deferred half of #527/#528. The standing check half is
  `scripts/check_workflow_download_digests.py` (17-test suite plus the 6-test gate-family doc pin, 100%
  coverage ratchet membership): it scans every workflow run block for
  release-asset and installer-script fetches and fails when the step
  performs no same-step digest verification, wired into the
  `workflow-paths` job of `actionlint.yml` as a sibling of the six
  earlier gates, with the slo.md bullet, runbook triage step 14, and
  the `test_check_workflow_download_digests_doc_drift.py` gate-family
  pin.
