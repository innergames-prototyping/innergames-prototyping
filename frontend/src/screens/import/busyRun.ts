/** The run that keeps a new one from starting: the backend works on one game at a time. */
import { useEffect, useRef } from 'react';
import { getComponents, getRun, listRuns } from '../../api/runs';
import type { RunStatus } from '../../api/types';
import { gameName } from '../../run/runFacts';

export type BusyRun = { id: string; name: string; started: string };

/** How often the screen asks whether the busy run still runs. */
const POLL_MS = 3_000;

/**
 * The running run, after a 409, or undefined when none runs any more. Throws an `ApiError` when the
 * runs cannot be listed.
 */
export async function findBusyRun(): Promise<BusyRun | undefined> {
  const run = (await listRuns()).find((each) => each.state === 'running');
  if (run === undefined) return undefined;
  return { id: run.id, name: gameName(run, await titleOf(run)), started: run.started };
}

/** Calls `onEnded` once `busy` no longer runs: it waits or ended, so a run can start. */
export function useWhenBusyRunEnds(busy: BusyRun | undefined, onEnded: () => void): void {
  const ended = useRef(onEnded);
  ended.current = onEnded;

  useEffect(() => {
    if (busy === undefined) return;
    const controller = new AbortController();
    const timer = setInterval(() => {
      getRun(busy.id, controller.signal)
        .then((run) => {
          if (run.state !== 'running') ended.current();
        })
        // A failed check stays busy: the next one asks again.
        .catch(() => undefined);
    }, POLL_MS);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [busy]);
}

/**
 * The title in the run's component file, when its files are read. Without it the game keeps the
 * name of its files, as the run screens do when the title does not load.
 */
async function titleOf(run: RunStatus): Promise<string | undefined> {
  if (!run.results.includes('results/components.json')) return undefined;
  try {
    return (await getComponents(run.id)).components.game.title;
  } catch {
    return undefined;
  }
}
