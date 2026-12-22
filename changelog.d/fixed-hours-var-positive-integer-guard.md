- All six patrol/notify `_HOURS` window variables (`EVENT_CALLER_WINDOW_HOURS`,
  `STUCK_THRESHOLD_HOURS`, `LOOKBACK_HOURS`, the canary modes' `WINDOW_HOURS`,
  `alert-failure-count`'s `WINDOW_HOURS`, `weekly-stale`'s `PERIOD_HOURS` and
  `GRACE_HOURS`) now refuse zero and leading-zero values in the same breath as
  non-numeric ones, and every value that reaches `$(( ))` arithmetic carries a
  `10#` base-10 belt (issue #1164, the #1160 stranded-mode guard ported to its
  six sibling sites). Before, four of the six sites printed a clean-window
  count (exit 0) over a window they never measured: a zero window measured
  nothing, and the live Actions API answers `total_count 0` for the malformed
  `created=..*` range an empty lower bound produces, so a malformed window
  read as a healthy canary instead of a refusal.
