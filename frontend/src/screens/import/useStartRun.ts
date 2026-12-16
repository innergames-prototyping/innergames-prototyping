/** Starting the run, and what went wrong when it did not start. */
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { ApiError } from '../../api/request';
import { startRun } from '../../api/runs';
import { usePost } from '../../api/usePost';
import type { Checkpoint } from '../../api/types';
import { paths } from '../../app/paths';
import { findBusyRun, useWhenBusyRunEnds, type BusyRun } from './busyRun';

/**
 * Why a start failed, and the names of the files it sent. After a 409, `busy` is the run that
 * keeps it from starting, or `busyError` why that run could not be found.
 */
export type StartFailure = {
  error: unknown;
  fileNames: string[];
  busy?: BusyRun;
  busyError?: unknown;
};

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
  const post = usePost();
  const [lookup, setLookup] = useState<BusyLookup>({});
  const [fileNames, setFileNames] = useState<string[]>([]);
  const failure = post.error === null ? undefined : { error: post.error, fileNames, ...lookup };
  useWhenBusyRunEnds(lookup.busy, () => {
    post.clearError();
    setLookup({});
  });

  async function start(files: File[], verify: Checkpoint[]) {
    setLookup({});
    setFileNames(files.map((file) => file.name));
    const run = await post.send(async () => {
      try {
        return await startRun({ files, verify });
      } catch (error) {
        // Still busy: the start stays off while the busy run is looked up.
        setLookup(await lookUpBusyRun(error));
        throw error;
      }
    });
    if (run !== undefined) void navigate(paths.run(run.id));
  }

  return {
    start,
    isStarting: post.isBusy,
    failure,
    isBlocked: lookup.busy !== undefined,
    clear: () => {
      if (lookup.busy === undefined) post.clearError();
    },
  };
}

/** What blocks a start, after a 409: the busy run, or why it could not be found. */
type BusyLookup = Omit<StartFailure, 'error' | 'fileNames'>;

async function lookUpBusyRun(error: unknown): Promise<BusyLookup> {
  if (!(error instanceof ApiError && error.status === 409)) return {};
  try {
    return { busy: await findBusyRun() };
  } catch (busyError) {
    return { busyError };
  }
}
