/** The run that keeps a new one from starting: the backend works on one game at a time. */
import { useEffect, useState } from 'react';
import { getComponents, getRun, listRuns } from '../../api/runs';
import type { RunStatus } from '../../api/types';
import { gameName } from '../../run/runFacts';

export type BusyRun = { id: string; name: string; started: string };

/** How often the screen asks whether the busy run still runs. */
const POLL_MS = 3_000;

/** The running run, after a 409. Undefined when there is none or InnerGames does not answer. */
export async function findBusyRun(): Promise<BusyRun | undefined> {
  try {
    const run = (await listRuns()).find((each) => each.state === 'running');
    if (run === undefined) return undefined;
    return { id: run.id, name: gameName(run, await titleOf(run)), started: run.started };
  } catch {
    return undefined;
  }
}

/** Whether `busy` still runs. It turns false once the run waits or ended. */
export function useIsStillRunning(busy: BusyRun | undefined): boolean {
  const [endedId, setEndedId] = useState<string>();

  useEffect(() => {
    if (busy === undefined) return;
    const controller = new AbortController();
    const timer = setInterval(() => {
      getRun(busy.id, controller.signal)
        .then((run) => {
          if (run.state !== 'running') setEndedId(busy.id);
        })
        // A failed check stays busy: the next one asks again.
        .catch(() => undefined);
    }, POLL_MS);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [busy]);

  return busy !== undefined && endedId !== busy.id;
}

/** The title in the run's component file, when its files are read. */
async function titleOf(run: RunStatus): Promise<string | undefined> {
  if (!run.results.includes('results/components.json')) return undefined;
  try {
    return (await getComponents(run.id)).components.game.title;
  } catch {
    return undefined;
  }
}
