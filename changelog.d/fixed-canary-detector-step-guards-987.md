## What changed

- `.github/workflows/alert-canary.yml`: the canary's three detector
  steps (`Check alert workflow ran in last 24h`,
  `Check startup-failure patrol ran in last 24h`,
  `Check weekly workflows are not stale`) now carry `if: always()`,
  the guard the summary step already had. Every alarm branch in these
  steps exits 1 by design after filing or commenting on its tracker,
  and under GitHub Actions' default step behavior a failed step skips
  every later unguarded step - so the day a detector fired, the
  canary would have blinded itself to every later window in the same
  run (the mcp sibling fired exactly this suppression live:
  kubestellar-mcp#1590). With the guard, each step's own exit
  contract is unchanged (a detected window still reds the job and
  still files its tracker); only whether later steps run changes.
- `docs/slo.md`: the canary-record paragraph now records that the
  three detector steps carry the guard and the windows are measured
  independently.

## Why

- Issue
  [#987](https://github.com/kubestellar/homebrew-tap/issues/987): the
  suppression chain was armed but unfired in this repository (both
  canary failures so far failed on the last step); the sibling
  repository's identical wiring skipped a seven-workflow measurement
  on the one day a detector fired. The guard keeps the property "a
  detected window never suppresses another detector's measurement"
  true as steps are added, the same property console's patrol and
  docs' canary carry on their equivalent steps.
