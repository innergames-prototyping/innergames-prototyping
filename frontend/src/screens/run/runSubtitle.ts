import type { RunEvent, RunStatus } from '../../api/types';
import { formatTime } from '../../format/format';
import { stoppedAt } from '../../run/runFacts';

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
