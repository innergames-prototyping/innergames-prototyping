/**
 * What the three result cards show, from `headline.json`. The cards are placeholders that will be
 * revisited with the simulation's output, so the whole mapping stays in this one file.
 */
import type { Headline, Playtime } from '../api/types';
import { formatCount, formatMinutes, formatPercent } from '../format/format';

/** One card. A `value` of null is unknown: the card shows a dash, never 0. */
export type ResultCardContent = { label: string; value: string | null; sub: string };

/** The band a game's median must fall in to be on target, in minutes. */
type TargetBand = { target: number; low: number; high: number; tolerancePct: number };

const VERDICTS: Record<string, string> = { short: 'Short', on_target: 'On target', long: 'Long' };

/** Why a card that compares with the target has no value, when the rules give no target. */
const NO_TARGET = 'no target: the rules give no playing time';

/** The cards for one player count: typical playtime, ends in time, verdict. */
export function headlineCards(headline: Headline, playerCount: number): ResultCardContent[] {
  const row = headline.playtime.find((playtime) => playtime.player_count === playerCount);
  const target = headline.targets.min_by_player_count[String(playerCount)] ?? null;
  const band = targetBand(target, headline.targets.tolerance_pct);
  return [typicalPlaytime(row), endsInTime(row, target), verdict(row, target, band)];
}

function typicalPlaytime(row: Playtime | undefined): ResultCardContent {
  const minutes = row?.play_min.typical;
  const median = minutes?.median;
  const games = row?.n_games;
  const middle =
    games === null || games === undefined
      ? 'middle simulated game'
      : `middle game of ${formatCount(games)}`;
  const range = spread(minutes?.p10, minutes?.p90);
  return {
    label: 'Typical playtime',
    value: median === null || median === undefined ? null : formatMinutes(median),
    sub: range === null ? `${middle}, play time only` : `${middle}, play time only. ${range}`,
  };
}

/** The 10th to 90th percentile as a sentence, or null when an end is missing. */
function spread(p10: number | null | undefined, p90: number | null | undefined): string | null {
  if (p10 === null || p10 === undefined || p90 === null || p90 === undefined) return null;
  return `8 in 10 take ${formatCount(Math.round(p10))}–${formatMinutes(p90)}.`;
}

/** The share of games that do not run over the target: 1 − `p_play_exceeds_target`. */
function endsInTime(row: Playtime | undefined, target: number | null): ResultCardContent {
  if (target === null) return { label: 'Ends in time', value: null, sub: NO_TARGET };
  const exceeds = row?.p_play_exceeds_target.typical;
  const within = formatMinutes(target);
  return {
    label: 'Ends in time',
    value: exceeds === null || exceeds === undefined ? null : formatPercent(1 - exceeds),
    sub: `of games end within ${within}`,
  };
}

function verdict(
  row: Playtime | undefined,
  target: number | null,
  band: TargetBand | null,
): ResultCardContent {
  if (target === null) return { label: 'Verdict', value: null, sub: NO_TARGET };
  const name = row?.verdict;
  if (row !== undefined && name === null && band === null) {
    return { label: 'Verdict', value: null, sub: 'no tolerance: the rules give none' };
  }
  const value = name === undefined || name === null ? undefined : VERDICTS[name];
  if (name === undefined || name === null || value === undefined) {
    return { label: 'Verdict', value: null, sub: 'not in the result' };
  }
  return { label: 'Verdict', value, sub: verdictEdge(name, band) };
}

/** The edge of the target band the verdict is measured against. */
function verdictEdge(name: string, band: TargetBand | null): string {
  if (name === 'short') {
    return band
      ? `below ${formatMinutes(band.low)}, the low end of the target`
      : 'below the target';
  }
  if (name === 'long') {
    return band
      ? `above ${formatMinutes(band.high)}, the high end of the target`
      : 'above the target';
  }
  if (!band) return 'within the target';
  const low = formatCount(Math.round(band.low));
  return `within ${low}–${formatMinutes(band.high)}, the target ±${String(band.tolerancePct)}%`;
}

function targetBand(target: number | null, tolerancePct: number | null): TargetBand | null {
  if (target === null || tolerancePct === null) return null;
  const tolerance = tolerancePct / 100;
  return { target, low: target * (1 - tolerance), high: target * (1 + tolerance), tolerancePct };
}
