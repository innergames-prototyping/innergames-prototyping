/** What Saved games says of a run: its state as a chip, its result, its cost. */
import { describeEnding } from '../../api/errorWords';
import type { RunState, RunStatus } from '../../api/types';
import { formatCost } from '../../format/format';
import { runCost } from '../../run/runFacts';

type ChipVariant = 'plain' | 'strong' | 'current' | 'yellow';

export const STATE_CHIPS: Record<RunState, { label: string; variant: ChipVariant }> = {
  running: { label: 'Running', variant: 'current' },
  waiting: { label: 'Waiting for you', variant: 'yellow' },
  done: { label: 'Done', variant: 'plain' },
  failed: { label: 'Failed', variant: 'strong' },
  cancelled: { label: 'Cancelled', variant: 'strong' },
  interrupted: { label: 'Stopped', variant: 'strong' },
};

/** What a run that is not done does or did. A done run shows its review instead. */
export function runResult(run: RunStatus): string {
  switch (run.state) {
    case 'running':
      return run.phase === 'extraction' ? 'Reading the files' : 'Simulating the game';
    case 'waiting':
      return run.checkpoint === 'A'
        ? 'Check the pieces and rules text'
        : 'Check durations and questions';
    default:
      return endingLine(run);
  }
}

/** The ending in the words of the run screen, as one line. */
function endingLine(run: RunStatus): string {
  const { title } = describeEnding(run);
  const failed = 'The run stopped: ';
  if (!title.startsWith(failed)) return title;
  const step = title.slice(failed.length);
  return step.charAt(0).toUpperCase() + step.slice(1);
}

/** The cost of the run; a running run's cost is the cost so far. */
export function runCostWords(run: RunStatus): string {
  const cost = runCost(run) ?? formatCost(null);
  return run.state === 'running' ? `${cost} so far` : cost;
}
