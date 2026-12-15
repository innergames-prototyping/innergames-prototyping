/** What the run screens read from a run and its events: times, costs and the subtitle. */
import type { Checkpoint, RunEvent, RunStatus } from '../../api/types';
import { formatTime } from '../../format/format';

/** Whole minutes from `from` to `to`, at least 1 once a run has begun. */
export function minutesBetween(from: string, to: string | number): number {
  const end = typeof to === 'number' ? to : Date.parse(to);
  return Math.max(1, Math.round((end - Date.parse(from)) / 60_000));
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

/** What the whole run cost so far. The analysis cost is 0 until its session ends. */
export function runCost(run: RunStatus): number | null {
  return sumKnown(run.reads_cost_usd, run.agent_cost_usd, run.analysis_cost_usd || null);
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

/** The line under the title: what the run does now, or when it ended. */
export function runSubtitle(run: RunStatus, events: RunEvent[]): string {
  const at = stoppedAt(run, events);
  const time = at === undefined ? '' : ` ${formatTime(at)}`;
  switch (run.state) {
    case 'running':
      return run.phase === 'extraction'
        ? 'Reading your files. Newest on top.'
        : 'Simulating the game. Newest on top.';
    case 'waiting':
      return 'Waiting for you.';
    case 'done':
      return `Done at${time}.`;
    case 'interrupted':
      return `Stopped after${time}.`;
    default:
      return `Stopped at${time}.`;
  }
}
