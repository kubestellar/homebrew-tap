# KubeStellar Homebrew Tap

Official Homebrew tap for KubeStellar tools.

## Installation

```bash
brew tap kubestellar/tap

# Install the local agent (bridges browser to kubeconfig and Claude Code)
brew install kc-agent

# Install KubeStellar operational tools
brew install kubestellar-ops
brew install kubestellar-deploy
```

## Formula status

| Tool | Homebrew status | Notes |
|------|------------------|-------|
| `kc-agent` | ✅ Available | Install with `brew install kc-agent` |
| `kubestellar-ops` | ✅ Available | Install with `brew install kubestellar-ops` |
| `kubestellar-deploy` | ✅ Available | Install with `brew install kubestellar-deploy` |
| `kubectl-claude` | ❌ Not planned | Use binary releases from [`kubestellar/kubestellar-mcp`](https://github.com/kubestellar/kubestellar-mcp) instead |
| `kubestellar-console` | ❌ Not planned | Use the quick-start script or install from source instead |

## kubectl-claude

`kubectl-claude` is not published as a Homebrew formula in this tap today.
The upstream project now lives at
[`kubestellar/kubestellar-mcp`](https://github.com/kubestellar/kubestellar-mcp)
and ships the two supported binaries you can install from this tap right now:

```bash
brew tap kubestellar/tap
brew install kubestellar-ops kubestellar-deploy
```

> `brew install kubestellar/tap/kubectl-claude` is not planned.
> Use binary releases from [`kubestellar/kubestellar-mcp`](https://github.com/kubestellar/kubestellar-mcp), the formulas above, or the Claude Code plugins below.

### What it installs

- `kubestellar-ops` — multi-cluster diagnostics, RBAC analysis, and security checks
- `kubestellar-deploy` — app-centric deployment, GitOps, Helm, and rollout workflows

### Basic usage

```bash
# Inspect clusters from your current kubeconfig
kubestellar-ops clusters list
kubestellar-ops clusters health

# Run the deployment tool as an MCP server for Claude Code
kubestellar-deploy --mcp-server

# Print the exact version, build date and git commit of each tool
kubestellar-ops version
kubestellar-deploy version
```

### Configuration

- The CLI tools use your current kubeconfig by default.
- Set `KUBECONFIG` if you want to use a non-default config file.
- No separate API key is required for the binaries themselves.

```bash
export KUBECONFIG=$HOME/.kube/config
```

### Claude Code plugin workflow

If you want the Claude Code marketplace workflow mentioned above, add the
KubeStellar marketplace and install the plugins explicitly:

```text
/plugin marketplace add kubestellar/claude-plugins
/plugin install kubestellar-ops
/plugin install kubestellar-deploy
/mcp
```

After `/mcp`, you should see both plugins connected.

### Common use cases

- Audit cluster health, pod issues, and warning events across clusters
- Inspect RBAC permissions and security misconfigurations
- Deploy or update an app across multiple clusters
- Run Helm or GitOps workflows through Claude Code

### Build from source

If you prefer to install from source, follow the upstream project:

```bash
git clone https://github.com/kubestellar/kubestellar-mcp.git
cd kubestellar-mcp
go build -o bin/kubestellar-ops ./cmd/kubestellar-ops
go build -o bin/kubestellar-deploy ./cmd/kubestellar-deploy
sudo mv bin/kubestellar-* /usr/local/bin/
```

See the upstream repository for releases and full documentation:
<https://github.com/kubestellar/kubestellar-mcp>

## kubestellar-console

Multi-cluster Kubernetes management console with built-in AI support.

> **Note:** A `kubestellar-console` Homebrew formula is not planned.
> Use the quick-start script below or install from source.

### Quick start

Pin to a published release so a push to `kubestellar/console@main` cannot
silently change what runs on your machine, and use `curl -f` so an HTTP
error from `raw.githubusercontent.com` fails the pipeline before `bash`
reads a stray error page from stdin. Replace the tag below with the
console release you want to install
([browse releases](https://github.com/kubestellar/console/releases)):

```bash
curl -fsSL https://raw.githubusercontent.com/kubestellar/console/v0.4.3/start.sh | bash
```

Prefer to review the script before executing it (the recommended path):

```bash
curl -fsSL https://raw.githubusercontent.com/kubestellar/console/v0.4.3/start.sh -o /tmp/kc-console-start.sh
less /tmp/kc-console-start.sh    # audit it
bash /tmp/kc-console-start.sh
```

This downloads and runs the pre-built KubeStellar Console binary, starts `kc-agent` as a background daemon, and opens your browser automatically. Press `Ctrl+C` to stop the console (kc-agent continues in background).

### Configuration

The quick-start script is configured with flags, not environment variables
(there is no `KC_CONSOLE_PORT` or `KC_DATA_DIR`; those described the launcher
wrapper of the Homebrew formula removed in #22):

| Flag | Description | Default |
|------|-------------|---------|
| `--port`, `-p` | Console server port | `8080` |
| `--dir`, `-d` | Install directory (binaries, PID files, logs, `.env`) | `./kubestellar-console` |
| `--version`, `-v` | Console release tag to install | latest stable |
| `--channel`, `-c` | Update channel: `stable` or `unstable` | from `~/.kc/settings.json`, else `stable` |

| Environment Variable | Description | Default |
|---------------------|-------------|---------|
| `GITHUB_CLIENT_ID` | GitHub OAuth client ID (optional) | (none) |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth client secret (optional) | (none) |
| `FEEDBACK_GITHUB_TOKEN` | GitHub PAT for the in-console Contribute / Bug Report dialog (optional; `GITHUB_TOKEN` is accepted as an alias) | (none) |
| `FRONTEND_URL` | Public URL the console advertises for itself, used when the reverse proxy in front of it is not on the same origin (optional) | `http://localhost:8080` |

The first two variables are read by `start.sh` itself; the last two are read
by the console binary the script launches (`start.sh` persists whatever is in
`.env` and exports it before starting the binary, so all four reach the
console through the same file). When `FEEDBACK_GITHUB_TOKEN` is unset and
stdin is not a terminal (as with `curl | bash`), the script prints a note
telling you to add it to `.env` to enable issue submission; run it
interactively and it prompts for the token instead.

To enable GitHub OAuth login, create `.env` either in the install directory
(`./kubestellar-console/.env`) or in the directory you run the script from —
`start.sh` reads both. A `~/.kubestellar-console/.env` is **not** read:

```bash
mkdir -p ./kubestellar-console
cat > ./kubestellar-console/.env <<'EOF'
GITHUB_CLIENT_ID=your-client-id
GITHUB_CLIENT_SECRET=your-client-secret
# Optional: enables the Contribute / Bug Report dialog
FEEDBACK_GITHUB_TOKEN=your-feedback-token
EOF
```

Without OAuth credentials the console runs with local kubeconfig access and
no GitHub sign-in.

## kc-agent

Local agent for KubeStellar Console - bridges your browser to your kubeconfig and Claude Code CLI.

### Installation

```bash
brew tap kubestellar/tap
brew install kc-agent
```

### Usage

```bash
# Start the agent (runs on localhost:8585)
kc-agent
```

### Checking which build you have

Each binary reports its exact build - version, commit and build time - from
its own version command:

```bash
# kc-agent: version, commit SHA and build time
kc-agent --version
# example output at the formula-pinned v0.4.3:
# kc-agent version 0.4.3 (commit: 05b540fb7ef6b8bcb2559de35753a8140e9f8b9f, built: 2026-12-20T08:07:53Z)

# kubestellar-ops / kubestellar-deploy: version, build date and git commit
kubestellar-ops version
# example output at the formula-pinned v0.9.29 (three lines):
# kubestellar-ops version 0.9.29
#   Build date: 2026-12-27T05:09:25Z
#   Git commit: 277ac294433ebe402bd5ccac3972cd68a1737032
kubestellar-deploy version
# kubestellar-deploy reports the same three-line shape as kubestellar-ops.
```

`brew info` shows the formula's declared version, not the installed binary's
self-reported one, so the version commands above are the way to tell which
build you are actually running. That matters if you installed or upgraded
during the January-29 to December-4 2026 nightly-clobber era, when the stable
channel briefly served nightly builds on some days; the
[nightly-clobber postmortem](docs/postmortems/2026-01-29-nightly-clobber-stable-channel.md)
records the full history and the channel-integrity fixes.

### Configuration

| Environment Variable | Description | Default |
|---------------------|-------------|---------|
| `KC_ALLOWED_ORIGINS` | Comma-separated list of extra allowed origins for WebSocket connections | localhost, `127.0.0.1`, `console.kubestellar.io`, and `*.ibm.com` |
| `KC_AGENT_TOKEN` | Shared secret for authentication (browser/WebSocket requests must present it) | auto-generated random token per session (printed to stderr) |
| `--allowed-origins` flag | Comma-separated extra origins, same as the env var | (none) |

Since `v0.3.43`, when `KC_AGENT_TOKEN` is unset the agent auto-generates a
random per-session token and is never unauthenticated; set the variable to
pin a stable secret across restarts (see the
[kc-agent authentication section](https://github.com/kubestellar/console#kc-agent-bridge-self-hosted-console-to-your-clusters)
of the upstream README).

#### Adding Custom Origins

If you're running the console on a custom domain:

```bash
# Single origin
KC_ALLOWED_ORIGINS="https://my-console.example.com" kc-agent

# Multiple origins
KC_ALLOWED_ORIGINS="https://console1.example.com,https://console2.example.com" kc-agent
```

### Security

- **Origin Validation**: Only allows WebSocket connections from the default origins (localhost, `127.0.0.1`, `console.kubestellar.io`, `*.ibm.com`) plus any origins you add via `KC_ALLOWED_ORIGINS` or `--allowed-origins`
- **Localhost Only**: Binds to `127.0.0.1` - not accessible from other machines
- **Token Auth**: Always authenticated - a shared secret via `KC_AGENT_TOKEN` when set, otherwise an auto-generated random per-session token
- **Command Allowlist**: Only permits safe kubectl commands

## Community

Questions, bug reports, and feature requests for anything installed from
this tap are welcome in the KubeStellar community:

- **Slack**: [#kubestellar-dev](https://cloud-native.slack.com/channels/kubestellar-dev) on CNCF Slack — development discussion and help
- **Mailing lists**: [kubestellar-dev](https://groups.google.com/g/kubestellar-dev) for announcements, design proposals and development; [kubestellar-users](https://groups.google.com/g/kubestellar-users) for usage questions and help
- **Community meetings**: calendar, agendas, and recordings at the [community meetings page](https://kubestellar.io/docs/community/meetings) — open to all participants
- **Issues per project**: [kc-agent](https://github.com/kubestellar/console/issues) tracks the local agent and the console; [kubestellar-ops / kubestellar-deploy](https://github.com/kubestellar/kubestellar-mcp/issues) track the MCP tools. Tap-specific problems (a formula that will not install or upgrade) should be filed [in this repository](https://github.com/kubestellar/homebrew-tap/issues) — or as an [incident report](https://github.com/kubestellar/homebrew-tap/issues/new?template=incident.md) when installs are broken.

## Links

- [KubeStellar Console](https://github.com/kubestellar/console)
- [KubeStellar MCP](https://github.com/kubestellar/kubestellar-mcp)
- [KubeStellar](https://kubestellar.io)
- [Claude Plugins Marketplace](https://github.com/kubestellar/claude-plugins)

## Operations

If `brew install`/`brew upgrade` is broken for any formula in this tap, start here:

- [Formula Rollback Runbook](runbooks/formula-rollback.md) — detection, triage, rollback, and user self-service recovery steps
- [Scheduled Workflow Failure Runbook](runbooks/scheduled-workflow-failure/README.md): triage a failing `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, or `actionlint` run; the automated `workflow_run`-based failure-alert workflow that files the tracking issue is already live; also covers the correlated [`pull_request_target` `startup_failure` burst class](runbooks/scheduled-workflow-failure/incident_class_correlated.md) (detected by the daily [startup-failure patrol](.github/workflows/startup-failure-patrol.yml), the only viable detector since a `workflow_run` arm can never observe a `startup_failure` source; see the incident-class section)
- [CI / Scheduled-Scan Failure Detection Runbook](runbooks/ci-scan-failure-detection.md) *(superseded — kept for historical background only)*
- [SLOs/SLIs](docs/slo/README.md) — CI health targets and detection/mitigation time budgets
- [File an incident report](https://github.com/kubestellar/homebrew-tap/issues/new?template=incident.md)
- [Postmortem template](docs/postmortem-template.md) — for incidents exceeding the mitigation budget or affecting more than a handful of users
- [Postmortems index](docs/postmortems/README.md) — filed postmortems with date, severity, and one-line summaries

## License

Apache License 2.0
