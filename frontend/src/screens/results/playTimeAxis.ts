import type { PlayTimeRow } from './playTimeRows';

/** Round steps in minutes. The axis takes the smallest that needs at most this many. */
const STEPS = [5, 10, 15, 30, 60, 120, 240];
const MOST_STEPS = 5;

export type PlayTimeAxis = {
  /** The minutes written under the chart, from 0 to the end of the axis. */
  ticks: number[];
  /** Where a number of minutes sits on the axis, as a CSS percentage: `16.00%`. */
  percentOf: (minutes: number) => string;
};

/** The minute axis of the play-time chart: from 0 to past every known value of the rows. */
export function playTimeAxis(rows: PlayTimeRow[]): PlayTimeAxis {
  const known = rows.flatMap((row) => [
    row.shortEnd,
    row.middle,
    row.longEnd,
    row.target,
    row.band?.high,
  ]);
  const longest = Math.max(0, ...known.filter((value) => value !== null && value !== undefined));
  const step = STEPS.find((size) => longest <= size * MOST_STEPS) ?? STEPS.at(-1) ?? 1;
  const end = Math.max(step, Math.ceil(longest / step) * step);
  const ticks = Array.from({ length: end / step + 1 }, (_, i) => i * step);
  return { ticks, percentOf: (minutes) => `${((minutes / end) * 100).toFixed(2)}%` };
}
