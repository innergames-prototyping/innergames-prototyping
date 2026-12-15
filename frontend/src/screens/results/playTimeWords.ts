import { formatMinutes } from '../../format/format';
import type { PlayTimeRow } from './playTimeRows';

/** `26–30 min`; a dash when an end is unknown. */
export function formatMinuteRange(low: number | null, high: number | null): string {
  if (low === null || high === null) return formatMinutes(null);
  return `${String(Math.round(low))}–${formatMinutes(high)}`;
}

/** `4 players`, `1 player` */
export function formatPlayers(playerCount: number): string {
  return `${String(playerCount)} ${playerCount === 1 ? 'player' : 'players'}`;
}

/** `±20%` */
export function formatTolerance(tolerancePct: number): string {
  return `±${String(tolerancePct)}%`;
}

/** The text alternative of one row of the chart: every value it draws. */
export function describePlayTime(row: PlayTimeRow, tolerancePct: number | null): string {
  const range =
    row.shortEnd === null || row.longEnd === null
      ? 'the range is unknown'
      : `8 in 10 games take ${formatMinuteRange(row.shortEnd, row.longEnd)}`;
  const middle = `the middle game ${row.middle === null ? 'unknown' : formatMinutes(row.middle)}`;
  return `${formatPlayers(row.playerCount)}: ${range}, ${middle}. ${describeTarget(row, tolerancePct)}`;
}

function describeTarget(row: PlayTimeRow, tolerancePct: number | null): string {
  if (row.target === null) return 'The target is unknown.';
  const target = `Target ${formatMinutes(row.target)}`;
  if (row.band === null || tolerancePct === null) return `${target}.`;
  const band = formatMinuteRange(row.band.low, row.band.high);
  return `${target}, ${band} with the tolerance of ${formatTolerance(tolerancePct)}.`;
}

/** What the chart shows of a row on hover and on focus. */
export function playTimeTip(row: PlayTimeRow, tolerancePct: number | null): string[] {
  const target =
    row.band === null || tolerancePct === null
      ? `Target: ${formatMinutes(row.target)}`
      : `Target ${formatTolerance(tolerancePct)}: ${formatMinuteRange(row.band.low, row.band.high)}`;
  return [
    `Middle game: ${formatMinutes(row.middle)}`,
    `8 in 10 games: ${formatMinuteRange(row.shortEnd, row.longEnd)}`,
    target,
  ];
}
