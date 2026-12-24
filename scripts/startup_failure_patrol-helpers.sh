#!/usr/bin/env bash
# startup_failure_patrol-helpers.sh - the shared scaffold the
# startup_failure_patrol family parts source (issue #1213, the
# kubestellar-mcp #1806 shape): the harness wiring (test_lib.sh, the
# work dir, the script under test), the four gh stub generators
# (make_stub_gh, make_page_stub_gh, make_capped_stub_gh,
# make_event_caller_stub_gh), and the shared emit_policies_403_arm.
# Each family part (startup_failure_patrol.<part>.test.sh) sources
# this file first and ends with its own `finish` call; the parts stay
# top-level so run_shell_tests.sh's flat -maxdepth 1 discovery keeps
# finding them and test_lib.sh's fail_count stays per-part.
#
# Sourced, never executed directly: this file carries no finish call
# and no assertions of its own.

# shellcheck disable=SC2034  # SCRIPT and REPO_ROOT are consumed by the
# family parts that source this scaffold, not by this file itself.
set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/startup_failure_patrol.sh"

make_work_dir

# make_stub_gh <dir> <tsv_or_empty> <exit_code>
# Writes a fake `gh` on PATH that records its argv to $dir/gh.argv,
# prints <tsv_or_empty> on stdout and exits <exit_code>. Only a `gh api`
# invocation is expected; anything else is an error so a regression that
# starts calling `gh` from an unexpected code path is caught here.
# emit_policies_403_arm - prints the stub-script lines every stub gh
# generator needs so the policies endpoint answers the 403 shape the
# repository token gets live (list-runs resolves its burst cutoff
# there first and falls back loudly); the arm exits BEFORE the
# numbered-page bookkeeping so the walk's page numbering stays keyed
# on run-page requests only. Shared by make_stub_gh,
# make_page_stub_gh and make_capped_stub_gh so the three generated
# stubs cannot drift apart (the jscpd ratchet would otherwise count
# the copies as clones).
emit_policies_403_arm() {
  cat <<'ARM'
# The policies endpoint answers the 403 shape the repository token
# gets live and does NOT consume a numbered page slot (list-runs
# resolves its burst cutoff there first; the walk's page numbering
# must stay keyed on run-page requests only).
for arg in "$@"; do
  case "$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
ARM
}

make_stub_gh() {
  local dir="$1" tsv="$2" exit_code="$3"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
# The policies endpoint answers the 403 shape the repository token
# gets live (list-runs resolves its burst cutoff there first and falls
# back loudly); serving the run TSV for it would make the helper parse
# run rows as policies.
for arg in "\$@"; do
  case "\$arg" in
    repos/*/actions/policies*)
      echo "gh: Resource not accessible by integration (HTTP 403)" >&2
      exit 1 ;;
  esac
done
printf '%s' "$tsv"
exit $exit_code
STUB
  chmod +x "$dir/gh"
}


# make_event_caller_stub_gh <dir> <page_files...>
# Writes a fake `gh` that records its argv to $dir/gh.argv, counts
# calls in $dir/gh.calls, and serves the numbered page files in call
# order (page 0 first). Anything but `gh api` fails the stub so a
# regression that starts calling `gh` from an unexpected code path is
# caught here. Unlike make_stub_gh this stub answers ONLY the
# event-caller invocation (the policies endpoint is never queried by
# this mode), and multi-page walks work because the ordinal persists
# across the mode's one-process-per-page calls.
make_event_caller_stub_gh() {
  local dir="$1"; shift
  mkdir -p "$dir"
  local i=0 arms="" page
  for page in "$@"; do
    cp "$page" "$dir/page-$i"
    arms="${arms}      if [ \"\$ORDINAL\" -eq ${i} ]; then cat \"${dir}/page-${i}\"; exit 0; fi
"
    i=$(( i + 1 ))
  done
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
set -u
CALLS_FILE="${dir}/gh.calls"
if [ -z "\${ORDINAL:-}" ]; then
  ORDINAL=0
  if [ -f "\$CALLS_FILE" ]; then ORDINAL="\$(cat "\$CALLS_FILE")"; fi
fi
printf '%s\n' "\$*" > "${dir}/gh.argv"
NEXT=\$((ORDINAL + 1))
printf '%s\n' "\$NEXT" > "\$CALLS_FILE"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
${arms}      echo "fake gh: unexpected call ordinal \$ORDINAL (argv: \$*)" >&2
      exit 1
STUB
  chmod +x "$dir/gh"
}
