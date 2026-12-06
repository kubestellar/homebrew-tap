# Apply `main` branch protection (admin runbook)

**Status: APPLIED (2026-10-09).** The settings below are live on `main`;
the original request was tracked in
[#678](https://github.com/kubestellar/homebrew-tap/issues/678), applied and
verified by the repo admin in its closing comment. This runbook is kept as
the reference for re-applying or adjusting the protection state (all of it
requires repo admin; the GitHub App used by agents gets 403 on this
endpoint, and non-admin reads get 403 too; `gh api
repos/kubestellar/homebrew-tap/branches/main` reports `protected: true` to
any reader).

## What is applied

The admin's applied shape differs from this runbook's original proposal in
three deliberate ways, all recorded in #678's close comment:

- **Two required contexts, not three:** `brew-ci gate` (the summary job
  added by [#700](https://github.com/kubestellar/homebrew-tap/pull/700),
  because the matrix legs report under different names when run vs skipped)
  and `unit tests + drift check`. The per-OS matrix-leg contexts this
  runbook originally proposed would stay "Expected" forever on doc-only
  PRs; `brew-ci gate` passes when the matrix is legitimately skipped.
- **No required approving reviews:** `required_pull_request_reviews` was
  deliberately left off (the proposal's
  `required_approving_review_count: 1` was not applied) because hive
  automation merges its own PRs with zero approvals; a review requirement
  would deadlock that flow. CI contexts gate the merge instead.
- **No `restrictions` block:** `goreleaserbot` pushes are authenticated
  with an admin PAT, so `enforce_admins: false` is the scoped bypass that
  admits them; `restrictions.users` would not match the admin-PAT identity
  and would break the formula publish flow.

Force pushes and deletions are disabled, matching the proposal.

## Apply (re-apply or adjust)

```bash
gh api -X PUT repos/kubestellar/homebrew-tap/branches/main/protection --input - <<'JSON'
{
  "required_status_checks": {"strict": false, "contexts": [
    "brew-ci gate",
    "unit tests + drift check"]},
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
```

If the formula publish flow is ever moved behind PRs instead (GoReleaser
`brews.repository.pull_request.enabled: true`), revisit the two deliberate
omissions (required approving reviews and a `restrictions` block) as a
single decision, and update `.github/branch-protection-policy.md` in the
same change.

## Verify

```bash
gh api repos/kubestellar/homebrew-tap/branches/main/protection \
  --jq '{checks: .required_status_checks.contexts, enforce_admins: .enforce_admins.enabled, reviews: .required_pull_request_reviews, force_push: .allow_force_pushes.enabled, deletion: .allow_deletions.enabled}'
```

Expect `checks` to list the two contexts, `reviews` to be `null`,
`enforce_admins` to be `false`, and both of `force_push`/`deletion` to be
`false`.
