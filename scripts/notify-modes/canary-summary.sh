# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# canary-summary mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `canary-summary` case arm, and the contract docs moved with it.
# canary-summary mode uses (to be called from an `if: always()` step of
# .github/workflows/alert-canary.yml once the workflow half lands, the
# same two-half shape the patrol's PATROL_SUMMARY record took — #839
# script half / #855 wiring):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
#   CANARY_STATUS     - the canary's outcome vocabulary, mirroring
#                       PATROL_STATUS: "pass" (query succeeded, the
#                       alert workflow ran in the window), "stale" (query
#                       succeeded, zero runs — the canary's alarm
#                       condition, the detected state this record
#                       exists to make grep-able), or "query_error" (the
#                       canary-run-count query failed; run_count is
#                       unknown, never zero). Guarded fail-fast
#                       (issue #1220): a value outside the vocabulary
#                       exits 1 before any record is emitted, the same
#                       contract every per-window status leg carries,
#                       and the status/count pair is held coherent
#                       (pass requires a non-zero RUN_COUNT, stale
#                       exactly 0, query_error the literal unknown)
#   RUN_COUNT         - the canary-run-count step's count (0 for a stale
#                       window; for query_error pass the literal
#                       "unknown" so the record cannot be mistaken for
#                       a clean zero). Guarded fail-fast (issue #1220):
#                       a measured count must be a non-negative
#                       integer, the tallies' contract - a non-numeric
#                       binding exits 1 before any record is emitted
# Optional:
#   WINDOW_HOURS      - the window the count was measured over (default
#                       24, matching canary-run-count's own default)
#   CANARY_ACTION     - what the canary did about the window ("none"
#                       for a pass, "comment" or "issue" when it filed
#                       or commented on the workflow-failure alarm,
#                       "skipped" when the alarm steps were skipped
#                       after a query error); defaults to "unknown".
#                       Guarded by CANARY_ACTION_VOCABULARY (a
#                       fail-fast vocabulary check, the same contract
#                       the STUCK_ACTION leg carries) and by
#                       status/action coherence guards: a "pass"
#                       status requires "none" or "skipped", a "stale"
#                       status requires a filing action ("issue"/
#                       "comment"), a "query_error" status requires
#                       "none"/"skipped"/"unknown". An "unknown" action
#                       keeps every status (the unbound state is not a
#                       measured did-nothing, the same one-sided rule
#                       the stuck coherence guards carry), so the
#                       guards are safe ahead of the workflow half
#                       that will bind the env (#1028)
#
# canary-summary also carries the canary's three OTHER detector windows
# (issue #978, the console 25736 record-contract class: one canary run
# measures four windows; a record that describes only the first makes a
# detected window on any other leg read as a clean canary in the one
# grep-able line). Each leg is optional and defaults to the literal
# "unknown" — never "success"/"fresh"/"0"/"clean" — so an unbound leg
# (a by-hand run, a sibling port, a future workflow edit that drops the
# binding) can never read as a measured clean window. The PATROL_LIVENESS
# binding already sat in alert-canary.yml's summary step before this
# change; the mode never read it (the dead hand-off #978 documents), and
# nothing failed — the absent-measurement default is the rule that makes
# such a gap visible in the record instead of invisible everywhere:
#   PATROL_LIVENESS   - the patrol-liveness step's outcome
#                       ("success"/"failure"/"skipped"/"cancelled"), or
#                       the literal "unknown" when not bound. A
#                       "failure" is that step's detected state (the
#                       alarm it filed), not a canary-record error.
#   PATROL_LIVENESS_ACTION - what the patrol-liveness arm DID about
#                       its window ("none" for a measured healthy
#                       patrol window it filed nothing about, "comment"
#                       or "issue" when it commented on or filed the
#                       dead-patrol tracker), or the literal "unknown"
#                       when not bound - never "none": the absent
#                       binding is not a measured did-nothing (the
#                       same polarity every action leg carries). The
#                       run-wide CANARY_ACTION cannot carry this: no
#                       workflow expression derives it from the
#                       patrol-liveness step's filing branches, so a
#                       dead-patrol alarm that comments on its tracker
#                       records patrol_liveness_action "unknown" today.
#                       Guarded by PATROL_LIVENESS_ACTION_VOCABULARY
#                       (a fail-fast vocabulary check, the same
#                       contract STUCK_ACTION carries) and by
#                       status/action coherence guards: a "success"
#                       outcome requires "none" (the step's exit-0
#                       path filed nothing), a "failure" outcome
#                       requires a filing action ("issue"/"comment"),
#                       and an "unknown" outcome requires the literal
#                       "unknown" (a query that died before any branch
#                       ran). An "unknown" action keeps every status
#                       (the unbound state is not a measured
#                       did-nothing), so the guards are safe ahead of
#                       the workflow half that will bind the env.
#   WEEKLY_FRESH      - the weekly-liveness step's fresh-verdict tally
#                       (0-4), or "unknown" when not bound
#   WEEKLY_STALE      - the weekly-liveness step's stale-verdict tally
#                       (the detected state, still exit 0 for the record
#                       — the alarm belongs to the step that filed it),
#                       or "unknown" when not bound
#   WEEKLY_ERROR      - the weekly-liveness step's dead-query tally; a
#                       non-zero value reds this mode (a dead query must
#                       not read as a clean weekly window), "unknown"
#                       when not bound
#   ALERT_FAILURE_STATUS - the alert-health step's status vocabulary
#                       ("clean"/"failing"/"query_error", the #1063
#                       health step's step-output contract), or
#                       "unknown" when not bound
#   ALERT_FAILURE_COUNT - the alert-health step's in-window `failure`
#                       count (the detected state when non-zero, still
#                       exit 0 for the record - the alarm belongs to
#                       the step that filed it), or "unknown"
#   ALERT_FAILURE_STARTUP_COUNT - the alert-health step's in-window
#                       `startup_failure` count, or "unknown"
#   ALERT_FAILURE_ACTION - what the alert-health arm DID about its
#                       window ("none" for a measured clean window it
#                       filed nothing about, "comment" or "issue" when
#                       it commented on or filed the failing-alert
#                       tracker), or "unknown" when not bound - never
#                       "none": the absent binding is not a measured
#                       did-nothing (the same polarity every action
#                       leg carries). The run-wide CANARY_ACTION cannot
#                       carry this: no workflow expression derives it
#                       from the alert-health step's filing branches.
#                       Guarded by ALERT_FAILURE_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "failing" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a query
#                       that died before any branch ran). An "unknown"
#                       action keeps every status, so the guards are
#                       safe ahead of the workflow half that will bind
#                       the env.
#   STUCK_STATUS      - the stuck-queued step's status vocabulary
#                       ("clean"/"stuck"/"query_error", the console
#                       #25737 shape), or "unknown" when not bound
#   STUCK_RUN_COUNT   - the stuck-queued step's count, or "unknown"
#   STUCK_ACTION      - what the stuck arm DID about its window
#                       ("none" for a measured clean window it filed
#                       nothing about, "comment" or "issue" when it
#                       commented on or filed the stuck tracker), or
#                       "unknown" when not bound - never "none": the
#                       absent binding is not a measured did-nothing
#                       (the same polarity every measurement leg
#                       carries). The run-wide CANARY_ACTION below
#                       cannot carry this: no workflow expression
#                       derives it from the stuck step's filing
#                       branches, so a stuck run that comments on its
#                       tracker records action "unknown" today (the
#                       console #25766 class, this repository's 6th
#                       sibling instance)
#   EVENT_CALLER_STATUS - the event-caller step's status vocabulary
#                       ("clean"/"detected"/"query_error"), or
#                       "unknown" when not bound. The sixth detector
#                       window: the event-caller-failure-count mode of
#                       scripts/startup_failure_patrol.sh (the seven
#                       event-triggered reusable-caller workflows of
#                       issue #1108's class after the #1132 widening
#                       keyed membership on the event), wired since
#                       issue #1110's workflow half (the
#                       alert-canary.yml event-caller step and the
#                       summary step's three EVENT_CALLER_* env
#                       bindings) - the legs landed record-side
#                       first, the same order the stuck and
#                       alert-health legs took, so the binding that
#                       landed later was already held to the vocabulary.
#   EVENT_CALLER_RUN_COUNT - the event-caller step's in-window
#                       startup_failure count, or "unknown"
#   EVENT_CALLER_ACTION - what the event-caller arm DID about its
#                       window ("none" for a measured clean window it
#                       filed nothing about, "comment" or "issue"
#                       when it commented on or filed the event-caller
#                       tracker), or "unknown" when not bound - never
#                       "none": the absent binding is not a measured
#                       did-nothing (the same polarity every action
#                       leg carries). Guarded by
#                       EVENT_CALLER_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "detected" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a
#                       query that died before any branch ran). An
#                       "unknown" action keeps every status, so the
#                       guards are safe ahead of the workflow half
#                       that will bind the env.
#   STRANDED_CHECK_STATUS - the stranded-check step's status
#                       vocabulary ("clean"/"stranded"/"query_error"),
#                       or "unknown" when not bound. The seventh
#                       detector window: the stranded-check-count mode
#                       of scripts/startup_failure_patrol.sh (the
#                       cross-PR cancellation class, issue #1158's
#                       detection half landed as PR #1160, folded into
#                       tracker #1147) counts PR-gating checks
#                       stranded by a cancelled `pull_request_target`
#                       run that is the newest run of its (workflow,
#                       head-branch) pair on an open PR - the state no
#                       conclusion- or age-based detector can see. The
#                       legs land record-side first, exactly the order
#                       the stuck (case 13/16), alert-health (case 19)
#                       and event-caller (case 20) families took, so
#                       the binding the workflow half will supply is
#                       already held to the vocabulary and the
#                       coherence guards.
#   STRANDED_CHECK_RUN_COUNT - the stranded-check step's count, or
#                       "unknown"
#   STRANDED_CHECK_ACTION - what the stranded-check arm DID about its
#                       window ("none" for a measured clean window it
#                       filed nothing about, "comment" or "issue" when
#                       it commented on or filed the stranded-check
#                       tracker), or "unknown" when not bound - never
#                       "none": the absent binding is not a measured
#                       did-nothing (the same polarity every action
#                       leg carries). Guarded by
#                       STRANDED_CHECK_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "stranded" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a query
#                       that died before any branch ran). An "unknown"
#                       action keeps every status, so the guards are
#                       safe ahead of the workflow half that will bind
#                       the env.
#   STUCK_INPROGRESS_STATUS - the stuck-inprogress step's status
#                       vocabulary ("clean"/"stuck"/"query_error",
#                       the finished-jobs residue class, the stuck-run
#                       family's second member), or "unknown" when not
#                       bound. The eighth detector window: the
#                       stuck-inprogress-count mode of
#                       scripts/startup_failure_patrol.sh (issue
#                       #1251's script half, landed script-first)
#                       counts runs still `in_progress` older than
#                       STUCK_INPROGRESS_THRESHOLD_HOURS - runs whose
#                       jobs ran and completed while the run-level
#                       record never closed, the state no
#                       conclusion-based or age-based detector can see
#                       (a stuck run updates the timestamps the
#                       liveness arms read as freshness). The legs land
#                       wired with the step (the alert-canary.yml
#                       stuck-inprogress step and this summary step's
#                       three STUCK_INPROGRESS_* env bindings), held to
#                       the vocabulary and coherence guards the stuck
#                       and stranded families established.
#   STUCK_INPROGRESS_RUN_COUNT - the stuck-inprogress step's count, or
#                       "unknown"
#   STUCK_INPROGRESS_ACTION - what the stuck-inprogress arm DID about
#                       its window ("none" for a measured clean window
#                       it filed nothing about, "comment" or "issue"
#                       when it commented on or filed the
#                       stuck-inprogress tracker), or "unknown" when
#                       not bound - never "none": the absent binding
#                       is not a measured did-nothing (the same
#                       polarity every action leg carries). Guarded by
#                       STUCK_INPROGRESS_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "stuck" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a query
#                       that died before any branch ran). An "unknown"
#                       action keeps every status, so the guards are
#                       safe ahead of the workflow half that will bind
#                       the env.
#   CANCELLED_FAILURE_STATUS - the cancelled-failure step's status
#                       vocabulary ("clean"/"detected"/"query_error",
#                       the twin-push blind-spot class, issue #1266's
#                       workflow half), or "unknown" when not bound.
#                       The ninth detector window: the
#                       cancelled-failure-count mode of
#                       scripts/startup_failure_patrol.sh (landed
#                       script-first) counts completed runs on `main`
#                       whose run-level conclusion is `cancelled` while
#                       any of their jobs concluded `failure` - the
#                       combination no conclusion-based, age-based or
#                       status-based detector can see (a cancelled run
#                       has no conclusion the failure arms read, is
#                       outside the queued/in_progress status scopes,
#                       and satisfies every age window as fresh), and
#                       which the stranded-check mode cannot reach
#                       because a `main` push has no open PR on its
#                       head branch. The legs land wired with the step
#                       (the alert-canary.yml cancelled-failure step
#                       and this summary step's three
#                       CANCELLED_FAILURE_* env bindings), held to the
#                       vocabulary and coherence guards the stuck
#                       family established.
#   CANCELLED_FAILURE_RUN_COUNT - the cancelled-failure step's count,
#                       or "unknown"
#   CANCELLED_FAILURE_ACTION - what the cancelled-failure arm DID
#                       about its window ("none" for a measured clean
#                       window it filed nothing about, "comment" or
#                       "issue" when it commented on or filed the
#                       twin-push blind-spot tracker), or "unknown"
#                       when not bound - never "none": the absent
#                       binding is not a measured did-nothing (the
#                       same polarity every action leg carries).
#                       Guarded by
#                       CANCELLED_FAILURE_ACTION_VOCABULARY plus
#                       status/action coherence guards: a "clean"
#                       status requires "none", a "detected" status
#                       requires a filing action, and a "query_error"
#                       status requires the literal "unknown" (a query
#                       that died before any branch ran). An "unknown"
#                       action keeps every status, so the guards are
#                       safe ahead of the workflow half that will bind
#                       the env.
# canary-summary prints a single `CANARY_SUMMARY:
# {status,run_count,window_hours,action}` line via
# scripts/lib_emit_summary.sh (the shared bash owner of the
# `'<PREFIX>: {json}'` CI summary wire contract), plus the generic
# $GITHUB_STEP_SUMMARY table when that variable is set — the
# every-sibling-emits-one convention fuzz_summary.sh, brew_ci_summary.sh,
# unittest_summary.sh, jscpd-ratchet.mjs and startup_failure_patrol.sh's
# patrol-summary established (#544, #730, #726, #735, #811, #829, #839).
# The canary is the alerting layer's own watchdog — the one workflow in
# this repository whose scheduled green run otherwise leaves nothing
# grep-able behind (its job log today shows only the run-count echo and
# the Actions step name), so a clean window, a detected stale alert
# workflow, and a dead query are indistinguishable from the log alone.
#
# Exit status: 0 on success (including failed-jobs' swallow-on-error
# case), 1 on missing mode or missing required env var. canary-summary
# exits 0 when CANARY_STATUS is "pass" or "stale" and 1 on
# "query_error" or any other value, so a step wired with `if: always()`
# still surfaces the query failure through the job conclusion — the
# same contract patrol-summary established for the patrol's own record.

  require REPOSITORY
  require ALERT_FILE
  require CANARY_STATUS
  require RUN_COUNT
  # The run-wide status leg's own vocabulary guard (issue #1220, the
  # same fail-fast contract every per-window status guard carries):
  # the mode's contract documents exactly three statuses (pass, the
  # alert workflow ran in the window; stale, the query succeeded and
  # the count was zero - the detected state; query_error, the count
  # query itself failed), so a binding outside that vocabulary is a
  # caller bug, and the record must not silently carry it as though
  # it were measured. Until this guard the only check on the value
  # was the exit-contract line below the emission, which exits 1
  # AFTER the record is emitted carrying the bad value - the every-
  # other-window rule is refuse-before-record, and the bogus-status
  # case the suite pins (case 4) asserted only the exit code. The
  # workflow's own binding is a two-ternary expression over
  # steps.alert-liveness.outcome, so a fourth word can only arrive
  # through a workflow edit or a by-hand run - exactly the callers a
  # fail-fast guard exists for. The exit-contract line stays: it
  # still carries any status that passes the vocabulary but is
  # neither pass nor stale (impossible today, guarded tomorrow's
  # vocabulary widening) to the job conclusion.
  case "$CANARY_STATUS" in
    pass|stale|query_error) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: CANARY_STATUS '$CANARY_STATUS' is not in the canary vocabulary (pass|stale|query_error)" >&2
      exit 1
      ;;
  esac
  # The run-wide count leg keeps the tallies' contract (issue #1220,
  # the same non-negative-integer-or-unknown guard the WEEKLY_*,
  # ALERT_FAILURE_*, EVENT_CALLER_RUN_COUNT and STRANDED_CHECK_RUN_
  # COUNT legs carry): a measured count is a non-negative integer,
  # an absent one is the literal "unknown" (the query died before
  # any count existed), and nothing else may parse as a count. The
  # workflow binds RUN_COUNT from the liveness step's run_count
  # output through a || 'unknown' fallback, so a binding that drops
  # the fallback (an empty string on a dead query) or a by-hand run
  # that passes a count with units ("42 runs") lands here instead of
  # in the record as a count-looking value.
  if [ "$RUN_COUNT" != "unknown" ]; then
    case "$RUN_COUNT" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: RUN_COUNT must be a non-negative integer or 'unknown', got '$RUN_COUNT'" >&2
        exit 1
        ;;
    esac
  fi
  # The run-wide status/count coherence (issue #1220, the same
  # broken-hand-off class every per-window status/count pair check
  # rejects): a measured status pins what the count leg may say,
  # because the liveness step writes both on the exit path its
  # measurement selected - a pass window has a non-zero count (the
  # canary-run-count mode prints the server-computed total and the
  # step's -gt 0 guard just passed), a stale window has exactly 0
  # (the same guard just failed; the workflow writes run_count=0
  # ahead of the alarm branch's exit 1, the #1172 write-ahead), and
  # a query_error window has the literal unknown (the mode's fatal
  # exit killed the step under bash -e before any write, so the
  # binding's fallback arm delivered unknown). The pair the wired
  # workflow produces on every path is already coherent; what the
  # guard refuses is a future wiring edit or a by-hand run that
  # crosses the legs - a stale window recorded with a healthy count
  # is the record reading a detected state as a measured one, and a
  # pass window recorded with unknown is the record reading an
  # unmeasured window as the healthy one.
  if [ "$CANARY_STATUS" = "pass" ] && [ "$RUN_COUNT" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a pass CANARY_STATUS with RUN_COUNT '0' would emit an incoherent record (pass requires a non-zero run_count)" >&2
    exit 1
  fi
  if [ "$CANARY_STATUS" = "pass" ] && [ "$RUN_COUNT" = "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a pass CANARY_STATUS with RUN_COUNT 'unknown' would emit an incoherent record (pass is a measured window; its count cannot be unknown)" >&2
    exit 1
  fi
  if [ "$CANARY_STATUS" = "stale" ] && [ "$RUN_COUNT" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a stale CANARY_STATUS with RUN_COUNT '$RUN_COUNT' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$CANARY_STATUS" = "query_error" ] && [ "$RUN_COUNT" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error CANARY_STATUS with RUN_COUNT '$RUN_COUNT' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The three other detector windows' legs (#978), each defaulting to
  # the literal "unknown" — never a clean-looking value — when its
  # env is not bound, so an absent measurement cannot read as a
  # measured clean window (the absent-measurement polarity the
  # console #25737 stuck legs landed). The tallies keep :str so
  # "unknown" never parses as a number, matching run_count above.
  patrol_liveness="${PATROL_LIVENESS:-unknown}"
  # The patrol-liveness arm's action leg (the #1019 family's
  # patrol-liveness member): the record must say what the arm DID,
  # not only what it measured. The absent binding is the literal
  # "unknown" - never "none" - the same polarity the stuck arm's
  # action leg carries: a dropped binding must surface as unknown,
  # not read as a measured did-nothing.
  patrol_liveness_action="${PATROL_LIVENESS_ACTION:-unknown}"
  weekly_fresh="${WEEKLY_FRESH:-unknown}"
  weekly_stale="${WEEKLY_STALE:-unknown}"
  weekly_error="${WEEKLY_ERROR:-unknown}"
  # The alert-health window's legs (the #1019 family's alert-health
  # member): the #1063 health step already writes its status, counts
  # and action to $GITHUB_OUTPUT on every exit path, but the summary
  # step binds nothing from it and this mode read no such env - so a
  # canary run that measured a failing alert workflow records no leg
  # for the one window that is the alert layer's own health. Each leg
  # defaults to the literal "unknown" - never a clean-looking value -
  # so an absent binding (today's every-run state until the workflow
  # half lands) can never read as a measured clean window.
  alert_failure_status="${ALERT_FAILURE_STATUS:-unknown}"
  alert_failure_count="${ALERT_FAILURE_COUNT:-unknown}"
  alert_failure_startup_count="${ALERT_FAILURE_STARTUP_COUNT:-unknown}"
  # The alert-health arm's action leg: the record must say what the
  # arm DID, not only what it measured. The absent binding is the
  # literal "unknown" - never "none" - the same polarity every
  # action leg carries.
  alert_failure_action="${ALERT_FAILURE_ACTION:-unknown}"
  stuck_status="${STUCK_STATUS:-unknown}"
  stuck_run_count="${STUCK_RUN_COUNT:-unknown}"
  # The stuck arm's action leg (the console #25766 class): the record
  # must say what the arm DID, not only what it measured. The absent
  # binding is the literal "unknown" - never "none" - the same
  # polarity the measurement legs carry: a dropped binding must
  # surface as unknown, not read as a measured did-nothing.
  stuck_action="${STUCK_ACTION:-unknown}"
  # The event-caller window's legs (the #1019 family's event-caller
  # member): the event-caller-failure-count mode of
  # scripts/startup_failure_patrol.sh (issue #1108's class, seven
  # workflows after the #1132 widening) is invoked by
  # alert-canary.yml's event-caller step, which writes these
  # outputs (issue #1110's wiring) - the legs landed record-side
  # first, exactly the order the stuck and alert-health legs took,
  # so the binding the workflow half supplied was already held to
  # the vocabulary and coherence guards below. Each leg defaults to
  # the literal "unknown" - never a clean-looking value - so an
  # absent binding (a dropped step output, a renamed leg) can never
  # read as a measured clean window.
  event_caller_status="${EVENT_CALLER_STATUS:-unknown}"
  event_caller_run_count="${EVENT_CALLER_RUN_COUNT:-unknown}"
  # The event-caller arm's action leg: the record must say what the
  # arm DID, not only what it measured. The absent binding is the
  # literal "unknown" - never "none" - the same polarity every
  # action leg carries.
  event_caller_action="${EVENT_CALLER_ACTION:-unknown}"
  # The stranded-check window's legs (the #1019 family's
  # stranded-check member, the record half the #1147 folded finding
  # scopes): the stranded-check-count mode of
  # scripts/startup_failure_patrol.sh (issue #1158's detection half,
  # landed as PR #1160) is invoked by no workflow yet, so no step
  # writes these outputs; the legs land record-side first - exactly
  # the order the stuck, alert-health and event-caller legs took - so
  # the binding the workflow half will supply is already held to the
  # vocabulary and coherence guards below. Each leg defaults to the
  # literal "unknown" - never a clean-looking value - so an absent
  # binding (a by-hand run, a sibling port, a future workflow edit
  # that drops the binding) can never read as a measured clean window.
  stranded_check_status="${STRANDED_CHECK_STATUS:-unknown}"
  stranded_check_run_count="${STRANDED_CHECK_RUN_COUNT:-unknown}"
  # The stranded-check arm's action leg: the record must say what the
  # arm DID, not only what it measured. The absent binding is the
  # literal "unknown" - never "none" - the same polarity every action
  # leg carries.
  stranded_check_action="${STRANDED_CHECK_ACTION:-unknown}"
  # The stuck-inprogress window's legs (the #1019 family's
  # finished-jobs residue member, issue #1251's workflow half): the
  # stuck-inprogress-count mode of scripts/startup_failure_patrol.sh
  # (landed script-first, the same two-half shape the stuck-queued,
  # stranded-check and event-caller entries took) is invoked by
  # alert-canary.yml's stuck-inprogress step, which writes these
  # outputs - the legs land with the wiring, held to the vocabulary
  # and coherence guards below. Each leg defaults to the literal
  # "unknown" - never a clean-looking value - so an absent binding (a
  # dropped step output, a renamed leg) can never read as a measured
  # clean window.
  stuck_inprogress_status="${STUCK_INPROGRESS_STATUS:-unknown}"
  stuck_inprogress_run_count="${STUCK_INPROGRESS_RUN_COUNT:-unknown}"
  # The stuck-inprogress arm's action leg: the record must say what
  # the arm DID, not only what it measured. The absent binding is the
  # literal "unknown" - never "none" - the same polarity every action
  # leg carries.
  stuck_inprogress_action="${STUCK_INPROGRESS_ACTION:-unknown}"
  # The twin-push blind-spot window's legs (issue #1266's workflow
  # half, the #1019 family's twin-push member): the
  # cancelled-failure-count mode of
  # scripts/startup_failure_patrol.sh (landed script-first, the same
  # two-half shape every window family took) is invoked by
  # alert-canary.yml's cancelled-failure step, which writes these
  # outputs - the legs land with the wiring, held to the vocabulary
  # and coherence guards below. Each leg defaults to the literal
  # "unknown" - never a clean-looking value - so an absent binding (a
  # dropped step output, a renamed leg) can never read as a measured
  # clean window.
  cancelled_failure_status="${CANCELLED_FAILURE_STATUS:-unknown}"
  cancelled_failure_run_count="${CANCELLED_FAILURE_RUN_COUNT:-unknown}"
  # The twin-push blind-spot arm's action leg: the record must say
  # what the arm DID, not only what it measured. The absent binding is
  # the literal "unknown" - never "none" - the same polarity every
  # action leg carries.
  cancelled_failure_action="${CANCELLED_FAILURE_ACTION:-unknown}"
  # The push-dispatch window's legs (issue #1294's workflow half, the
  # #1019 family's push-dispatch member): the
  # push-dispatch-failure-count mode of
  # scripts/startup_failure_patrol.sh (landed script-first) counts
  # runs concluded `startup_failure` whose event is `push` or
  # `workflow_dispatch` - the arms no other detector scopes to - and
  # is invoked by alert-canary.yml's push-dispatch step, which writes
  # these outputs. The legs land with the wiring, held to the
  # vocabulary and coherence guards below. Each leg defaults to the
  # literal "unknown" - never a clean-looking value - so an absent
  # binding (a dropped step output, a renamed leg) can never read as
  # a measured clean window.
  push_dispatch_status="${PUSH_DISPATCH_STATUS:-unknown}"
  push_dispatch_run_count="${PUSH_DISPATCH_RUN_COUNT:-unknown}"
  # The push-dispatch arm's action leg: the record must say what the
  # arm DID, not only what it measured. The absent binding is the
  # literal "unknown" - never "none" - the same polarity every action
  # leg carries.
  push_dispatch_action="${PUSH_DISPATCH_ACTION:-unknown}"
  # Vocabulary guards, each mirroring the CANARY_STATUS guard below:
  # an out-of-vocabulary value is a caller bug, and the record must
  # not silently carry it as though it were measured. The guard fires
  # BEFORE the record is emitted so a bad binding cannot produce a
  # plausible-looking line (the require-style fail-fast contract).
  case "$patrol_liveness" in
    success|failure|skipped|cancelled|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: PATROL_LIVENESS '$patrol_liveness' is not in the step-outcome vocabulary (success|failure|skipped|cancelled) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The patrol-liveness action leg's own vocabulary guard, the same
  # fail-fast contract the stuck and run-wide action legs carry: a
  # typo'd binding exits 1 without printing a record that reads as a
  # run that happened. The membership test derives from
  # PATROL_LIVENESS_ACTION_VOCABULARY itself (issue #1192), so the
  # constant is the guard's source, not just its message text.
  if ! in_action_vocabulary "$patrol_liveness_action" "$PATROL_LIVENESS_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: PATROL_LIVENESS_ACTION must be one of ${PATROL_LIVENESS_ACTION_VOCABULARY} (got '${patrol_liveness_action}')" >&2
      exit 1
  fi
  # The patrol-liveness status/action pair coherence (the same
  # broken-hand-off class the stuck pair checks reject): a measured
  # patrol_liveness pins what the arm's action leg may say, because
  # the workflow will write the action on the exit path its
  # measurement selected - a success outcome only reaches the arm
  # that filed nothing (the step's exit-0 path, so none), a failure
  # outcome always reaches a filing arm (never none: the arm that
  # measured a dead patrol and did nothing about it is the
  # invisible-action shape this leg exists to prevent), and an
  # unknown outcome never reached a filing branch (the step died
  # before any branch ran, so only unknown can describe it). An
  # unknown action keeps every status (the unbound-measurement case
  # the fallback arm delivers), the same one-sided rule the stuck
  # pair checks carry. The skipped/cancelled outcomes keep any
  # action: the step's `if:` gate decided them before any branch ran
  # (a skipped step filed nothing and wrote no action, so its honest
  # leg reads unknown through the absent binding; a cancelled step
  # is the same unmeasured state), which the one-sided rule already
  # covers without pinning a pair no workflow path can produce.
  if [ "$patrol_liveness" = "success" ]; then
    case "$patrol_liveness_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a success PATROL_LIVENESS requires PATROL_LIVENESS_ACTION none (got '${patrol_liveness_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$patrol_liveness" = "failure" ]; then
    case "$patrol_liveness_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a failure PATROL_LIVENESS requires a filing PATROL_LIVENESS_ACTION, not none (got '${patrol_liveness_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$patrol_liveness" = "unknown" ] && [ "$patrol_liveness_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: an unknown PATROL_LIVENESS requires the PATROL_LIVENESS_ACTION literal unknown (got '${patrol_liveness_action}')" >&2
    exit 1
  fi
  for tally_var in WEEKLY_FRESH WEEKLY_STALE WEEKLY_ERROR; do
    tally_value="${!tally_var:-unknown}"
    if [ "$tally_value" != "unknown" ]; then
      case "$tally_value" in
        ''|*[!0-9]*)
          echo "workflow_failure_notify.sh: canary-summary: $tally_var must be a non-negative integer or 'unknown', got '$tally_value'" >&2
          exit 1
          ;;
      esac
    fi
  done
  # The alert-health counts keep the weekly tallies' contract: a
  # measured count is a non-negative integer, an absent one is the
  # literal "unknown", and nothing else may parse as a count (a
  # non-integer binding is a caller bug, refused before any record
  # is emitted).
  for alert_count_var in ALERT_FAILURE_COUNT ALERT_FAILURE_STARTUP_COUNT; do
    alert_count_value="${!alert_count_var:-unknown}"
    if [ "$alert_count_value" != "unknown" ]; then
      case "$alert_count_value" in
        ''|*[!0-9]*)
          echo "workflow_failure_notify.sh: canary-summary: $alert_count_var must be a non-negative integer or 'unknown', got '$alert_count_value'" >&2
          exit 1
          ;;
      esac
    fi
  done
  case "$alert_failure_status" in
    clean|failing|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS '$alert_failure_status' is not in the alert-health vocabulary (clean|failing|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The alert-health action leg's own vocabulary guard, the same
  # fail-fast contract every action leg carries: a typo'd binding
  # exits 1 without printing a record that reads as a run that
  # happened. The membership test derives from
  # ALERT_FAILURE_ACTION_VOCABULARY itself (issue #1192), so the
  # constant is the guard's source, not just its message text.
  if ! in_action_vocabulary "$alert_failure_action" "$ALERT_FAILURE_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_ACTION must be one of ${ALERT_FAILURE_ACTION_VOCABULARY} (got '${alert_failure_action}')" >&2
      exit 1
  fi
  # The alert-health status/count coherence, the same broken-hand-off
  # class the stuck pair checks reject: a measured clean window has
  # both counts at zero, and a measured failing window has at least
  # one non-zero, because the health step derives its status from the
  # same two counts. A query_error status carries the literal
  # "unknown" counts (the query died before any count existed).
  if [ "$alert_failure_status" = "clean" ]; then
    if [ "$alert_failure_count" != "0" ] || [ "$alert_failure_startup_count" != "0" ]; then
      echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'clean' with ALERT_FAILURE_COUNT '$alert_failure_count'/ALERT_FAILURE_STARTUP_COUNT '$alert_failure_startup_count' (expected 0/0) would emit an incoherent record" >&2
      exit 1
    fi
  fi
  if [ "$alert_failure_status" = "failing" ] && [ "$alert_failure_count" = "0" ] && [ "$alert_failure_startup_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'failing' with both counts '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$alert_failure_status" = "query_error" ]; then
    if [ "$alert_failure_count" != "unknown" ] || [ "$alert_failure_startup_count" != "unknown" ]; then
      echo "workflow_failure_notify.sh: canary-summary: ALERT_FAILURE_STATUS 'query_error' with counts '$alert_failure_count'/'$alert_failure_startup_count' (expected unknown/unknown) would emit an incoherent record" >&2
      exit 1
    fi
  fi
  # The alert-health status/action pair coherence (the same
  # broken-hand-off class the stuck pair checks reject): a measured
  # alert_failure_status pins what the arm's action leg may say,
  # because the health step writes the action on the exit path its
  # measurement selected - a clean window only reaches the arm that
  # filed nothing (none), a failing window always reaches a filing
  # arm (never none: the arm that measured a failing alert workflow
  # and did nothing about it is the invisible-action shape this leg
  # exists to prevent), and a query_error status never reached a
  # filing branch (the arm died before acting, so only unknown can
  # describe it). An unknown status keeps any action (the
  # unbound-measurement case), the same one-sided rule every pair
  # check carries.
  if [ "$alert_failure_status" = "clean" ]; then
    case "$alert_failure_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean ALERT_FAILURE_STATUS requires ALERT_FAILURE_ACTION none (got '${alert_failure_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$alert_failure_status" = "failing" ]; then
    case "$alert_failure_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a failing ALERT_FAILURE_STATUS requires a filing ALERT_FAILURE_ACTION, not none (got '${alert_failure_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$alert_failure_status" = "query_error" ] && [ "$alert_failure_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error ALERT_FAILURE_STATUS requires the ALERT_FAILURE_ACTION literal unknown (got '${alert_failure_action}')" >&2
    exit 1
  fi
  case "$stuck_status" in
    clean|stuck|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS '$stuck_status' is not in the stuck vocabulary (clean|stuck|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The stuck action leg's own vocabulary guard, the same fail-fast
  # contract: a typo'd binding exits 1 without printing a record that
  # reads as a run that happened. The membership test derives from
  # STUCK_ACTION_VOCABULARY itself (issue #1192), so the constant is
  # the guard's source, not just its message text.
  if ! in_action_vocabulary "$stuck_action" "$STUCK_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: STUCK_ACTION must be one of ${STUCK_ACTION_VOCABULARY} (got '${stuck_action}')" >&2
      exit 1
  fi
  if [ "$stuck_status" = "clean" ] && [ "$stuck_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS 'clean' with STUCK_RUN_COUNT '$stuck_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$stuck_status" = "stuck" ] && [ "$stuck_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STUCK_STATUS 'stuck' with STUCK_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # the status/count cross-checks above reject): a measured
  # stuck_status pins what the arm's action leg may say, because the
  # workflow writes stuck_action on the exit path its measurement
  # selected - a clean window only reaches the arm that filed nothing
  # (none), a stuck window always reaches a filing arm (never none:
  # the arm that measured a stuck window and did nothing about it is
  # the invisible-action shape this leg exists to prevent), and a
  # query_error status never reached a filing branch (the arm died
  # before acting, so only unknown can describe it). An unknown
  # status keeps any action (the unbound-measurement case the
  # fallback arms deliver), the same one-sided rule the count checks
  # carry.
  if [ "$stuck_status" = "clean" ]; then
    case "$stuck_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean STUCK_STATUS requires STUCK_ACTION none (got '${stuck_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stuck_status" = "stuck" ]; then
    case "$stuck_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a stuck STUCK_STATUS requires a filing STUCK_ACTION, not none (got '${stuck_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stuck_status" = "query_error" ] && [ "$stuck_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error STUCK_STATUS requires the STUCK_ACTION literal unknown (got '${stuck_action}')" >&2
    exit 1
  fi
  # The event-caller window's guards, the same fail-fast contract the
  # stuck legs carry: the legs read the step the workflow half
  # (alert-canary.yml's event-caller step, issue #1110's wiring)
  # writes, so a binding that half supplies must already be held to
  # the vocabulary and the status/count and
  # status/action coherence the stuck pair established - a typo'd or
  # incoherent binding exits 1 without printing a record that reads
  # as a run that happened.
  case "$event_caller_status" in
    clean|detected|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_STATUS '$event_caller_status' is not in the event-caller vocabulary (clean|detected|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The event-caller action leg's own vocabulary guard. The
  # membership test derives from EVENT_CALLER_ACTION_VOCABULARY
  # itself (issue #1192), so the constant is the guard's source,
  # not just its message text.
  if ! in_action_vocabulary "$event_caller_action" "$EVENT_CALLER_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_ACTION must be one of ${EVENT_CALLER_ACTION_VOCABULARY} (got '${event_caller_action}')" >&2
      exit 1
  fi
  # The count keeps the tallies' contract: a measured count is a
  # non-negative integer, an absent one is the literal "unknown", and
  # nothing else may parse as a count.
  if [ "$event_caller_run_count" != "unknown" ]; then
    case "$event_caller_run_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_RUN_COUNT must be a non-negative integer or 'unknown', got '$event_caller_run_count'" >&2
        exit 1
        ;;
    esac
  fi
  # The status/count coherence, the same broken-hand-off class the
  # stuck pair checks reject: a measured clean window has the count
  # at zero, and a measured detected window has a non-zero count,
  # because the step derives its status from the same count. A
  # query_error status carries the literal "unknown" count (the
  # query died before any count existed).
  if [ "$event_caller_status" = "clean" ] && [ "$event_caller_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_STATUS 'clean' with EVENT_CALLER_RUN_COUNT '$event_caller_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$event_caller_status" = "detected" ] && [ "$event_caller_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_STATUS 'detected' with EVENT_CALLER_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$event_caller_status" = "query_error" ] && [ "$event_caller_run_count" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: EVENT_CALLER_STATUS 'query_error' with EVENT_CALLER_RUN_COUNT '$event_caller_run_count' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # every pair check above rejects): a measured event_caller_status
  # pins what the arm's action leg may say, because the workflow
  # half will write event_caller_action on the exit path its
  # measurement selected - a clean window only reaches the arm that
  # filed nothing (none), a detected window always reaches a filing
  # arm (never none: the arm that measured a detected window and did
  # nothing about it is the invisible-action shape this leg exists
  # to prevent), and a query_error status never reached a filing
  # branch (the arm died before acting, so only unknown can describe
  # it). An unknown status keeps any action (the
  # unbound-measurement case), the same one-sided rule every pair
  # check carries.
  if [ "$event_caller_status" = "clean" ]; then
    case "$event_caller_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean EVENT_CALLER_STATUS requires EVENT_CALLER_ACTION none (got '${event_caller_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$event_caller_status" = "detected" ]; then
    case "$event_caller_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a detected EVENT_CALLER_STATUS requires a filing EVENT_CALLER_ACTION, not none (got '${event_caller_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$event_caller_status" = "query_error" ] && [ "$event_caller_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error EVENT_CALLER_STATUS requires the EVENT_CALLER_ACTION literal unknown (got '${event_caller_action}')" >&2
    exit 1
  fi
  # The stranded-check window's guards, the same fail-fast contract the
  # event-caller legs carry: the legs read the step the workflow half
  # (alert-canary.yml's future stranded-check step) will write, so a
  # binding that half supplies must already be held to the vocabulary
  # and the status/count and status/action coherence the stuck pair
  # established - a typo'd or incoherent binding exits 1 without
  # printing a record that reads as a run that happened.
  case "$stranded_check_status" in
    clean|stranded|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_STATUS '$stranded_check_status' is not in the stranded-check vocabulary (clean|stranded|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The stranded-check action leg's own vocabulary guard. The
  # membership test derives from STRANDED_CHECK_ACTION_VOCABULARY
  # itself (issue #1192), so the constant is the guard's source,
  # not just its message text.
  if ! in_action_vocabulary "$stranded_check_action" "$STRANDED_CHECK_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_ACTION must be one of ${STRANDED_CHECK_ACTION_VOCABULARY} (got '${stranded_check_action}')" >&2
      exit 1
  fi
  # The count keeps the tallies' contract: a measured count is a
  # non-negative integer, an absent one is the literal "unknown", and
  # nothing else may parse as a count.
  if [ "$stranded_check_run_count" != "unknown" ]; then
    case "$stranded_check_run_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_RUN_COUNT must be a non-negative integer or 'unknown', got '$stranded_check_run_count'" >&2
        exit 1
        ;;
    esac
  fi
  # The status/count coherence, the same broken-hand-off class the
  # stuck pair checks reject: a measured clean window has the count
  # at zero, and a measured stranded window has a non-zero count,
  # because the step derives its status from the same count. A
  # query_error status carries the literal "unknown" count (the
  # query died before any count existed).
  if [ "$stranded_check_status" = "clean" ] && [ "$stranded_check_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_STATUS 'clean' with STRANDED_CHECK_RUN_COUNT '$stranded_check_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$stranded_check_status" = "stranded" ] && [ "$stranded_check_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_STATUS 'stranded' with STRANDED_CHECK_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$stranded_check_status" = "query_error" ] && [ "$stranded_check_run_count" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STRANDED_CHECK_STATUS 'query_error' with STRANDED_CHECK_RUN_COUNT '$stranded_check_run_count' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # every pair check above rejects): a measured stranded_check_status
  # pins what the arm's action leg may say, because the workflow
  # half will write stranded_check_action on the exit path its
  # measurement selected - a clean window only reaches the arm that
  # filed nothing (none), a stranded window always reaches a filing
  # arm (never none: the arm that measured a stranded window and did
  # nothing about it is the invisible-action shape this leg exists
  # to prevent), and a query_error status never reached a filing
  # branch (the arm died before acting, so only unknown can describe
  # it). An unknown status keeps any action (the
  # unbound-measurement case), the same one-sided rule every pair
  # check carries.
  if [ "$stranded_check_status" = "clean" ]; then
    case "$stranded_check_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean STRANDED_CHECK_STATUS requires STRANDED_CHECK_ACTION none (got '${stranded_check_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stranded_check_status" = "stranded" ]; then
    case "$stranded_check_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a stranded STRANDED_CHECK_STATUS requires a filing STRANDED_CHECK_ACTION, not none (got '${stranded_check_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stranded_check_status" = "query_error" ] && [ "$stranded_check_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error STRANDED_CHECK_STATUS requires the STRANDED_CHECK_ACTION literal unknown (got '${stranded_check_action}')" >&2
    exit 1
  fi
  # The stuck-inprogress window's guards, the same fail-fast contract
  # the stranded-check legs carry: the legs read the step the workflow
  # half (alert-canary.yml's stuck-inprogress step, issue #1251's
  # wiring half) writes, so a binding that half supplies must already
  # be held to the vocabulary and the status/count and
  # status/action coherence the stuck pair established - a typo'd or
  # incoherent binding exits 1 without printing a record that reads
  # as a run that happened.
  case "$stuck_inprogress_status" in
    clean|stuck|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_STATUS '$stuck_inprogress_status' is not in the stuck-inprogress vocabulary (clean|stuck|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The stuck-inprogress action leg's own vocabulary guard. The
  # membership test derives from STUCK_INPROGRESS_ACTION_VOCABULARY
  # itself (issue #1192), so the constant is the guard's source,
  # not just its message text.
  if ! in_action_vocabulary "$stuck_inprogress_action" "$STUCK_INPROGRESS_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_ACTION must be one of ${STUCK_INPROGRESS_ACTION_VOCABULARY} (got '${stuck_inprogress_action}')" >&2
      exit 1
  fi
  # The count keeps the tallies' contract: a measured count is a
  # non-negative integer, an absent one is the literal "unknown", and
  # nothing else may parse as a count.
  if [ "$stuck_inprogress_run_count" != "unknown" ]; then
    case "$stuck_inprogress_run_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_RUN_COUNT must be a non-negative integer or 'unknown', got '$stuck_inprogress_run_count'" >&2
        exit 1
        ;;
    esac
  fi
  # The status/count coherence, the same broken-hand-off class the
  # stuck pair checks reject: a measured clean window has the count
  # at zero, and a measured stuck window has a non-zero count,
  # because the step derives its status from the same count. A
  # query_error status carries the literal "unknown" count (the
  # query died before any count existed).
  if [ "$stuck_inprogress_status" = "clean" ] && [ "$stuck_inprogress_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_STATUS 'clean' with STUCK_INPROGRESS_RUN_COUNT '$stuck_inprogress_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$stuck_inprogress_status" = "stuck" ] && [ "$stuck_inprogress_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_STATUS 'stuck' with STUCK_INPROGRESS_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$stuck_inprogress_status" = "query_error" ] && [ "$stuck_inprogress_run_count" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: STUCK_INPROGRESS_STATUS 'query_error' with STUCK_INPROGRESS_RUN_COUNT '$stuck_inprogress_run_count' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # every pair check above rejects): a measured stuck_inprogress_status
  # pins what the arm's action leg may say, because the workflow
  # writes stuck_inprogress_action on the exit path its measurement
  # selected - a clean window only reaches the arm that filed nothing
  # (none), a stuck window always reaches a filing arm (never none:
  # the arm that measured a stuck window and did nothing about it is
  # the invisible-action shape this leg exists to prevent), and a
  # query_error status never reached a filing branch (the arm died
  # before acting, so only unknown can describe it). An unknown
  # status keeps any action (the unbound-measurement case), the same
  # one-sided rule every pair check carries.
  if [ "$stuck_inprogress_status" = "clean" ]; then
    case "$stuck_inprogress_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean STUCK_INPROGRESS_STATUS requires STUCK_INPROGRESS_ACTION none (got '${stuck_inprogress_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stuck_inprogress_status" = "stuck" ]; then
    case "$stuck_inprogress_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a stuck STUCK_INPROGRESS_STATUS requires a filing STUCK_INPROGRESS_ACTION, not none (got '${stuck_inprogress_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$stuck_inprogress_status" = "query_error" ] && [ "$stuck_inprogress_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error STUCK_INPROGRESS_STATUS requires the STUCK_INPROGRESS_ACTION literal unknown (got '${stuck_inprogress_action}')" >&2
    exit 1
  fi
  # The twin-push blind-spot window's guards, the same fail-fast
  # contract the stuck-inprogress legs carry: the legs read the step
  # the workflow half (alert-canary.yml's cancelled-failure step,
  # issue #1266's wiring half) writes, so a binding that half
  # supplies must already be held to the vocabulary and the
  # status/count and status/action coherence the stuck pair
  # established - a typo'd or incoherent binding exits 1 without
  # printing a record that reads as a run that happened. The status
  # vocabulary mirrors the mode's own detected-state reading:
  # "clean" (count zero), "detected" (the alarm state, a non-zero
  # count of cancelled main runs hiding a failing job), and
  # "query_error" (the dead query the summary step re-surfaces).
  case "$cancelled_failure_status" in
    clean|detected|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_STATUS '$cancelled_failure_status' is not in the cancelled-failure vocabulary (clean|detected|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The cancelled-failure action leg's own vocabulary guard. The
  # membership test derives from CANCELLED_FAILURE_ACTION_VOCABULARY
  # itself (issue #1192), so the constant is the guard's source,
  # not just its message text.
  if ! in_action_vocabulary "$cancelled_failure_action" "$CANCELLED_FAILURE_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_ACTION must be one of ${CANCELLED_FAILURE_ACTION_VOCABULARY} (got '${cancelled_failure_action}')" >&2
      exit 1
  fi
  # The count keeps the tallies' contract: a measured count is a
  # non-negative integer, an absent one is the literal "unknown", and
  # nothing else may parse as a count.
  if [ "$cancelled_failure_run_count" != "unknown" ]; then
    case "$cancelled_failure_run_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_RUN_COUNT must be a non-negative integer or 'unknown', got '$cancelled_failure_run_count'" >&2
        exit 1
        ;;
    esac
  fi
  # The status/count coherence, the same broken-hand-off class the
  # stuck pair checks reject: a measured clean window has the count
  # at zero, and a measured detected window has a non-zero count,
  # because the step derives its status from the same count. A
  # query_error status carries the literal "unknown" count (the
  # query died before any count existed).
  if [ "$cancelled_failure_status" = "clean" ] && [ "$cancelled_failure_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_STATUS 'clean' with CANCELLED_FAILURE_RUN_COUNT '$cancelled_failure_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$cancelled_failure_status" = "detected" ] && [ "$cancelled_failure_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_STATUS 'detected' with CANCELLED_FAILURE_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$cancelled_failure_status" = "query_error" ] && [ "$cancelled_failure_run_count" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: CANCELLED_FAILURE_STATUS 'query_error' with CANCELLED_FAILURE_RUN_COUNT '$cancelled_failure_run_count' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # every pair check above rejects): a measured cancelled_failure_status
  # pins what the arm's action leg may say, because the workflow
  # writes cancelled_failure_action on the exit path its measurement
  # selected - a clean window only reaches the arm that filed nothing
  # (none), a detected window always reaches a filing arm (never
  # none: the arm that measured a detected window and did nothing
  # about it is the invisible-action shape this leg exists to
  # prevent), and a query_error status never reached a filing branch
  # (the arm died before acting, so only unknown can describe it).
  # An unknown status keeps any action (the unbound-measurement
  # case), the same one-sided rule every pair check carries.
  if [ "$cancelled_failure_status" = "clean" ]; then
    case "$cancelled_failure_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean CANCELLED_FAILURE_STATUS requires CANCELLED_FAILURE_ACTION none (got '${cancelled_failure_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$cancelled_failure_status" = "detected" ]; then
    case "$cancelled_failure_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a detected CANCELLED_FAILURE_STATUS requires a filing CANCELLED_FAILURE_ACTION, not none (got '${cancelled_failure_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$cancelled_failure_status" = "query_error" ] && [ "$cancelled_failure_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error CANCELLED_FAILURE_STATUS requires the CANCELLED_FAILURE_ACTION literal unknown (got '${cancelled_failure_action}')" >&2
    exit 1
  fi
  # The push-dispatch window's guards, the same fail-fast contract
  # the cancelled-failure legs carry: the legs read the step the
  # workflow half (alert-canary.yml's push-dispatch step, issue
  # #1294's wiring half) writes, so a binding that half supplies must
  # already be held to the vocabulary and the status/count and
  # status/action coherence the stuck pair established - a typo'd or
  # incoherent binding exits 1 without printing a record that reads
  # as a run that happened. The status vocabulary mirrors the mode's
  # own detected-state reading: "clean" (count zero), "detected"
  # (the alarm state, a non-zero count of push/dispatch runs that
  # never started), and "query_error" (the dead query the summary
  # step re-surfaces).
  case "$push_dispatch_status" in
    clean|detected|query_error|unknown) ;;
    *)
      echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_STATUS '$push_dispatch_status' is not in the push-dispatch vocabulary (clean|detected|query_error) or 'unknown'" >&2
      exit 1
      ;;
  esac
  # The push-dispatch action leg's own vocabulary guard. The
  # membership test derives from PUSH_DISPATCH_ACTION_VOCABULARY
  # itself (issue #1192), so the constant is the guard's source,
  # not just its message text.
  if ! in_action_vocabulary "$push_dispatch_action" "$PUSH_DISPATCH_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_ACTION must be one of ${PUSH_DISPATCH_ACTION_VOCABULARY} (got '${push_dispatch_action}')" >&2
      exit 1
  fi
  # The count keeps the tallies' contract: a measured count is a
  # non-negative integer, an absent one is the literal "unknown", and
  # nothing else may parse as a count.
  if [ "$push_dispatch_run_count" != "unknown" ]; then
    case "$push_dispatch_run_count" in
      ''|*[!0-9]*)
        echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_RUN_COUNT must be a non-negative integer or 'unknown', got '$push_dispatch_run_count'" >&2
        exit 1
        ;;
    esac
  fi
  # The status/count coherence, the same broken-hand-off class the
  # stuck pair checks reject: a measured clean window has the count
  # at zero, and a measured detected window has a non-zero count,
  # because the step derives its status from the same count. A
  # query_error status carries the literal "unknown" count (the
  # query died before any count existed).
  if [ "$push_dispatch_status" = "clean" ] && [ "$push_dispatch_run_count" != "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_STATUS 'clean' with PUSH_DISPATCH_RUN_COUNT '$push_dispatch_run_count' (expected 0) would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$push_dispatch_status" = "detected" ] && [ "$push_dispatch_run_count" = "0" ]; then
    echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_STATUS 'detected' with PUSH_DISPATCH_RUN_COUNT '0' would emit an incoherent record" >&2
    exit 1
  fi
  if [ "$push_dispatch_status" = "query_error" ] && [ "$push_dispatch_run_count" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: PUSH_DISPATCH_STATUS 'query_error' with PUSH_DISPATCH_RUN_COUNT '$push_dispatch_run_count' (expected unknown) would emit an incoherent record" >&2
    exit 1
  fi
  # The status/action pair coherence (the same broken-hand-off class
  # every pair check above rejects): a measured push_dispatch_status
  # pins what the arm's action leg may say, because the workflow
  # writes push_dispatch_action on the exit path its measurement
  # selected - a clean window only reaches the arm that filed nothing
  # (none), a detected window always reaches a filing arm (never
  # none: the arm that measured a detected window and did nothing
  # about it is the invisible-action shape this leg exists to
  # prevent), and a query_error status never reached a filing branch
  # (the arm died before acting, so only unknown can describe it).
  # An unknown status keeps any action (the unbound-measurement
  # case), the same one-sided rule every pair check carries.
  if [ "$push_dispatch_status" = "clean" ]; then
    case "$push_dispatch_action" in
      unknown|none) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a clean PUSH_DISPATCH_STATUS requires PUSH_DISPATCH_ACTION none (got '${push_dispatch_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$push_dispatch_status" = "detected" ]; then
    case "$push_dispatch_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a detected PUSH_DISPATCH_STATUS requires a filing PUSH_DISPATCH_ACTION, not none (got '${push_dispatch_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$push_dispatch_status" = "query_error" ] && [ "$push_dispatch_action" != "unknown" ]; then
    echo "workflow_failure_notify.sh: canary-summary: a query_error PUSH_DISPATCH_STATUS requires the PUSH_DISPATCH_ACTION literal unknown (got '${push_dispatch_action}')" >&2
    exit 1
  fi
  # The run-wide action leg's own vocabulary guard (issue #1028, the
  # #1019 remainder): the same fail-fast contract the stuck_action
  # guard carries - a typo'd binding exits 1 without printing a
  # record that reads as a run that happened. The membership test
  # derives from CANARY_ACTION_VOCABULARY itself (issue #1192), so
  # the constant is the guard's source, not just its message text.
  # The leg has one member more than the stuck vocabulary:
  # "skipped", the alarm-steps-skipped-after-query-error state the
  # mode's contract has documented since #839.
  canary_action="${CANARY_ACTION:-unknown}"
  if ! in_action_vocabulary "$canary_action" "$CANARY_ACTION_VOCABULARY"; then
      echo "workflow_failure_notify.sh: canary-summary: CANARY_ACTION must be one of ${CANARY_ACTION_VOCABULARY} (got '${canary_action}')" >&2
      exit 1
  fi
  # The run-wide status/action pair coherence (the same broken-hand-off
  # class the stuck pair checks above reject): a measured CANARY_STATUS
  # pins what the run-wide action leg may say, because the workflow
  # will write the action on the exit path its alert-liveness window
  # selected - a pass window only reaches the arm that filed nothing
  # (none, or skipped when a dead query skipped the alarm branches), a
  # stale window always reaches a filing arm (never none: a canary
  # that measured a dead alert workflow and did nothing about it is
  # the invisible-action shape), and a query_error status never
  # reached a filing branch. An unknown action keeps every status
  # (today's every-run state: the workflow binds no CANARY_ACTION
  # yet, and the absent binding is not a measured did-nothing), the
  # same one-sided rule the stuck pair checks carry - so the guard is
  # safe to land ahead of the workflow half that will bind the env.
  if [ "$CANARY_STATUS" = "pass" ]; then
    case "$canary_action" in
      unknown|none|skipped) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a pass CANARY_STATUS requires CANARY_ACTION none or skipped (got '${canary_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$CANARY_STATUS" = "stale" ]; then
    case "$canary_action" in
      unknown|issue|comment) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a stale CANARY_STATUS requires a filing CANARY_ACTION, not none (got '${canary_action}')" >&2
        exit 1
        ;;
    esac
  fi
  if [ "$CANARY_STATUS" = "query_error" ]; then
    case "$canary_action" in
      unknown|none|skipped) ;;
      *)
        echo "workflow_failure_notify.sh: canary-summary: a query_error CANARY_STATUS requires CANARY_ACTION none, skipped or unknown (got '${canary_action}')" >&2
        exit 1
        ;;
    esac
  fi
  # run_count keeps its caller-given form: 0 for a stale window, N for
  # a healthy one, or the literal "unknown" after a failed query.
  # Forcing every value through :str keeps "unknown" from being read
  # as a clean zero by anything parsing the record numerically, and
  # keeps a numeric count textual so 0-vs-unknown stays
  # distinguishable in the fixed key order below — the same rule
  # patrol-summary's RUN_COUNT carries (startup_failure_patrol.sh).
  emit_ci_summary CANARY_SUMMARY \
    status:str="${CANARY_STATUS}" \
    run_count:str="${RUN_COUNT}" \
    patrol_liveness:str="${patrol_liveness}" \
    patrol_liveness_action:str="${patrol_liveness_action}" \
    weekly_fresh:str="${weekly_fresh}" \
    weekly_stale:str="${weekly_stale}" \
    weekly_error:str="${weekly_error}" \
    alert_failure_status:str="${alert_failure_status}" \
    alert_failure_count:str="${alert_failure_count}" \
    alert_failure_startup_count:str="${alert_failure_startup_count}" \
    alert_failure_action:str="${alert_failure_action}" \
    stuck_status:str="${stuck_status}" \
    stuck_run_count:str="${stuck_run_count}" \
    stuck_action:str="${stuck_action}" \
    event_caller_status:str="${event_caller_status}" \
    event_caller_run_count:str="${event_caller_run_count}" \
    event_caller_action:str="${event_caller_action}" \
    stranded_check_status:str="${stranded_check_status}" \
    stranded_check_run_count:str="${stranded_check_run_count}" \
    stranded_check_action:str="${stranded_check_action}" \
    stuck_inprogress_status:str="${stuck_inprogress_status}" \
    stuck_inprogress_run_count:str="${stuck_inprogress_run_count}" \
    stuck_inprogress_action:str="${stuck_inprogress_action}" \
    cancelled_failure_status:str="${cancelled_failure_status}" \
    cancelled_failure_run_count:str="${cancelled_failure_run_count}" \
    cancelled_failure_action:str="${cancelled_failure_action}" \
    push_dispatch_status:str="${push_dispatch_status}" \
    push_dispatch_run_count:str="${push_dispatch_run_count}" \
    push_dispatch_action:str="${push_dispatch_action}" \
    window_hours="${WINDOW_HOURS:-24}" \
    action:str="${CANARY_ACTION:-unknown}"
  # A query_error (or an unexpected status value) must not read as a
  # passing canary: the record is emitted first (so the failure is
  # still grep-able), then the exit status carries it to the job
  # conclusion for an if: always() step. The same rule extends to the
  # new legs' dead-query arms (#978): a weekly dead query
  # (WEEKLY_ERROR non-zero) or a stuck query_error reds the record's
  # step even though their own steps already red, because an
  # if: always() summary step must not wash a sibling step's red out.
  # A DETECTED state (a stale weekly verdict, a stuck count) stays an
  # info-level incident marker that exits 0 — the alarm belongs to
  # the step that filed it, the same polarity a detected burst and
  # the canary's own "stale" carry.
  exit_code=0
  if [ "$CANARY_STATUS" != "pass" ] && [ "$CANARY_STATUS" != "stale" ]; then
    exit_code=1
  fi
  if [ "$weekly_error" != "unknown" ] && [ "$weekly_error" != "0" ]; then
    exit_code=1
  fi
  if [ "$alert_failure_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$stuck_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$event_caller_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$stranded_check_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$stuck_inprogress_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$cancelled_failure_status" = "query_error" ]; then
    exit_code=1
  fi
  if [ "$push_dispatch_status" = "query_error" ]; then
    exit_code=1
  fi
  exit "$exit_code"
