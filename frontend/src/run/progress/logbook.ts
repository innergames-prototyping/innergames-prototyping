/**
 * The Logbook of the reading: the lines of the activity per round, newest first. The reads of
 * the readers become one line for the designs and one for the rules blocks; the flags that were
 * settled become one line per round.
 */
import type { ActivityFeed, Design, Flag, LogEntry, Region, Round } from '../../api/types';

export type LogLine =
  | { type: 'entry'; at: string; entry: LogEntry }
  /** Every design, with how many of them were read. */
  | { type: 'designs'; at: string; designs: Design[]; readCount: number }
  /** The rules blocks read so far. */
  | { type: 'regions'; at: string; regions: Region[] }
  | { type: 'flags'; at: string; flags: Flag[] }
  /** The person stopped the run. */
  | { type: 'stopped'; at: string };

export type RoundChapter = { round: Round; lines: LogLine[] };

/** The headings of the five rounds, as the designs write them. */
const HEADINGS = [
  'Looking through your files',
  'Cutting out the pieces',
  'Reading every piece',
  'Double-checking',
  'Writing it down',
];

export function roundHeading(round: Round): string {
  return HEADINGS[round.number - 1] ?? round.doing;
}

/**
 * The rounds that have begun or have lines, newest first, each with its lines newest first.
 * `stoppedAt` adds the line of a person who stopped the run.
 */
export function roundChapters(activity: ActivityFeed, stoppedAt?: string): RoundChapter[] {
  const { rounds } = activity;
  const lines = logLines(activity);
  if (stoppedAt !== undefined) lines.push({ type: 'stopped', at: stoppedAt });

  const byRound = new Map<number, LogLine[]>();
  for (const line of lines) {
    const number = line.type === 'entry' ? line.entry.round : roundAt(rounds, line.at);
    byRound.set(number, [...(byRound.get(number) ?? []), line]);
  }
  return rounds
    .filter((round) => round.started !== null || byRound.has(round.number))
    .map((round) => ({ round, lines: newestFirst(byRound.get(round.number) ?? []) }))
    .reverse();
}

/**
 * The line a folded chapter shows: the newest that shows the game (pictures, designs, result
 * files), else the newest. `lines` are newest first.
 */
export function shownLine(lines: LogLine[]): number {
  const index = lines.findIndex(showsTheGame);
  return index === -1 ? 0 : index;
}

function showsTheGame(line: LogLine): boolean {
  if (line.type === 'stopped') return false;
  if (line.type !== 'entry') return true;
  const { images, commands } = line.entry;
  return images.length > 0 || commands.includes('group') || commands.includes('assemble');
}

/** The round that was on at `at`: the last one that had begun. */
export function roundAt(rounds: Round[], at: string): number {
  const time = Date.parse(at);
  const begun = rounds.filter(
    (round) => round.started !== null && Date.parse(round.started) <= time,
  );
  return begun.at(-1)?.number ?? rounds[0]?.number ?? 1;
}

/** The round the reading is at: the active one, else the last that began. */
export function currentRound(rounds: Round[]): Round | undefined {
  return rounds.find((round) => round.state === 'active') ?? rounds.findLast(isBegun);
}

const isBegun = (round: Round) => round.started !== null;

function logLines(activity: ActivityFeed): LogLine[] {
  const entries = activity.log.filter((entry) => entry.kind !== 'read');
  const lines: LogLine[] = entries.map((entry) => ({ type: 'entry', at: entry.at, entry }));
  const designsAt = lastRead(activity.log, (target) => !target.startsWith('region'));
  const regionsAt = lastRead(activity.log, (target) => target.startsWith('region'));
  if (designsAt !== undefined) {
    const readCount = activity.designs.filter((design) => design.read_at !== null).length;
    lines.push({ type: 'designs', at: designsAt, designs: activity.designs, readCount });
  }
  if (regionsAt !== undefined) {
    const read = activity.regions.filter((region) => region.read_at !== null);
    lines.push({ type: 'regions', at: regionsAt, regions: read });
  }
  return [...lines, ...flagLines(activity)];
}

function lastRead(log: LogEntry[], isOfKind: (target: string) => boolean): string | undefined {
  const reads = log.filter((entry) => entry.kind === 'read' && isOfKind(entry.target ?? ''));
  return reads.at(-1)?.at;
}

/** The settled flags, one line per round. */
function flagLines(activity: ActivityFeed): LogLine[] {
  const settled = activity.flags.filter((flag) => flag.state === 'resolved');
  const byRound = new Map<number, Flag[]>();
  for (const flag of settled) {
    const number = roundAt(activity.rounds, flag.at);
    byRound.set(number, [...(byRound.get(number) ?? []), flag]);
  }
  return [...byRound.values()].map((flags) => ({
    type: 'flags',
    at: latestTime(flags.map((flag) => flag.at)),
    flags,
  }));
}

function latestTime(times: string[]): string {
  return times.reduce((latest, at) => (Date.parse(at) > Date.parse(latest) ? at : latest));
}

function newestFirst(lines: LogLine[]): LogLine[] {
  return [...lines].sort((one, other) => Date.parse(other.at) - Date.parse(one.at));
}
