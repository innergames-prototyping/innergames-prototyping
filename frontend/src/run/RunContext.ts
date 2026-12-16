import { createContext, useContext } from 'react';
import type { RunEvent, RunStatus } from '../api/types';

/** The run of the screens under `/runs/:runId`. `RunLayout` loads it and keeps it up to date. */
export type RunView = {
  run: RunStatus;
  /** Every event so far, oldest first. */
  events: RunEvent[];
  /** The name of the game: from its component file once the files are read. */
  title: string;
  /** Set when the last refresh failed, mostly because the backend stopped. The run is the last known. */
  refreshError?: unknown;
  /** Loads the run now, as after a POST that changed it. */
  reload: () => void;
};

export const RunContext = createContext<RunView | null>(null);

/** The run of the current screen. Only for screens under `/runs/:runId`. */
export function useRunContext(): RunView {
  const view = useContext(RunContext);
  if (view === null) throw new Error('useRunContext is used outside a run screen.');
  return view;
}
