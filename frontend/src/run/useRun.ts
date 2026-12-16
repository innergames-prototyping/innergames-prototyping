import { getEvents, getRun } from '../api/runs';
import type { RunEvent, RunStatus } from '../api/types';
import { useLoad, type Loaded } from '../api/useLoad';
import { isEnded } from './runFacts';

export type RunData = {
  run: RunStatus;
  /** Every event of the run so far, oldest first. */
  events: RunEvent[];
  /** Nothing changes any more. */
  isSettled: boolean;
};

/** Follows a run and its events: every two seconds until the run has ended. */
export function useRun(runId: string): Loaded<RunData> & { reload: () => void } {
  return useLoad(loadRun, runId, isUnsettled);
}

const isUnsettled = (data: RunData) => !data.isSettled;

async function loadRun(runId: string, signal: AbortSignal, previous?: RunData): Promise<RunData> {
  const run = await getRun(runId, signal);
  const known = previous?.events ?? [];
  const added = await getEvents(runId, known.at(-1)?.index ?? 0, signal);
  return {
    run,
    events: added.length > 0 ? [...known, ...added] : known,
    // The backend saves the status before the last event, so look once more after the end.
    isSettled: isEnded(run) && previous !== undefined && isEnded(previous.run),
  };
}
