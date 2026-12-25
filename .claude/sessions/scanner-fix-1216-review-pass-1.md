# Session notes — scanner fix pass on PR #1216 (review-fix attempt 1/6)

- 2026-12-25 (scanner, review-fix attempt 1/6): fixed the five review
  findings on the patrol-split landing PR, narrowed to the residual
  coverage-floor breach plus the PR-body correction (the lint findings
  were already repaired by 8c9acfb; the branch had also moved under me
  to c920089 via the adjudicator's three-positional test + a main
  merge — rebased on top):
  1. correctness/medium (floors row vs measurement): the seeded floor
     check_file_size_ratchet.sh=88 sat above every measurement the
     branch could produce (85.71% at 8c9acfb, 88.57% at c920089). Root
     cause, pinned from the CI artifact's merged kcov report: lines
     135 (`done < "$MANIFEST"`), 154 and 159-164 (the strict walk's
     `done < <({ ... })` group) are shapes kcov's bash instrumentation
     cannot attribute when the script runs behind the child wrapper —
     plus the suite drove the gate as an untracked `bash "$GATE"`
     grandchild, so the wrapper at shell_coverage_gate.sh:379 was
     bypassed entirely. Fix in the gate's own files, three
     behavior-preserving shape changes (old-vs-new output+exit parity
     verified across eleven fixture shapes): manifest loop and strict
     consumer loop re-expressed as mapfile+for (mapfile keeps an
     unterminated final row exactly like the old `|| [ -n "$line" ]`
     guard); the strict walk moved into a named strict_hot_files()
     consumed by `mapfile < <(strict_hot_files)` (kcov traces a
     single-line function process-sub, never the multi-line group);
     each find gained `|| true` so a missing watched directory cannot
     kill the walk under set -euo pipefail. Suite now drives every
     gate invocation through "${SHELL_COVERAGE_BASH:-bash}". Floor
     re-seeded at the measured 100 (entry ships in this PR — seed
     correction, not a lowering). CI at e27341712e measured 100.00%
     70/70, aggregate 96.09 >= 95, floors pass 48/48.
  2. intent-alignment/low (PR body claims all gates green): posted a
     correction comment citing the two failed runs at the opened head
     95aa06e (Validate Formulae 51669742221, actionlint 51669742203)
     and the three commits that turned it green.
