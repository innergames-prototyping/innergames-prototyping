import type { Headline, Playtime } from '../../api/types';

/**
 * The play time of one player count, in minutes, as the chart and the Playtime tab show it.
 * `null` is unknown.
 */
export type PlayTimeRow = {
  playerCount: number;
  /** The 10th percentile: 1 in 10 games is shorter. */
  shortEnd: number | null;
  /** The median: the middle game. */
  middle: number | null;
  /** The 90th percentile: 1 in 10 games is longer. */
  longEnd: number | null;
  target: number | null;
  /** The target ± the tolerance. */
  band: { low: number; high: number } | null;
  /** The share of games that end within the target. */
  endsInTime: number | null;
  /** The minutes that setting up adds to the play time: `session_min` minus `play_min`. */
  setupMinutes: number | null;
};

export type PlayTimeFigures = {
  rows: PlayTimeRow[];
  /** The tolerance around the target, in percent. */
  tolerancePct: number | null;
};

/**
 * The one place that reads the play time out of `headline.json`: the typical clock per player
 * count, against the target of that count. A player count without results gets a row of unknowns.
 */
export function playTimeFigures(headline: Headline): PlayTimeFigures {
  const { tolerance_pct: tolerancePct, min_by_player_count: targets } = headline.targets;
  const rows = headline.player_counts.map((playerCount) => {
    const target = targets[String(playerCount)] ?? null;
    const playtime = headline.playtime.find((row) => row.player_count === playerCount);
    return {
      playerCount,
      ...playMinutes(playtime),
      target,
      band: bandAround(target, tolerancePct),
    };
  });
  return { rows, tolerancePct };
}

function playMinutes(playtime: Playtime | undefined) {
  if (playtime === undefined) {
    return { shortEnd: null, middle: null, longEnd: null, endsInTime: null, setupMinutes: null };
  }
  const { p10, median, p90 } = playtime.play_min.typical;
  const exceeds = playtime.p_play_exceeds_target.typical;
  const session = playtime.session_min_typical_median;
  return {
    shortEnd: p10,
    middle: median,
    longEnd: p90,
    endsInTime: exceeds === null ? null : 1 - exceeds,
    setupMinutes: session === null || median === null ? null : session - median,
  };
}

function bandAround(target: number | null, tolerancePct: number | null) {
  if (target === null || tolerancePct === null) return null;
  const margin = (target * tolerancePct) / 100;
  return { low: target - margin, high: target + margin };
}
