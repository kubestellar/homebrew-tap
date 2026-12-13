## What changed

- `.github/workflows/validate-formulae.yml`'s "Enforce shell coverage
  gate" step raises `SHELL_COVERAGE_MIN` 80 -> 95, the re-derivation
  issue #1004's recommendation names now that the gate's denominator
  is clean: with the `\.py` exclusion landed in the same PR, the
  observed main floor is 97.69% (1013/1037 lines, identical on main
  runs 49070714499, 49083646695 and 49088731100 across two different
  head commits), so 95 keeps run-to-run variance headroom below the
  floor while closing most of the ~14-point band the polluted
  denominator left unmeasured (the 80 of issue #990 was calibrated
  against the 82.36%-reading aggregate, which was really ~80% of real
  shell lines). The step's comment records the calibration evidence.
- `scripts/test_shell_coverage_ratchet_wiring.sh` (new): pins that the
  workflow's ratchet value stays at or above the clean calibration,
  red-first verified (it fails against a workflow still carrying
  `SHELL_COVERAGE_MIN: "80"`), the same discipline
  `scripts/test_validate_formulae_kcov_pin.sh` applies to the kcov
  clone's SHA pin.
- `scripts/shell_coverage_gate.sh`'s header comment (the `--help`
  usage text) now states the 95 ratchet and its clean-denominator
  calibration instead of the pre-#1004 80/82.36% numbers.

## Why

The 60 -> 80 ratchet (issue #990) was set while kcov's experimental
Python instrumentation was folding 175 dead `.py` lines into the
merged `percent_covered`: 83.58% reported meant only ~80% of the
actual shell lines were covered. Leaving the gate at 80 after the
denominator is cleaned would keep a ~14-point band in which a real
shell regression lands green, which is the exact regression class the
ratchet exists to catch. Re-deriving in the same PR (rather than a
follow-up) also keeps the value and the denominator semantics in one
reviewable unit: no green run ever exists with a clean denominator
guarded by a polluted-calibration ratchet.
