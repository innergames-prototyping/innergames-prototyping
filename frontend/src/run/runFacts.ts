/** What the screens read from a run's status. */
import { RUN_FILES } from '../api/runs';
import type { Checkpoint, RunEvent, RunStatus } from '../api/types';
import { formatCost } from '../format/format';

/** The two files of a reading. With both, the game can be simulated again without reading it. */
const READING = [RUN_FILES.rules, RUN_FILES.components];

/** The run does nothing any more: it is done, failed, cancelled or interrupted. */
export function isEnded(run: RunStatus): boolean {
  return run.state !== 'running' && run.state !== 'waiting';
}

/**
 * The run reads its own files. A run that reuses a reading, or only simulates again, has a
 * `source_run` and never reads.
 */
export function isReadingFiles(run: RunStatus): boolean {
  return run.phase === 'extraction' && !run.source_run;
}

/** The reading of the files is kept, so `startAnalysis` can use this run. */
export function hasReading(run: RunStatus): boolean {
  return READING.every((file) => run.results.includes(file));
}

/**
 * The name of the game of a run. `title` is the one in its component file or headline; a run has
 * none until its files are read. Until then it is what the uploaded file names share.
 */
export function gameName(run: RunStatus, title?: string): string {
  if (title) return title;
  const names = run.files.map((file) => file.replace(/\.[^.]+$/, ''));
  const [first] = names;
  if (first === undefined) return 'Game without a name';
  return (names.length > 1 && sharedStart(names)) || first;
}

/** The whole words all names start with, without a separator at the end. */
function sharedStart(names: string[]): string {
  const [first = [], ...others] = names.map((name) => name.split(/([\s_-]+)/));
  const different = first.findIndex((word, i) => others.some((other) => other[i] !== word));
  const shared = different === -1 ? first : first.slice(0, different);
  return shared.join('').replace(/[\s_-]+$/, '');
}

/** The sum of the costs that are known, or null when none is. */
export function sumKnown(...costs: (number | null | undefined)[]): number | null {
  const known = costs.filter((cost): cost is number => typeof cost === 'number');
  return known.length === 0 ? null : known.reduce((sum, cost) => sum + cost, 0);
}

/** What the reading cost: the readers and the AI that led them. */
export function readingCost(run: RunStatus): number | null {
  return sumKnown(run.reads_cost_usd, run.agent_cost_usd);
}

/**
 * The cost so far, with the Supervisor's. An unknown analysis cost makes a known reading cost a
 * lower bound, and so does an unknown Supervisor cost. A cost of 0 before the analysis or the
 * Supervisor started is no known cost.
 */
export function runCost(run: RunStatus): string | null {
  const supervisor = run.supervisor_cost_usd;
  if (run.analysis_cost_usd === null) {
    const reading = run.source_run ? null : readingCost(run);
    return reading === null ? null : `at least ${formatCost(reading + (supervisor ?? 0))}`;
  }

  const total = sumKnown(readingCost(run), run.analysis_cost_usd || null, supervisor || null);
  if (total === null) return null;
  return supervisor === null ? `at least ${formatCost(total)}` : formatCost(total);
}

/** When the run last reached `checkpoint`. */
export function reachedAt(events: RunEvent[], checkpoint: Checkpoint): string | undefined {
  return events.findLast(
    (event) => event.kind === 'checkpoint_reached' && event.checkpoint === checkpoint,
  )?.at;
}

/** When the person continued the run at `checkpoint`. */
export function continuedAt(events: RunEvent[], checkpoint: Checkpoint): string | undefined {
  return events.findLast(
    (event) => event.kind === 'checkpoint_continued' && event.checkpoint === checkpoint,
  )?.at;
}

/**
 * When the run stopped. A run that stopped by a restart has no end event and no end time: its
 * last event is the last that is known.
 */
export function stoppedAt(run: RunStatus, events: RunEvent[]): string | undefined {
  if (run.state === 'interrupted') return events.at(-1)?.at ?? run.finished ?? undefined;
  return run.finished ?? events.at(-1)?.at;
}
