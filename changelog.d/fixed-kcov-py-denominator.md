## What changed

- `scripts/shell_coverage_gate.sh` adds `\.py` to the
  `--exclude-pattern` it passes to kcov in both argv shapes it
  produces (the direct per-test invocation and the exported
  `SHELL_COVERAGE_BASH` child wrapper). `scripts/test_shell_coverage_gate.sh`
  gains case 24, which asserts both argv records carry the `.py`
  exclusion (red-first verified against pristine main: both assertions
  fail there).

## Why

kcov v43 instruments Python experimentally, so with
`--include-path=scripts` it registers every `scripts/*.py` file it
recognizes at 0% in every per-test and child report even though the
shell suite never executes them. `kcov --merge` then folds those dead
lines into the top-level `percent_covered` the gate parses: on run
49088731100's merged report the two registered modules
(`check_workflow_concurrency.py`: 117 lines,
`formula_test_fixtures.py`: 58 lines) dragged the aggregate to
1013/1212 = 83.58% while the shell-only aggregate was
1013/1037 = 97.69%. Both modules already sit on the Python 100%
ratchet (`.coveragerc` via `scripts/coverage_gate.py`), so the shell
gate's denominator carried 175 lines the shell suite can never
execute - and the 80 `SHELL_COVERAGE_MIN` ratchet (issue #990) was
calibrated against that polluted denominator. With the exclusion in
place the number the gate guards means "shell coverage" again, and
the ratchet is re-derived from the clean denominator in the same PR
(see `changed-shell-coverage-ratchet-95-1004.md`: 95 against the
observed 97.69% shell-only floor).
