## What changed

- `scripts/test_verify_release_artifacts.sh` gained Case 11: the
  `shasum` fallback arm of `sha256_of()` now has a regression pin.
  The case builds a PATH that carries a real `shasum` and the other
  external commands the script needs but deliberately no
  `sha256sum`, then asserts the full happy path (download, sha256
  match, archive contents check, pass summary) still succeeds
  through the fallback. Red-first verified by breaking the fallback
  (`shasum -a 224`): all three assertions fail; pristine main
  passes. The case skips with a clear message on a machine without
  `shasum` (the same skip shape `test_formula_fuzz.sh` uses for a
  missing `ruby`).

## Why

The kcov shell gate's merged report on main run 49113985314
(97.69% aggregate) lists `verify_release_artifacts.sh` line 81 -
`shasum -a 256 "$1" | awk '{print $1}'` - as zero-execution. Line
by line, 23 of the 24 uncovered lines in that report are kcov
line-attribution artifacts or fixture-copy blind spots with real
behavioral tests behind them; line 81 was the one genuine gap, and
issue #990's artifact list misclassified it. Every CI runner ships
`sha256sum`, so nothing exercised the branch a stock macOS machine
(without coreutils) takes on every invocation: a regression there -
a dropped `-a 256`, a wrong awk field - would land green on every
PR and only surface for a macOS user as a false sha256 mismatch on
a healthy artifact.
