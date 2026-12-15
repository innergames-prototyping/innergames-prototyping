/** The durations of `missing-numbers` as the screen shows them: one group per category. */
import type { MissingNumbersResult } from '../../api/types';
import { formatSeconds } from '../../format/format';

export type DurationRow = MissingNumbersResult['rows'][number];

/** One category of the duration table: what the designer times and gives a fast and slow time for. */
export type DurationGroup = {
  /** The kit's category, the key of `categories` in `timings`. */
  category: string;
  label: string;
  /** The rows of the table in the category, in words. */
  rows: string;
  fast: string;
  typical: string;
  slow: string;
  source: 'assumed' | 'inferred';
  /** Setup and packing up are not play time. */
  isInPlay: boolean;
  /** The kit reads `timings` only for its own categories, so only those take the designer's times. */
  canTime: boolean;
};

/** The categories of `analysis-pipeline/system/00b_output_contract.md` §7.1, in words. */
const CATEGORY_LABELS = new Map<string, string>([
  ['setup', 'Setup'],
  ['teardown', 'Packing up'],
  ['turn_admin', 'Start or pass a turn'],
  ['move', 'Move'],
  ['draw_card', 'Draw a card'],
  ['resolve_card', 'Read and carry out a card'],
  ['decide', 'Decide'],
  ['random_device', 'Roll or flip'],
  ['token_handling', 'Handle tokens'],
  ['board_change', 'Change the board'],
  ['round_end', 'End a round'],
  ['scoring', 'Scoring'],
  ['other', 'Other'],
]);

const CLOCK = /^(\d+):([0-5]\d)$/;

/** The rows grouped by category, in the order the table has them. */
export function groupDurations(rows: DurationRow[]): DurationGroup[] {
  const byCategory = new Map<string, DurationRow[]>();
  for (const row of rows) {
    byCategory.set(row.category, [...(byCategory.get(row.category) ?? []), row]);
  }
  return [...byCategory].map(([category, members]) => ({
    category,
    label: CATEGORY_LABELS.get(category) ?? inWords(category),
    rows: members.map(describeRow).join(' · '),
    fast: spread(members.map((row) => row.low_s)),
    typical: spread(members.map((row) => row.typical_s)),
    slow: spread(members.map((row) => row.high_s)),
    source: members.some((row) => row.value_source === 'inferred') ? 'inferred' : 'assumed',
    isInPlay: members.some((row) => row.in_play),
    canTime: CATEGORY_LABELS.has(category),
  }));
}

/** Seconds from `m:ss`, or null. A bare number is refused: minutes or seconds is not known. */
export function readClock(text: string): number | null {
  const match = CLOCK.exec(text.trim());
  if (match === null) return null;
  const [, minutes = '0', seconds = '0'] = match;
  return Number(minutes) * 60 + Number(seconds);
}

function describeRow(row: DurationRow): string {
  const parts = [inWords(row.id)];
  if (!row.in_play) parts.push('once per game');
  if (row.per !== 'event') parts.push(`per ${row.per}`);
  return parts.join(', ');
}

/** One time when the rows agree, else the lowest to the highest. */
function spread(seconds: number[]): string {
  const low = Math.min(...seconds);
  const high = Math.max(...seconds);
  return low === high ? formatSeconds(low) : `${formatSeconds(low)}–${formatSeconds(high)}`;
}

/** `market_talk` as `Market talk`. */
function inWords(name: string): string {
  const words = name.replaceAll('_', ' ').trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}
