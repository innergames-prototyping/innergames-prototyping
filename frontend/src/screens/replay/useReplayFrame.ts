import { useEffect, useState } from 'react';
import { getActivity, getReplayFrame } from '../../api/runs';
import type { ActivityFeed, ReplayFrame } from '../../api/types';

export type ReplayMoment = {
  frame?: ReplayFrame;
  /** The activity at the moment of the frame; none for a run that reuses a reading. */
  activity?: ActivityFeed;
  /** Why the activity could not be loaded; the frame is shown without it. */
  activityError?: unknown;
  /** Why the frame could not be loaded. */
  error?: unknown;
};

type FrameRequest = {
  runId: string;
  /** The second of the run to show. */
  at: number;
  /** Also load the activity at that second. */
  shouldLoadActivity: boolean;
};

/**
 * The run as it was at a second of the replay. A new call aborts the one before it; until it
 * answers, the last frame stays on screen.
 */
export function useReplayFrame({ runId, at, shouldLoadActivity }: FrameRequest): ReplayMoment {
  const [moment, setMoment] = useState<ReplayMoment>({});

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const activity = shouldLoadActivity
      ? getActivity(runId, at, signal).then(
          (feed) => ({ activity: feed }),
          (activityError: unknown) => ({ activityError }),
        )
      : Promise.resolve({});
    Promise.all([getReplayFrame(runId, at, signal), activity]).then(
      ([frame, loaded]) => {
        if (!signal.aborted) setMoment({ frame, ...loaded });
      },
      (error: unknown) => {
        if (!signal.aborted) setMoment((before) => ({ ...before, error }));
      },
    );
    return () => {
      controller.abort();
    };
  }, [runId, at, shouldLoadActivity]);

  return moment;
}
