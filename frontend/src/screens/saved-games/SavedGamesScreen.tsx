import { Link } from 'react-router';
import { describeError } from '../../api/errorWords';
import { listRuns } from '../../api/runs';
import { useLoad } from '../../api/useLoad';
import { paths, pathForRun } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';
import { formatDateTime } from '../../format/format';
import { gameName } from '../../run/runFacts';

const loadRuns = (_: string, signal: AbortSignal) => listRuns(signal);

/** Saved games: the runs, grouped per game. Issue #74; until then a plain list of the runs. */
export function SavedGamesScreen() {
  const runs = useLoad(loadRuns, 'all');
  const importButton = (
    <ButtonLink to={paths.importGame} variant="primary">
      Import a game
    </ButtonLink>
  );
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
      {runs.status === 'ready' && (
        <Placeholder title="Saved games" issue="#74">
          <ul className="list mt-3">
            {runs.data.map((run) => (
              <li key={run.id}>
                <Link to={pathForRun(run)}>{gameName(run)}</Link>{' '}
                <span className="muted">
                  {run.state}, {formatDateTime(run.started)}
                </span>
              </li>
            ))}
          </ul>
        </Placeholder>
      )}
    </>
  );
}
