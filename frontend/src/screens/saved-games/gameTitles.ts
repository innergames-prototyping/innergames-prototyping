/**
 * The titles of the games, from the component file of each game's newest run that has one: the
 * title the run screens show. A game whose title does not load keeps the name of its files.
 */
import { getComponents } from '../../api/runs';
import { useLoad } from '../../api/useLoad';
import type { Game } from './games';

const COMPONENTS = 'results/components.json';

/** The games with their titles where these loaded. */
export function useGameTitles(games: Game[]): Game[] {
  const titleRuns = games.map(
    (game) => game.runs.find((run) => run.results.includes(COMPONENTS))?.id,
  );
  const ids = titleRuns.filter((id) => id !== undefined);
  const titles = useLoad(loadTitles, ids.length === 0 ? null : ids.join(','));
  if (titles.status !== 'ready') return games;
  return games.map((game, i) => {
    const title = titles.data.get(titleRuns[i] ?? '');
    return title === undefined ? game : { ...game, name: title };
  });
}

/** Per run id in `runIds`, ids joined with a comma, the title of its component file. */
async function loadTitles(runIds: string, signal: AbortSignal): Promise<Map<string, string>> {
  const ids = runIds.split(',');
  const titles = await Promise.all(ids.map((runId) => titleOf(runId, signal)));
  return new Map(ids.flatMap((runId, i) => (titles[i] ? [[runId, titles[i]] as const] : [])));
}

async function titleOf(runId: string, signal: AbortSignal): Promise<string | undefined> {
  try {
    return (await getComponents(runId, signal)).components.game.title;
  } catch (error) {
    if (signal.aborted) throw error;
    // The game keeps the name of its files, as the run screens do without a title.
    return undefined;
  }
}
