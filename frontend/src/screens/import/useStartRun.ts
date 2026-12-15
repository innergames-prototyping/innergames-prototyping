/** Starting the run, and what went wrong when it did not start. */
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { ApiError } from '../../api/request';
import { startRun } from '../../api/runs';
import type { Checkpoint } from '../../api/types';
import { paths } from '../../app/paths';
import { findBusyRun, useWhenBusyRunEnds, type BusyRun } from './busyRun';

/**
 * Why a start failed. After a 409, `busy` is the run that keeps it from starting, or
 * `busyError` why that run could not be found.
 */
export type StartFailure = { error: unknown; busy?: BusyRun; busyError?: unknown };

export type StartRun = {
  /** Starts the run, then goes to its progress. */
  start: (files: File[], verify: Checkpoint[]) => Promise<void>;
  isStarting: boolean;
  failure?: StartFailure;
  /** The busy run still runs: a start would get a 409 again. */
  isBlocked: boolean;
  /** Forgets the failure, when the files change. A busy run still blocks the start. */
  clear: () => void;
};

export function useStartRun(): StartRun {
  const navigate = useNavigate();
  const [isStarting, setIsStarting] = useState(false);
  const [failure, setFailure] = useState<StartFailure>();
  useWhenBusyRunEnds(failure?.busy, () => {
    setFailure(undefined);
  });

  async function start(files: File[], verify: Checkpoint[]) {
    setIsStarting(true);
    setFailure(undefined);
    try {
      const run = await startRun({ files, verify });
      void navigate(paths.run(run.id));
    } catch (error) {
      setFailure(await startFailure(error));
    } finally {
      setIsStarting(false);
    }
  }

  return {
    start,
    isStarting,
    failure,
    isBlocked: failure?.busy !== undefined,
    clear: () => {
      setFailure((current) => (current?.busy === undefined ? undefined : current));
    },
  };
}

async function startFailure(error: unknown): Promise<StartFailure> {
  if (!(error instanceof ApiError && error.status === 409)) return { error };
  try {
    return { error, busy: await findBusyRun() };
  } catch (busyError) {
    return { error, busyError };
  }
}
