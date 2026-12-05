---
name: Incident Report
about: Report a broken formula release or other user-impacting incident
title: "[incident] <short description>"
labels: "kind/bug,lifecycle/frozen"
assignees: ""
---

## Incident Summary

**Date/Time (UTC):**  
**Duration:**  
**Severity:** <!-- P1 / P2 / P3 / P4 — see ../../docs/severity-levels.md for definitions -->
**Status:** <!-- Investigating / Mitigated / Resolved -->

**Affected formula(e):** <!-- kubestellar-ops / kubestellar-deploy / kc-agent -->

**Installed binary's version output:** <!-- paste the output of the affected binary's version command: `kc-agent --version`, `kubestellar-ops version`, or `kubestellar-deploy version`. `brew info` shows the formula's declared version, not what your installed binary actually is, so this line is how triage tells a stable-channel report from a nightly-channel one. -->

## Impact

<!-- What was affected? How many users? Which platforms (macOS/Linux, amd64/arm64)? What functionality was degraded or unavailable? -->

## Timeline

| Time (UTC) | Event |
|------------|-------|
|            | Incident detected |
|            | Investigation started |
|            | Root cause identified |
|            | Mitigation applied (e.g. pin, rollback PR opened) |
|            | Resolved |

## Root Cause

<!-- Describe the technical root cause. Be specific. -->

## Mitigation / Resolution

<!-- What was done to stop the bleeding and restore service? Link to the rollback runbook steps followed and any rollback PR. -->

See: [Formula Rollback Runbook](https://github.com/kubestellar/homebrew-tap/blob/main/runbooks/formula-rollback.md)

## Contributing Factors

<!-- What conditions allowed this to happen? (e.g., missing CI check, unvalidated SHA256, no smoke test) -->

## Action Items

| Action | Owner | Due Date | Issue |
|--------|-------|----------|-------|
|        |       |          |       |

## Lessons Learned

<!-- What did we learn? What should we do differently? -->

## Postmortem

<!-- Per ../../docs/severity-levels.md: any P1 or P2 incident, or any incident
that exceeds the ../../docs/slo.md ≤2-hour rollback budget regardless of
level, should get a postmortem. Copy ../../docs/postmortem-template.md into
docs/postmortems/YYYY-MM-DD-<short-title>.md and link it here once filed. -->

**Postmortem required (P1/P2 or >2h):** <!-- Yes / No -->
**Postmortem link:** <!-- link once filed, or N/A -->
