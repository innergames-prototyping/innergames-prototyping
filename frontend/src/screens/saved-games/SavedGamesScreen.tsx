import { describeError } from '../../api/errorWords';
import { listRuns } from '../../api/runs';
import type { RunStatus } from '../../api/types';
import { useLoad } from '../../api/useLoad';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { PageHeader } from '../../components/PageHeader';
import { GameList } from './GameList';
import { groupRunsByGame } from './games';
import { NoGamesYet } from './NoGamesYet';
import './saved-games.css';

const loadRuns = (_: string, signal: AbortSignal) => listRuns(signal);

/** A running run changes: the list follows it until it waits or ends. */
const isAnyRunning = (runs: RunStatus[]) => runs.some((run) => run.state === 'running');

const NUMBER_WORDS = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];

/** Saved games: the runs, grouped per game, newest first. Issue #74. */
export function SavedGamesScreen() {
  const runs = useLoad(loadRuns, 'all', isAnyRunning);
  const importButton = (
    <ButtonLink to={paths.importGame} variant="primary">
      Import a game
    </ButtonLink>
  );
  if (runs.status !== 'ready') {
    return (
      <>
        <PageHeader
          title="Saved games"
          actions={runs.status === 'failed' ? undefined : importButton}
        />
        {runs.status === 'loading' && <LoadingState label="Loading your saved games" />}
        {runs.status === 'failed' && (
          <div className="cols">
            <div className="stack">
              <ErrorState words={describeError(runs.error)} onRetry={runs.reload} />
            </div>
            <div className="stack" />
          </div>
        )}
      </>
    );
  }
  const games = groupRunsByGame(runs.data);
  return (
    <>
      <PageHeader title="Saved games" subtitle={subtitle(games.length)} actions={importButton} />
      {games.length === 0 ? <NoGamesYet /> : <GameList runsPerGame={games} />}
    </>
  );
}

function subtitle(gameCount: number): string {
  if (gameCount === 0) return 'No games here yet. Import a game to start a playtime review.';
  if (gameCount === 1) return 'One game prepared. Open it to read its playtime review.';
  const count = NUMBER_WORDS[gameCount] ?? String(gameCount);
  return `${count} games prepared. Open one to read its playtime review.`;
}
