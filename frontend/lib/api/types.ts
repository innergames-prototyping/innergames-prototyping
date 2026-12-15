/*
  Types for the backend's run API.

  These mirror the Pydantic models on branch `staging`:
    backend/app/extraction/run_models.py   (RunStatus, RunEvent, RunState)
    backend/app/extraction/headline_file.py (Headline and the models under it)

  They are hand-written for now so the screens can be built against the real
  shape while the backend is not running. At step 12 they are REPLACED by types
  generated from the backend's /openapi.json, as ADR 0010 requires. Do not add
  invented fields here.

  Nearly every number in the backend model is `float | None`. Null means the
  value is not known, which is exactly what the wireframe shows as "XX".

  STEP 9 UPDATE. These types were hand written from the Pydantic models.
  They have now been checked against the SHAPE of two real headline.json
  files that a teammate produced, read with a script that prints key paths
  and value types and never prints a value. No content from those files is
  in this repository. What the check found:

    confirmed  every field the screens already use, including that the
               targets map is keyed by player count as a string, and that
               a seat and a role win share really do carry a "fair" number
    added      the fields below that the real files have and these types
               did not. They are not invented: they were read off the file
               shape. Most are not on a screen yet.
    open       the real file has a top level "schema" string and no run id.
               Our HeadlineResult wrapper, with schema_version and run_id,
               is the API envelope we assumed around the file. Whether the
               endpoint returns the file or a wrapper still needs
               confirming with the group.
*/

/** A 95 percent confidence interval, low and high. Either end may be null. */
export type Ci95 = [number | null, number | null];

export type RunState =
  | "running"
  | "waiting"
  | "done"
  | "failed"
  | "cancelled"
  | "interrupted";

export type Checkpoint = "A" | "B";

export type RunPhase = "extraction" | "analysis";

/** backend: RunStatus. Only the fields the Version 5 screens need. */
export interface RunStatus {
  id: string;
  state: RunState;
  files: string[];
  started: string;
  finished: string | null;
  activity: string;
  phase: RunPhase;
  results: string[];
  checkpoint: Checkpoint | null;
  error: string;
}

/** backend: RunEvent. */
export interface RunEvent {
  index: number;
  at: string;
  kind: string;
  text: string;
}

/** backend: Percentiles and PlayMinutes. */
export interface PlayMinutes {
  p10: number | null;
  median: number | null;
  p90: number | null;
  mean: number | null;
}

/** backend: PlayMinutesByClock. */
export interface PlayMinutesByClock {
  typical: PlayMinutes;
  sampled: PlayMinutes;
  low_median: number | null;
  high_median: number | null;
}

/** backend: ClockShares. A share is 0 to 1, not a percentage. */
export interface ClockShares {
  typical: number | null;
  sampled: number | null;
}

/** backend: Playtime. One entry per player count. */
export interface Playtime {
  player_count: number | null;
  engine_version: string;
  n_games: number | null;
  play_min: PlayMinutesByClock;
  session_min_typical_median: number | null;
  round_min_typical_mean: number | null;
  turn_min_typical_mean: number | null;
  rounds_played_median: number | null;
  turns_played_median: number | null;
  p_play_exceeds_target: ClockShares;
  p_play_within_tolerance: ClockShares;
  p_play_below_tolerance: ClockShares;
  verdict: "short" | "on_target" | "long" | string;
}

/** backend: Share. */
export interface Share {
  share: number | null;
  ci95: Ci95;
}

/** backend: SeatWinShare and RoleWinShare. */
export interface SeatWinShare {
  seat: number;
  share: number | null;
  ci95: Ci95;
  fair: number | null;
}

export interface RoleWinShare {
  role: string;
  share: number | null;
  ci95: Ci95;
  fair: number | null;
}

/** backend: Outcome. One entry per player count. */
export interface Outcome {
  player_count: number | null;
  engine_version: string;
  mode: "competitive" | "cooperative" | "no_winner" | string;
  n_games: number | null;
  team_success_share: Share;
  score_per_player_mean: number | null;
  winning_score_median: number | null;
  tie_share: number | null;
  players_with_zero_score_per_game_mean: number | null;
  players_reaching_zero_lives_per_game_mean: number | null;
  win_share_by_seat: SeatWinShare[];
  win_share_by_role: RoleWinShare[];
}

/** backend: Targets. */
export interface Targets {
  basis: string;
  tolerance_pct: number | null;
  min_by_player_count: Record<string, number>;
}

