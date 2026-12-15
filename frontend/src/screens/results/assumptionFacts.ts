/**
 * The one mapping from `headline.json` to the Assumptions tab: what the estimate rests on, the
 * durations and where each came from, the games the designer timed, and the rule readings.
 */
import type { Headline } from '../../api/types';
import { formatCount, formatMinutes } from '../../format/format';
import { formatPlayers, formatTolerance } from './playTimeWords';

/** Where a value came from, in the designer's words. Null: a source the screen does not know. */
export type Source = 'Provided' | 'Inferred' | 'Assumed' | 'From the rules' | null;

export type DurationRow = {
  action: string;
  fastSeconds: number | null;
  typicalSeconds: number | null;
  slowSeconds: number | null;
  source: Source;
};

export type RuleReading = { id: string; topic: string; reading: string; source: Source };

export type TimedGame = {
  playerCount: number | null;
  timedMinutes: number | null;
  simulatedMinutes: number | null;
};

export type AssumptionFacts = {
  /** The lines of "What this estimate rests on". */
  restsOn: string[];
  durations: DurationRow[];
  /** Only when the headline says the whole play time rests on assumed durations. */
  isEveryDurationAssumed: boolean;
  timedGames: TimedGame[];
  readings: RuleReading[];
};

const VALUE_SOURCES: Record<string, Source> = {
  provided: 'Provided',
  inferred: 'Inferred',
  assumed: 'Assumed',
};

/** The analysis tags a reading [C] checked, [L] inferred or [G] guessed: a guess is assumed. */
const READING_TAGS: Record<string, Source> = {
  C: 'From the rules',
  L: 'Inferred',
  G: 'Assumed',
};

const NOT_KNOWN = 'not known';

export function assumptionFacts(headline: Headline): AssumptionFacts {
  const { timings } = headline;
  return {
    restsOn: restsOn(headline),
    durations: headline.duration_table.map((row) => ({
      action: actionName(row.event_type),
      fastSeconds: row.low_s,
      typicalSeconds: row.typical_s,
      slowSeconds: row.high_s,
      source: VALUE_SOURCES[row.value_source] ?? null,
    })),
    isEveryDurationAssumed: timings.assumed_share_of_play_time === 1,
    timedGames: timings.sessions.map((session) => ({
      playerCount: session.player_count,
      timedMinutes: session.observed_play_min,
      simulatedMinutes: session.simulated_median_play_min,
    })),
    readings: headline.interpretations.map(({ id, topic, reading, tag }) => ({
      id,
      topic,
      reading,
      source: READING_TAGS[tag] ?? null,
    })),
  };
}

function restsOn(headline: Headline): string[] {
  const { targets, timings } = headline;
  const tested = headline.interpretations.filter((reading) => reading.tested_arm_ids.length > 0);
  const tolerance =
    targets.tolerance_pct === null
      ? 'within the target; the tolerance is not known'
      : `within ${formatTolerance(targets.tolerance_pct)} of the target`;
  const games = headline.games_executed;
  return [
    `Players: ${headline.player_counts.length === 0 ? NOT_KNOWN : joinWords(headline.player_counts.map(String))}`,
    `Target per game: ${targetWords(headline)}`,
    `Goal: ${tolerance}`,
    `Timing source: ${timingSource(timings)}`,
    ...scaleLine(timings.scale_factors),
    `Games simulated: ${games === null ? NOT_KNOWN : formatCount(games)}`,
    `Rules questions tested: ${formatCount(tested.length)}`,
  ];
}

/** `30, 45 and 60 min`; per player count when one of them is unknown. */
function targetWords({ player_counts: counts, targets }: Headline): string {
  if (counts.length === 0) return NOT_KNOWN;
  const minutes = counts.map((count) => targets.min_by_player_count[String(count)] ?? null);
  if (minutes.every((value) => value !== null)) {
    return `${joinWords(minutes.map((value) => String(Math.round(value))))} min`;
  }
  return counts
    .map((count, index) => {
      const target = minutes[index] ?? null;
      return `${target === null ? NOT_KNOWN : formatMinutes(target)} at ${formatPlayers(count)}`;
    })
    .join(', ');
}

function timingSource(timings: Headline['timings']): string {
  const provided = timings.categories_provided.length;
  const inferred = timings.categories_inferred.length;
  const assumed = timings.categories_assumed.length;
  if (provided + inferred + assumed === 0) return NOT_KNOWN;
  if (provided + inferred === 0) return 'assumed, not measured';
  const parts = [
    provided > 0 ? `your timings for ${kinds(provided)}` : null,
    inferred > 0 ? `inferred for ${provided > 0 ? String(inferred) : kinds(inferred)}` : null,
    assumed > 0 ? `assumed for ${String(assumed)}` : null,
  ];
  return parts.filter((part) => part !== null).join(', ');
}

function kinds(count: number): string {
  return `${String(count)} ${count === 1 ? 'kind' : 'kinds'} of action`;
}

/** Scale factors other than 1 stretch the assumed durations to the designer's timings. */
function scaleLine(factors: Headline['timings']['scale_factors']): string[] {
  const { low, typical, high } = factors;
  if (low === 1 && typical === 1 && high === 1) return [];
  const factor = (value: number) => `×${String(value)}`;
  return [
    `Assumed durations scaled to your timings: fast ${factor(low)}, typical ${factor(typical)}, slow ${factor(high)}`,
  ];
}

/** `game_set_up` as `Game set up`. */
function actionName(eventType: string): string {
  const words = eventType.replaceAll('_', ' ').trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** `2, 3 and 4` */
function joinWords(words: string[]): string {
  if (words.length <= 1) return words.join('');
  return `${words.slice(0, -1).join(', ')} and ${words.at(-1) ?? ''}`;
}
