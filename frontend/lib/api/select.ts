/*
  Pure selectors over a Headline.

  The backend sends one big object with a row per player count. The Results
  screen shows one player count at a time, and the Saved games screen shows
  two numbers from it. Picking those out is logic, not layout, so it lives
  here where it can be read and checked on its own.

  Nothing here fetches. Nothing here formats. Turning a number into "XX min"
  is lib/format.ts, and these functions return numbers or null.
*/

import type {
  Clock,
  Headline,
  Outcome,
  Playtime,
  RoleWinShare,
  SeatWinShare,
} from "./types";

/** The clock the backend says its headline numbers were measured on. */
export function headlineClock(headline: Headline): Clock {
  return headline.headline_clock === "sampled" ? "sampled" : "typical";
}

export function playtimeFor(
  headline: Headline,
  playerCount: number,
): Playtime | null {
  return (
    headline.playtime.find((row) => row.player_count === playerCount) ?? null
  );
}

export function outcomeFor(
  headline: Headline,
  playerCount: number,
): Outcome | null {
  return (
    headline.outcome.find((row) => row.player_count === playerCount) ?? null
  );
}

/**
 * The "Typical playtime" number, in minutes.
 * The median of the play minutes on the headline's own clock. Play time
 * only, which is why the wireframe's slot says "setup excluded".
 */
export function typicalPlayMinutes(
  headline: Headline,
  playerCount: number,
): number | null {
  const row = playtimeFor(headline, playerCount);
  if (!row) return null;
  return row.play_min[headlineClock(headline)].median;
}

/**
 * The "Inside one lesson" share, from 0 to 1.
 *
 * Read as one minus the chance the play time goes over the target, because
 * "inside one lesson" is about fitting in the hour, not about landing close
 * to a number.
 *
 * This is NOT p_play_within_tolerance. That field is the chance of landing
 * inside the plus or minus tolerance band around the target, which is a
 * narrower question and would read lower. Picking the wrong one of these two
 * would put a believable but wrong percentage on the screen, so it is worth
 * confirming with the team before step 12 turns the real data on.
 */
export function insideOneLessonShare(
  headline: Headline,
  playerCount: number,
): number | null {
  const row = playtimeFor(headline, playerCount);
  if (!row) return null;
  const exceeds = row.p_play_exceeds_target[headlineClock(headline)];
  return exceeds === null ? null : 1 - exceeds;
}

/** The player counts the run covers, for the filter chips. */
export function playerCounts(headline: Headline): number[] {
  return headline.player_counts.length > 0
    ? headline.player_counts
    : headline.playtime
        .map((row) => row.player_count)
        .filter((count): count is number => count !== null);
}

/*
  ---------------------------------------------------------------------------
  Step 8. What the results screen needs.
  ---------------------------------------------------------------------------
*/

/** One row of the playtime table: the spread for one player count. */
export interface PlaytimeRow {
  playerCount: number;
  shortEnd: number | null;
  middle: number | null;
  longEnd: number | null;
  insideShare: number | null;
}

/**
 * The playtime table, one row per player count.
 *
 * Short end and long end are the 10th and 90th percentile. They are not a
 * best case and a worst case: nine sessions in ten land between them, and
 * one in ten falls outside on each side.
 */
export function playtimeRows(headline: Headline): PlaytimeRow[] {
  const clock = headlineClock(headline);

  return playerCounts(headline).map((playerCount) => {
    const row = playtimeFor(headline, playerCount);
    const minutes = row?.play_min[clock];

    return {
      playerCount,
      shortEnd: minutes?.p10 ?? null,
      middle: minutes?.median ?? null,
      longEnd: minutes?.p90 ?? null,
      insideShare: insideOneLessonShare(headline, playerCount),
    };
  });
}

/**
 * The one lesson target for a player count, in minutes.
 *
 * The backend keys this by player count as a string, because it arrives as
 * JSON and JSON object keys are always strings.
 */
export function targetMinutes(
  headline: Headline,
  playerCount: number,
): number | null {
  const value = headline.targets.min_by_player_count[String(playerCount)];
  return typeof value === "number" ? value : null;
}

/** The backend's short, on_target or long. Empty when it has not decided. */
export function verdictFor(headline: Headline, playerCount: number): string {
  return playtimeFor(headline, playerCount)?.verdict ?? "";
}

/**
 * Whether the timings behind this estimate were measured or assumed.
 *
 * The backend says so by whether a timings file was supplied at all. No file
 * means every duration in the model is an assumption, which is the single
 * most important caveat on the whole screen, so the assumptions view leads
 * with it.
 */
export function timingsWereMeasured(headline: Headline): boolean {
  return headline.timings.timings_file !== null;
}

/** How many rules questions the run left open. */
export function openQuestionCount(headline: Headline): number {
  return headline.designer_questions.length;
}

/*
  Which of the three outcome slots mean anything for this game.

  A cooperative game has no tied games and no winning score; a competitive
  one has no team result. Figma's own note on the frame says a slot that does
  not apply shows "not applicable for this game" rather than a number, which
  is the honest thing: a zero would read as a measurement.
*/
export type OutcomeSlot = "team_finished" | "tied_games" | "winning_score";

export function outcomeSlotApplies(mode: string, slot: OutcomeSlot): boolean {
  if (slot === "team_finished") return mode === "cooperative";
  return mode === "competitive";
}

/**
 * The seat furthest from its fair share, which is the one worth naming.
 *
 * Returns null when nothing has been measured, rather than picking the first
 * seat and presenting it as the interesting one.
 */
export function mostUnfairSeat(outcome: Outcome | null): SeatWinShare | null {
  return furthestFromFair(outcome?.win_share_by_seat ?? []);
}

export function mostUnfairRole(outcome: Outcome | null): RoleWinShare | null {
  return furthestFromFair(outcome?.win_share_by_role ?? []);
}

function furthestFromFair<T extends { share: number | null; fair: number | null }>(
  rows: T[],
): T | null {
  let best: T | null = null;
  let bestGap = -1;

  for (const row of rows) {
    if (row.share === null || row.fair === null) continue;
    const gap = Math.abs(row.share - row.fair);
    if (gap > bestGap) {
      bestGap = gap;
      best = row;
    }
  }

  return best;
}