/** backend: HeadlineTimings, reduced to what the Assumptions view shows. */
export interface HeadlineTimings {
  timings_file: string | null;
  categories_provided: string[];
  categories_inferred: string[];
  categories_assumed: string[];
  scale_factors: { low: number | null; typical: number | null; high: number | null };
  assumed_share_of_play_time: number | null;
  /* Empty in both real files seen, so the element shape is not known yet. */
  sessions: unknown[];
}

/** backend: DesignerQuestion. */
export interface DesignerQuestion {
  rank: number;
  question: string;
  measured_difference: string;
  source_arm_ids: string[];
}

/**
 * backend: one row of the duration table that feeds the playtime model.
 * Read from the real file shape in step 9. Not on a screen yet.
 */
export interface DurationRow {
  event_type: string;
  category: string;
  low_s: number | null;
  typical_s: number | null;
  high_s: number | null;
  value_source: string;
  tag: string;
}

/**
 * backend: the self audit the engine runs on itself.
 *
 * This is the closest thing in the real file to the "Checks passed, XX of
 * XX" row on the results details view, which step 8 could find no source
 * for: gaps_fixed out of gaps_found. Whether that is what the designer
 * meant needs confirming with the group before it goes on a screen.
 */
export interface HeadlineAudit {
  engine_before: string;
  engine_after: string;
  gaps_found: number | null;
  gaps_fixed: number | null;
  gaps_unfixed: number | null;
  rerun_play_min_typical_median: { before: number | null; after: number | null };
}

/** backend: Headline, reduced to what the Version 5 Results screen shows. */
export interface Headline {
  /* The file's own schema name. Not the same thing as HeadlineResult.schema_version. */
  schema: string;
  game: string;
  rulebook_file: string;
  player_counts: number[];
  targets: Targets;
  headline_clock: string;
  engine_version_final: string;
  games_executed: number | null;
  duration_table: DurationRow[];
  timings: HeadlineTimings;
  playtime: Playtime[];
  outcome: Outcome[];
  d7_audit: HeadlineAudit;
  designer_questions: DesignerQuestion[];
}

/*
  Four more top level keys exist in the real file and are deliberately NOT
  modelled here: focus_items, interpretations, d8_arms and untested. Their
  shape is known, none of them is on a Version 5 screen, and a type nothing
  reads is a type nothing keeps correct. They go in when a screen needs
  them, or when step 12 generates these types from the backend's own
  openapi.json, whichever comes first.
*/

/** backend: HeadlineResult, the body of GET /api/v1/runs/{id}/headline. */
export interface HeadlineResult {
  schema_version: 1;
  run_id: string;
  headline: Headline;
}

/*
  A view type, not a backend type.

  The Version 5 "Saved games" screen shows a game with a name, a one line
  summary and a status chip. The backend has no "games" endpoint, only a list
  of runs. How a run becomes a saved game still needs confirming with the team,
  so this type stays on our side of the boundary.
*/
export interface SavedGame {
  id: string;
  name: string;
  hasReview: boolean;
  typicalPlayMin: number | null;
  insideOneLessonShare: number | null;
}

/*
  A view type, not a backend type.

  One file the designer has chosen but not sent yet. It lives in the browser
  until Start the review is pressed, so it never comes from the backend.
*/
export interface ChosenFile {
  id: string;
  name: string;
  /*
    Null when the size is not known. A file the designer has just picked
    always has one, but RunStatus.files from the backend is a list of names
    with no sizes attached, so a file that comes back from a run has none.
    Null renders as the wireframe's "XX KB".
  */
  sizeBytes: number | null;
}

/*
  A view type, not a backend type.

  What the Processing screen draws: "Step 2 of 3, preparing the run" and a
  bar. The backend reports no step number and no percentage, so both are
  worked out from the run's state and phase in progress.ts. Read the warning
  there before trusting `fraction`.
*/
export interface RunProgress {
  stepIndex: number;
  stepCount: number;
  /** The step named the way the side panel lists it: "Prepare the run". */
  stepLabel: string;
  /** The same step named as what is happening now: "preparing the run". */
  activity: string;
  /** 0 to 1, or null when there is nothing honest to show. */
  fraction: number | null;
  state: RunState;
  canViewResults: boolean;
  /** Set when the run ended badly, so the screen can say what happened. */
  problem: string | null;
}

/** Which clock a number was measured on. The backend's headline_clock. */
export type Clock = "typical" | "sampled";
