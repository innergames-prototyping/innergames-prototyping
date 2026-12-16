/** The addresses of the screens. Link with these, so a route can move without a search. */
import type { RunStatus } from '../api/types';

export type ResultsTab = 'overview' | 'playtime' | 'assumptions' | 'details' | 'outcome';
export type CheckpointAView = 'pieces' | 'rules';
export type CheckpointBView = 'durations' | 'rules';

const run = (runId: string) => `/runs/${encodeURIComponent(runId)}`;

export const paths = {
  onboarding: '/',
  savedGames: '/games',
  importGame: '/import',
  run,
  replay: (runId: string) => `${run(runId)}/replay`,
  checkpointA: (runId: string, view: CheckpointAView = 'pieces') =>
    `${run(runId)}/checkpoint-a/${view}`,
  checkpointB: (runId: string, view: CheckpointBView = 'durations') =>
    `${run(runId)}/checkpoint-b/${view}`,
  /** With a player count, the results open on it; without, on the largest. */
  results: (runId: string, tab: ResultsTab = 'overview', players?: number) =>
    `${run(runId)}/results/${tab}${players === undefined ? '' : `?players=${String(players)}`}`,
};

/** Where a run opens: its checkpoint while it waits there, its results when done, else its progress. */
export function pathForRun(status: RunStatus): string {
  if (status.state === 'waiting' && status.checkpoint === 'A') return paths.checkpointA(status.id);
  if (status.state === 'waiting' && status.checkpoint === 'B') return paths.checkpointB(status.id);
  if (status.state === 'done') return paths.results(status.id);
  return paths.run(status.id);
}
