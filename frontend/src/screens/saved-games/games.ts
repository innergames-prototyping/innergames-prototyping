/**
 * Which runs belong to one game. The backend has no game yet (#72, #73), so a game is the name
 * of its uploaded files: what `gameName` makes of them, the name the run screens show too.
 */
import type { RunStatus } from '../../api/types';
import { gameName } from '../../run/runFacts';

/** The runs of one game, newest first. */
export type Game = { key: string; name: string; runs: RunStatus[] };

/** The games of `runs`, the game with the newest run first. */
export function groupRunsByGame(runs: RunStatus[]): Game[] {
  const byId = new Map(runs.map((run) => [run.id, run]));
  const games = new Map<string, Game>();
  for (const run of newestFirst(runs)) {
    const name = gameName(readingRun(run, byId));
    const key = name.toLocaleLowerCase();
    const game = games.get(key) ?? { key, name, runs: [] };
    game.runs.push(run);
    games.set(key, game);
  }
  return [...games.values()];
}

/** The newest run of a game. Every game has at least one. */
export function newestRun(game: Game): RunStatus {
  const [newest] = game.runs;
  if (newest === undefined) throw new Error(`game ${game.name} has no runs`);
  return newest;
}

function newestFirst(runs: RunStatus[]): RunStatus[] {
  return [...runs].sort((a, b) => Date.parse(b.started) - Date.parse(a.started));
}

/**
 * The run whose files were read. A run that only simulates again has no files: it took its
 * reading from `source_run`, which can itself be such a run.
 */
function readingRun(run: RunStatus, byId: Map<string, RunStatus>): RunStatus {
  const seen = new Set([run.id]);
  let current = run;
  while (current.files.length === 0 && current.source_run) {
    const source = byId.get(current.source_run);
    if (source === undefined || seen.has(source.id)) return current;
    seen.add(source.id);
    current = source;
  }
  return current;
}
