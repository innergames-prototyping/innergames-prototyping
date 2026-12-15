/**
 * What the designer fills in at checkpoint B, checked and turned into the `continue` body. The
 * timings take the kit's format: `analysis-pipeline/templates/01_timings.template.json`.
 */
import type { CheckpointBSteering } from '../../api/types';
import { formatSeconds } from '../../format/format';
import { readClock, type DurationGroup } from './durations';

export type TimesDraft = { fast: string; slow: string };
export type GameDraft = {
  players: string;
  playMinutes: string;
  setupMinutes: string;
  isFirstPlay: boolean;
};

/** The form, as typed. `times` and `answers` are by category and by interpretation id. */
export type Draft = {
  times: Record<string, TimesDraft>;
  games: GameDraft[];
  answers: Record<string, string>;
  note: string;
};

/** The words for each wrong field, by `fieldKey`. */
export type FieldErrors = Record<string, string>;

/** The body to send, or null to approve without changes; nothing is sent while `errors` has any. */
export type Checked = { errors: FieldErrors; steering: CheckpointBSteering | null };

type Field = 'fast' | 'slow' | 'players' | 'play' | 'setup';
type Session = {
  player_count: number;
  play_min: number;
  setup_min: number | null;
  first_play: boolean;
};

/** The longest sensible time for one action, in seconds: play, or setup and packing up. */
const LONGEST_ACTION_S = { inPlay: 30 * 60, outOfPlay: 180 * 60 };
const MOST_PLAYERS = 20;
const LONGEST_PLAY_MIN = 600;
const LONGEST_SETUP_MIN = 180;
const WHOLE = /^\d+$/;
const DECIMAL = /^\d+(?:\.\d+)?$/;

export const emptyDraft = (): Draft => ({ times: {}, games: [], answers: {}, note: '' });

export const emptyGame = (): GameDraft => ({
  players: '',
  playMinutes: '',
  setupMinutes: '',
  isFirstPlay: false,
});

/** The key of a field in `FieldErrors`: `fast move`, `players 0`. */
export const fieldKey = (field: Field, id: string | number) => `${field} ${String(id)}`;

/** The element id of the words for a wrong field, from its key. */
export const errorElementId = (key: string) => `checkpoint-b-${key.replaceAll(' ', '-')}`;

/** Checks the form and gives the body for `continue`. */
export function checkDraft(draft: Draft, groups: DurationGroup[]): Checked {
  const errors: FieldErrors = {};
  const categories = checkTimes(draft.times, groups, errors);
  const sessions = checkGames(draft.games, errors);
  if (Object.keys(errors).length > 0) return { errors, steering: null };

  const steering: CheckpointBSteering = {};
  if (Object.keys(categories).length > 0 || sessions.length > 0) {
    steering.timings = { schema: 'timings_v1', categories, sessions };
  }
  const answers = Object.entries(draft.answers)
    .filter(([, answer]) => answer.trim() !== '')
    .map(([id, answer]) => `${id}: ${answer.trim()}`);
  if (answers.length > 0) steering.answers = answers;
  if (draft.note.trim() !== '') steering.note = draft.note.trim();
  return { errors, steering: Object.keys(steering).length > 0 ? steering : null };
}

/** What the designer gave, a line each, for "Your input". */
export function summarize(draft: Draft, groups: DurationGroup[]): string[] {
  const times = groups.flatMap(({ category, label }) => {
    const fast = draft.times[category]?.fast.trim() ?? '';
    const slow = draft.times[category]?.slow.trim() ?? '';
    return fast !== '' && slow !== '' ? [`${label}: ${fast} to ${slow}`] : [];
  });
  const games = draft.games.filter((game) => !isEmptyGame(game)).length;
  const answers = Object.values(draft.answers).filter((answer) => answer.trim() !== '').length;
  return [
    ...times,
    ...(games > 0 ? [counted(games, 'timed game')] : []),
    ...(answers > 0 ? [counted(answers, 'answer')] : []),
    ...(draft.note.trim() === '' ? [] : ['A note']),
  ];
}

function checkTimes(
  times: Draft['times'],
  groups: DurationGroup[],
  errors: FieldErrors,
): Record<string, { min_s: number; max_s: number }> {
  const categories: Record<string, { min_s: number; max_s: number }> = {};
  for (const group of groups) {
    const { fast = '', slow = '' } = times[group.category] ?? {};
    if (!group.canTime || (fast.trim() === '' && slow.trim() === '')) continue;
    const longest = group.isInPlay ? LONGEST_ACTION_S.inPlay : LONGEST_ACTION_S.outOfPlay;
    const minS = checkTime(fast, 'fast', longest);
    const maxS = checkTime(slow, 'slow', longest);
    if (typeof minS === 'string') errors[fieldKey('fast', group.category)] = minS;
    if (typeof maxS === 'string') errors[fieldKey('slow', group.category)] = maxS;
    if (typeof minS !== 'number' || typeof maxS !== 'number') continue;
    if (maxS < minS) {
      errors[fieldKey('slow', group.category)] = 'The slow time is shorter than the fast time.';
      continue;
    }
    categories[group.category] = { min_s: minS, max_s: maxS };
  }
  return categories;
}

/** Seconds, or the words for what is wrong. */
function checkTime(text: string, which: 'fast' | 'slow', longestS: number): number | string {
  if (text.trim() === '') return `Give a ${which} time too.`;
  const seconds = readClock(text);
  if (seconds === null) return 'Write minutes and seconds, such as 0:15.';
  if (seconds === 0) return 'Give a time above 0:00.';
  if (seconds > longestS) {
    return `That is more than ${formatSeconds(longestS)} for one action. Check the minutes and seconds.`;
  }
  return seconds;
}

function checkGames(games: GameDraft[], errors: FieldErrors): Session[] {
  const sessions: Session[] = [];
  games.forEach((game, index) => {
    if (isEmptyGame(game)) return;
    const players = WHOLE.test(game.players.trim()) ? Number(game.players) : 0;
    if (players < 1 || players > MOST_PLAYERS) {
      errors[fieldKey('players', index)] = 'Give the number of players, from 1 to 20.';
    }
    const play = checkMinutes(game.playMinutes, LONGEST_PLAY_MIN, 'play time', '42');
    if (typeof play === 'string') errors[fieldKey('play', index)] = play;
    const setup =
      game.setupMinutes.trim() === ''
        ? null
        : checkMinutes(game.setupMinutes, LONGEST_SETUP_MIN, 'setup time', '10');
    if (typeof setup === 'string') errors[fieldKey('setup', index)] = setup;
    if (typeof play !== 'number' || typeof setup === 'string') return;
    sessions.push({
      player_count: players,
      play_min: play,
      setup_min: setup,
      first_play: game.isFirstPlay,
    });
  });
  return sessions;
}

function checkMinutes(
  text: string,
  longest: number,
  what: string,
  example: string,
): number | string {
  const minutes = DECIMAL.test(text.trim()) ? Number(text) : 0;
  if (minutes <= 0) return `Give the ${what} in minutes, such as ${example}.`;
  if (minutes > longest) {
    return `That is more than ${String(longest)} minutes. Give the ${what} in minutes.`;
  }
  return minutes;
}

function isEmptyGame(game: GameDraft): boolean {
  return [game.players, game.playMinutes, game.setupMinutes].every((text) => text.trim() === '');
}

function counted(count: number, thing: string): string {
  return `${String(count)} ${thing}${count === 1 ? '' : 's'}`;
}
