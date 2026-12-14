import { Outlet, useParams } from 'react-router';
import { describeError } from '../api/errorWords';
import { getComponents } from '../api/runs';
import { useLoad } from '../api/useLoad';
import { useCurrentNav } from '../app/currentNav';
import { ButtonLink } from '../components/ButtonLink';
import { ErrorState } from '../components/ErrorState';
import { LoadingState } from '../components/LoadingState';
import { PageHeader } from '../components/PageHeader';
import { gameName, isEnded } from './runFacts';
import { RunContext } from './RunContext';
import { useRun, type RunData } from './useRun';

async function loadTitle(runId: string, signal: AbortSignal): Promise<string> {
  const file = await getComponents(runId, signal);
  return file.components.game.title;
}

/** Loads the run of the address and gives it to the run screens below it. */
export function RunLayout() {
  const { runId = '' } = useParams();
  const loaded = useRun(runId);

  if (loaded.status === 'loading') return <LoadingState label="Loading the run" />;
  if (loaded.status === 'failed') {
    return (
      <>
        <PageHeader title="Run" />
        <ErrorState
          words={describeError(loaded.error, { call: 'run' })}
          onRetry={loaded.reload}
          actions={<ButtonLink to="/games">Open your saved games</ButtonLink>}
        />
      </>
    );
  }
  return <LoadedRun data={loaded.data} refreshError={loaded.error} reload={loaded.reload} />;
}

type LoadedRunProps = { data: RunData; refreshError?: unknown; reload: () => void };

function LoadedRun({ data, refreshError, reload }: LoadedRunProps) {
  const { run, events } = data;
  const hasComponents = run.results.includes('results/components.json');
  const title = useLoad(loadTitle, hasComponents ? run.id : null);
  useCurrentNav(isEnded(run) ? 'games' : 'import');

  const name = gameName(run, title.status === 'ready' ? title.data : undefined);
  return (
    <RunContext value={{ run, events, title: name, refreshError, reload }}>
      <Outlet />
    </RunContext>
  );
}
