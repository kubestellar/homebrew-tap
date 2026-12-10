# Branch Protection Policy

The `main` branch of this repository has the following protection rules
enabled (applied by the repo admin on 2026-10-09, closing
[#678](https://github.com/kubestellar/homebrew-tap/issues/678)):

- Require the following status checks to pass before merging (see "Required
  status checks" below for why these two, and the path-filter caveat)
- Do not allow force pushes
- Do not allow deletions
- `enforce_admins: false` - the bypass that admits `goreleaserbot`'s
  formula pushes (see "Known exception" below). This is not scoped to
  that one bot: **every** admin identity bypasses the required checks,
  including `kubestellar-prow[bot]` (tide), which merges this
  repository's PRs. A PR whose required contexts never reported can
  therefore still be merged by tide - observed twice on 2026-12-09
  with fork PRs #860 and #929, whose workflow-approval gate was never
  clicked so neither required context existed on the merged heads
  ([#943](https://github.com/kubestellar/homebrew-tap/issues/943)).
  The contexts bind only identities that choose to honor them; the
  compensating control for fork PRs is documented in
  CONTRIBUTING.md's "PRs from forks" section (approve the workflows
  before merging so the checks actually run).

**Deliberately not enabled:** required approving review count. The hive
automation merges its own PRs with zero approving reviews, so a
`required_pull_request_reviews` block would deadlock that flow; the admin
decision recorded in #678 was to gate merges on the two CI contexts instead
of on review count. The consequence is visible in OpenSSF Scorecard's
Branch-Protection check (score 3/10 on 2026-12-06, warnings: `main` does not
require approvers, codeowners review not required) - that is the accepted
cost of this decision, not a drift from this policy.

## Required status checks

`docs/slo.md` treats a red `main` check on `brew-ci.yml` ("Homebrew CI") or
`validate-formulae.yml` ("Validate Formulae") as a likely user-impacting
incident, not routine noise - but that premise only holds if those checks are
actually required before a PR can merge to `main`. Required contexts:

- `brew-ci gate` (summary job in `brew-ci.yml`; fails if either
  `brew audit + install smoke test (<os>)` matrix leg fails, passes when
  the matrix is legitimately skipped for a doc-only PR)
- `unit tests + drift check`

The matrix legs themselves cannot be required directly: when the gated
matrix job is skipped it reports under the bare name
`brew audit + install smoke test`, not the per-OS names, so a required
per-OS context would stay "Expected" forever on doc-only PRs.

**Path-filter caveat (resolved):** `brew-ci.yml` and `validate-formulae.yml`
previously triggered their `pull_request` jobs only on
`paths: ['Formula/**', ...]`. Per [GitHub's own troubleshooting
docs](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks#handling-skipped-but-required-checks),
GitHub does **not** treat a required status check as skipped-and-passing when
its workflow's path filter doesn't match - the check stays "Pending" forever
and **blocks merge indefinitely**. This was tracked in
[#640](https://github.com/kubestellar/homebrew-tap/issues/640) and fixed by
[#642](https://github.com/kubestellar/homebrew-tap/pull/642): the `paths:`
filter was removed from both workflows' `pull_request` triggers, and each
workflow now starts with a `detect-changes` job
(`dorny/paths-filter`) that the main job gates on via a job-level `if:`, so
the workflow always registers a status check - including a real "success"
for doc-only PRs that don't touch `Formula/**` - instead of staying
"Pending" forever. The required contexts below are safe to enable as
of that fix; #640 is closed.

## Applying

These settings are already live on `main` (applied 2026-10-09, #678). The
path-filter blocker below is resolved (see "Path-filter caveat
(resolved)"), so the two contexts can be required without deadlocking
doc-only PRs. A repository administrator can re-apply or adjust the
settings via the GitHub Settings > Branches UI, or via:

```bash
gh api -X PUT "repos/kubestellar/homebrew-tap/branches/main/protection" --input policy.json
```

Where `policy.json` matches the applied state:

```json
{
  "required_status_checks": {
    "strict": false,
    "contexts": [
      "brew-ci gate",
      "unit tests + drift check"
    ]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false
}
```

Note `required_pull_request_reviews: null` - the applied state deliberately
does not require approving reviews (see the header). The earlier draft of
this policy (pre-#678) proposed `"required_approving_review_count": 1`; the
admin's recorded decision replaced that with the CI-context gate.

## Verify

```bash
gh api repos/kubestellar/homebrew-tap/branches/main/protection \
  --jq '{checks: .required_status_checks.contexts, enforce_admins: .enforce_admins.enabled, force_push: .allow_force_pushes.enabled, deletion: .allow_deletions.enabled}'
```

(The admin's close note on #678 used exactly this command to verify the
application. Non-admin tokens get 403 on this endpoint - the branch is
reported `protected: true` by `gh api repos/kubestellar/homebrew-tap/branches/main`
to any reader.)

The full applied shape, including the three deliberate deviations from
this document's pre-application proposal, is recorded in
[`runbooks/apply-main-branch-protection.md`](../runbooks/apply-main-branch-protection.md).

## Rationale

Addresses security findings tracked in issue #177 (branch protection) and #178 (mandatory code review).

`required_status_checks: null` was previously applied, meaning no CI check
gated merges to `main` - a PR could be approved and merged while `brew-ci.yml`
or `validate-formulae.yml` was still running or had already failed, letting a
broken formula reach `main` (and therefore every live `brew install`/`brew
upgrade`) purely on review approval. Requiring the two contexts above (the
finding originally proposed three; the per-OS matrix legs were collapsed into
the single `brew-ci gate` summary job by
[#700](https://github.com/kubestellar/homebrew-tap/pull/700)) closes
that gap; see issue #340 for the full finding.

## Known exception: automated GoReleaser formula updates

`Formula/**` version/URL/checksum updates are pushed directly to `main` by
`goreleaserbot` on every upstream release, with no associated pull request or
review (see `CONTRIBUTING.md`'s "Release sync" section). This is a real,
recurring exception to PR-gated merges, originally tracked in
[#414](https://github.com/kubestellar/homebrew-tap/issues/414) and resolved
by the admin decision recorded in
[#678](https://github.com/kubestellar/homebrew-tap/issues/678): the bot
pushes are authenticated with an **admin PAT**, and `enforce_admins: false`
is the deliberate, scoped bypass that admits them. It is documented here
rather than in a `restrictions` block because the bot does not push under
its own identity (which is what `restrictions.users` would scope).

The operational consequence is unchanged from #414: do not assume every
commit on `main` touching `Formula/**` has had human review.
`brew-ci.yml`'s post-push run on `main` is the only automated check these
commits receive, and it runs *after* the change is already live to
`brew install`/`brew upgrade`. It has no Linux signal at all during outages
like the one tracked in [#409](https://github.com/kubestellar/homebrew-tap/issues/409).
