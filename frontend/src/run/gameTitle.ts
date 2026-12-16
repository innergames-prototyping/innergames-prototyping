import { getComponents, RUN_FILES } from '../api/runs';
import type { RunStatus } from '../api/types';

/** The run's files are read: its component file has the title of the game. */
export function hasGameTitle(run: RunStatus): boolean {
  return run.results.includes(RUN_FILES.components);
}

/** The title of the game in the run's component file. Throws an `ApiError` when it does not load. */
export async function loadGameTitle(runId: string, signal?: AbortSignal): Promise<string> {
  return (await getComponents(runId, signal)).components.game.title;
}
