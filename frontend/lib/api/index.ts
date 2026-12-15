/*
  The service boundary.

  Every screen calls these functions and nothing else. Today they return mock
  data. At step 12 the body of each function is replaced by a fetch to the
  real backend, and no screen changes.

  The URL each one will call is in endpoints.ts, read from the backend code
  itself. Read the warning at the top of that file: three endpoints the
  backend docs list do not exist in the code, and these follow the code.

  What belongs here: getting data in and out. What does not: deciding what a
  number means (select.ts), turning a status into a bar (progress.ts), or
  turning a number into text (lib/format.ts). Keeping those apart is why
  step 12 is a small change rather than a rewrite.
*/

import {
  MOCK_GAMES,
  MOCK_RUN_PREFIX,
  mockCancelRun,
  mockHeadlineResult,
  mockRunStatus,
  mockStartRun,
} from "./mock";
import {
  liveCancelRun,
  liveGetHeadline,
  liveGetRunStatus,
  liveListSavedGames,
  liveStartRun,
} from "./live";
import { USE_MOCK_DATA } from "./mode";
import type { HeadlineResult, RunStatus, SavedGame } from "./types";

/* Mock data or the real backend. The flag lives in its own file; see mode.ts. */
export { USE_MOCK_DATA } from "./mode";

/** Enough delay that a loading state is real rather than theoretical. */
const FAKE_DELAY_MS = 150;

function later<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), FAKE_DELAY_MS));
}

/**
 * The games on the Saved games screen.
 * Real call: GET endpoints.listRuns(), then mapped from runs to games.
 * How a run becomes a saved game still needs confirming with the team.
 */
export async function listSavedGames(): Promise<SavedGame[]> {
  if (!USE_MOCK_DATA) return liveListSavedGames();
  return later(MOCK_GAMES);
}

/**
 * One game, or null when the id is not one we have.
 * Real call: the same list, or GET endpoints.runStatus(id).
 */
export async function getSavedGame(gameId: string): Promise<SavedGame | null> {
  if (!USE_MOCK_DATA) {
    const games = await liveListSavedGames();
    return games.find((game) => game.id === gameId) ?? null;
  }
  return later(MOCK_GAMES.find((game) => game.id === gameId) ?? null);
}

/**
 * The game whose review the Saved games side panel shows.
 * There is no "latest" field in the backend, so this is the first game that
 * has a review. Confirm with the team what "last review" should mean.
 */
export async function getLatestReviewedGame(): Promise<SavedGame | null> {
  if (!USE_MOCK_DATA) {
    const games = await liveListSavedGames();
    return games.find((game) => game.hasReview) ?? null;
  }
  return later(MOCK_GAMES.find((game) => game.hasReview) ?? null);
}

/**
 * The playtime review of one run, or null when there is no such run.
 *
 * Null rather than a thrown error, because "this run does not exist" is an
 * ordinary answer to an ordinary question, not a failure. A 404 from the
 * backend will map to the same null at step 12. A request that could not be
 * made at all, which is a different thing, still throws.
 *
 * Real call: GET endpoints.headline(runId).
 */
export async function getHeadline(runId: string): Promise<HeadlineResult | null> {
  if (!USE_MOCK_DATA) return liveGetHeadline(runId);
  return later(mockHeadlineResult(runId));
}

/**
 * The status of a run, polled by the Processing screen, or null when there
 * is no such run. See the note on getHeadline.
 * Real call: GET endpoints.runStatus(runId).
 */
export async function getRunStatus(runId: string): Promise<RunStatus | null> {
  if (!USE_MOCK_DATA) return liveGetRunStatus(runId);
  return later(mockRunStatus(runId));
}

/**
 * Starts a run from the chosen files.
 * Real call: POST endpoints.startRun(), multipart, one `files` part per file.
 *
 * The backend refuses anything that is not a real PDF with a 400, checked in
 * backend/app/extraction/api.py. The wireframe dropzone also names PNG, JPG
 * and plain text. That conflict is real and still needs confirming, and the
 * screens say so out loud rather than promising four formats.
 */
export async function startRun(files: File[]): Promise<RunStatus> {
  if (!USE_MOCK_DATA) return liveStartRun(files);
  const runId = `${MOCK_RUN_PREFIX}${Date.now()}`;
  return later(mockStartRun(runId, files.map((file) => file.name)));
}

/**
 * Stops a running or waiting run.
 * Real call: POST endpoints.cancelRun(runId).
 */
export async function cancelRun(runId: string): Promise<RunStatus | null> {
  if (!USE_MOCK_DATA) return liveCancelRun(runId);
  return later(mockCancelRun(runId));
}

export { ApiError } from "./http";
export { endpoints } from "./endpoints";
export { RUN_ACTIVITY, RUN_STEPS, toRunProgress } from "./progress";
export {
  headlineClock,
  insideOneLessonShare,
  mostUnfairRole,
  mostUnfairSeat,
  openQuestionCount,
  outcomeFor,
  outcomeSlotApplies,
  playerCounts,
  playtimeFor,
  playtimeRows,
  targetMinutes,
  timingsWereMeasured,
  typicalPlayMinutes,
  verdictFor,
} from "./select";
export type { OutcomeSlot, PlaytimeRow } from "./select";
export type {
  ChosenFile,
  RoleWinShare,
  SeatWinShare,
  Clock,
  Headline,
  HeadlineResult,
  Outcome,
  Playtime,
  RunProgress,
  RunState,
  RunStatus,
  SavedGame,
} from "./types";
