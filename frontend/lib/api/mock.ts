/*
  Mock data. Placeholders only.

  Every number is null on purpose. Null means "not known yet", which is what
  the backend itself returns for an unfinished run, and it is what the
  wireframe renders as "XX min" and "XX%". No real InnerGames material is in
  this file. KansenKeren and Sociality are sample names from the wireframe.
*/

import type { Headline, HeadlineResult, SavedGame } from "./types";

export const MOCK_GAMES: SavedGame[] = [
  {
    id: "kansenkeren",
    name: "KansenKeren",
    hasReview: true,
    typicalPlayMin: null,
    insideOneLessonShare: null,
  },
  {
    id: "sociality",
    name: "Sociality",
    hasReview: false,
    typicalPlayMin: null,
    insideOneLessonShare: null,
  },
];

const PLAYER_COUNTS = [2, 3, 4];

const emptyPlayMinutes = () => ({
  p10: null,
  median: null,
  p90: null,
  mean: null,
});

function mockHeadline(name: string): Headline {
  return {
    schema: "",
    game: name,
    rulebook_file: "",
    player_counts: PLAYER_COUNTS,
    targets: {
      basis: "play",
      tolerance_pct: null,
      min_by_player_count: {},
    },
    headline_clock: "typical",
    engine_version_final: "",
    games_executed: null,
    duration_table: [],
    timings: {
      timings_file: null,
      categories_provided: [],
      categories_inferred: [],
      categories_assumed: [],
      scale_factors: { low: null, typical: null, high: null },
      assumed_share_of_play_time: null,
      sessions: [],
    },
    playtime: PLAYER_COUNTS.map((count) => ({
      player_count: count,
      engine_version: "",
      n_games: null,
      play_min: {
        typical: emptyPlayMinutes(),
        sampled: emptyPlayMinutes(),
        low_median: null,
        high_median: null,
      },
      session_min_typical_median: null,
      round_min_typical_mean: null,
      turn_min_typical_mean: null,
      rounds_played_median: null,
      turns_played_median: null,
      p_play_exceeds_target: { typical: null, sampled: null },
      p_play_within_tolerance: { typical: null, sampled: null },
      p_play_below_tolerance: { typical: null, sampled: null },
      verdict: "",
    })),
    outcome: PLAYER_COUNTS.map((count) => ({
      player_count: count,
      engine_version: "",
      mode: "competitive",
      n_games: null,
      team_success_share: { share: null, ci95: [null, null] },
      score_per_player_mean: null,
      winning_score_median: null,
      tie_share: null,
      players_with_zero_score_per_game_mean: null,
      players_reaching_zero_lives_per_game_mean: null,
      win_share_by_seat: [],
      win_share_by_role: [],
    })),
    d7_audit: {
      engine_before: "",
      engine_after: "",
      gaps_found: null,
      gaps_fixed: null,
      gaps_unfixed: null,
      rerun_play_min_typical_median: { before: null, after: null },
    },
    designer_questions: [],
  };
}

/*
  A run started from the import screen gets an id like "mock-run-1736...",
  which is not a game name and must never be shown as one. There is no real
  run behind it, so the review comes back under the first sample name. At
  step 12 the backend sends the game name with the review and this falls
  away.
*/
export function mockHeadlineResult(runId: string): HeadlineResult | null {
  if (!runExists(runId)) return null;
  const game = MOCK_GAMES.find((entry) => entry.id === runId) ?? MOCK_GAMES[0];
  return {
    schema_version: 1,
    run_id: runId,
    headline: mockHeadline(game.name),
  };
}

/*
  A mock run that moves.

  The Processing screen cannot be built against a status that never changes,
  so this one advances with the clock: extraction for the first few seconds,
  then analysis, then done. It is a stand in for a run that really takes
  minutes, squeezed into seconds so the screen can be seen working.

  The start time is remembered per run id in a Map, which lives as long as the
  module does. That is good enough for a mock and disappears at step 12.
*/

import type { RunState, RunStatus } from "./types";

const EXTRACTION_MS = 4000;
const ANALYSIS_MS = 9000;

const startedAt = new Map<string, number>();

/** Every run id this app mints while it is running. See runExists. */
export const MOCK_RUN_PREFIX = "mock-run-";

/*
  Which run ids exist at all.

  Until step 10 every id was a real run: ask for any string and the mock
  handed back a review. That made one state impossible to reach and so
  impossible to build, the state where somebody follows an old link or
  mistypes an address. A backend answers that with a 404, so the mock
  answers it with null and the screens turn null into a page.

  Two kinds of id exist: the sample games, which are always there, and the
  ids mockStartRun creates while the app is open.
*/
function runExists(runId: string): boolean {
  if (MOCK_GAMES.some((game) => game.id === runId)) return true;
  if (startedAt.has(runId)) return true;

  /*
    One wrinkle that only exists while the data is mock.

    startRun is called in the browser, so the Map above is filled in the
    browser. The server rendering /runs/<id> has its own copy of this
    module, where that Map is empty, and it would answer "no such run" for
    a run the app had just started itself.

    So an id this app minted counts as real on both sides. A real backend
    makes the question go away: both sides ask the same server, and this
    prefix goes with the rest of the mock at step 12.
  */
  return runId.startsWith(MOCK_RUN_PREFIX);
}

export function mockStartRun(runId: string, fileNames: string[]): RunStatus {
  startedAt.set(runId, Date.now());
  /* The id has just been registered, so this can never be null. */
  return mockRunStatus(runId, fileNames) as RunStatus;
}

export function mockRunStatus(runId: string, fileNames: string[] = []): RunStatus | null {
  if (!runExists(runId)) return null;

  /*
    A sample game is a run that happened before this app was opened, so it
    is finished and it has no clock to run. Its times are empty rather than
    made up: the mock does not know when it ran, and "XX" is what the
    wireframe shows for a time it does not know.

    Figma's own note on the saved games list says both rows open the same
    review screen, including the one whose line reads "Not run yet". So
    both sample ids are finished runs here, and hasReview only decides what
    the list says about them.
  */
  if (MOCK_GAMES.some((game) => game.id === runId)) {
    return {
      id: runId,
      state: "done",
      files: [],
      started: "",
      finished: null,
      activity: "",
      phase: "analysis",
      results: ["analysis/out/headline.json"],
      checkpoint: null,
      error: "",
    };
  }

  const started = startedAt.get(runId) ?? Date.now();
  startedAt.set(runId, started);

  const elapsed = Date.now() - started;
  const state: RunState = elapsed >= ANALYSIS_MS ? "done" : "running";
  const phase = elapsed >= EXTRACTION_MS ? "analysis" : "extraction";

  return {
    id: runId,
    state,
    files: fileNames,
    started: new Date(started).toISOString(),
    finished: state === "done" ? new Date(started + ANALYSIS_MS).toISOString() : null,
    activity: state === "done" ? "" : phase === "analysis" ? "Preparing the run" : "Reading the files",
    phase,
    results: state === "done" ? ["analysis/out/headline.json"] : [],
    checkpoint: null,
    error: "",
  };
}

export function mockCancelRun(runId: string): RunStatus | null {
  const status = mockRunStatus(runId);
  if (!status) return null;
  startedAt.delete(runId);
  return { ...status, state: "cancelled", finished: new Date().toISOString() };
}
