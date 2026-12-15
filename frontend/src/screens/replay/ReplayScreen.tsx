import { describeError } from '../../api/errorWords';
import { getActivity } from '../../api/runs';
import type { ActivityFeed, ReplayFrame, RunEvent, RunStatus } from '../../api/types';
import { useLoad, type Loaded } from '../../api/useLoad';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { Chip } from '../../components/Chip';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { PageHeader } from '../../components/PageHeader';
import { RunProgress } from '../../run/progress/RunProgress';
import { useRunContext } from '../../run/RunContext';
import { stoppedAt } from '../../run/runFacts';
import { ReplayControls } from './ReplayControls';
import { useReplayClock } from './useReplayClock';
import { useReplayFrame, type ReplayMoment } from './useReplayFrame';

/** The speed a replay starts at: an hour of the run in a minute. */
const START_SPEED = 60;

const loadActivity = (runId: string, signal: AbortSignal) => getActivity(runId, undefined, signal);

/** The replay of a finished run, on a clock kept in the page. Issue #138. */
export function ReplayScreen() {
  const { run, events, title } = useRunContext();
  const { clock, duration, frame, activity, error } = useReplay(run, events);
  const header = (
    <PageHeader
      title={title}
      subtitle="Replay. Newest on top."
      actions={<Chip variant="yellow">Replay</Chip>}
    />
  );
  if (frame === undefined) {
    return (
      <>
        {header}
        <NoFrame runId={run.id} error={error} />
      </>
    );
  }
  return (
    <>
      {header}
      <RunProgress
        run={runAt(run, frame)}
        events={frame.events}
        activity={activity}
        pictureRun={run.source_run ?? run.id}
        isReplay
        top={
          <ReplayControls
            clock={clock}
            started={run.started}
            duration={duration}
            waits={waitSeconds(run, events)}
          />
        }
      />
    </>
  );
}

/** Until the first frame: loading, or why there is no replay. */
function NoFrame({ runId, error }: { runId: string; error: unknown }) {
  if (error === undefined) return <LoadingState label="Loading the replay" />;
  return (
    <ErrorState
      words={describeError(error, { call: 'replay' })}
      actions={<ButtonLink to={paths.run(runId)}>Open the run</ButtonLink>}
    />
  );
}

/** The clock, and the run and its reading at the second the clock is at. */
function useReplay(run: RunStatus, events: RunEvent[]) {
  const duration = runSeconds(run, events);
  const clock = useReplayClock(duration, START_SPEED);
  // While it plays, one call a second is enough; a paused replay shows the second it is at.
  const step = clock.isPlaying ? clock.speed : 1;
  const isAtEnd = clock.elapsed >= duration;
  const at = isAtEnd ? Math.ceil(duration) : Math.floor(clock.elapsed / step) * step;
  const isReused = Boolean(run.source_run);
  const moment = useReplayFrame({ runId: run.id, at, shouldLoadActivity: !isReused });
  // A run that reuses a reading has none of its own: the reading is that of `source_run`.
  const reused = useLoad(loadActivity, run.source_run ?? null);
  const { frame, error } = moment;
  return { clock, duration, frame, error, activity: isReused ? reused : ownActivity(moment) };
}

function ownActivity({ activity, activityError }: ReplayMoment): Loaded<ActivityFeed> {
  if (activity) return { status: 'ready', data: activity };
  if (activityError !== undefined) return { status: 'failed', error: activityError };
  return { status: 'loading' };
}

/** How long the run took, in seconds. */
function runSeconds(run: RunStatus, events: RunEvent[]): number {
  const end = stoppedAt(run, events);
  return end === undefined ? 0 : Math.max(0, (Date.parse(end) - Date.parse(run.started)) / 1000);
}

/** The seconds at which the run reached a checkpoint. */
function waitSeconds(run: RunStatus, events: RunEvent[]): number[] {
  return events
    .filter((event) => event.kind === 'checkpoint_reached')
    .map((event) => (Date.parse(event.at) - Date.parse(run.started)) / 1000);
}

/** The run as the frame shows it. */
function runAt(run: RunStatus, frame: ReplayFrame): RunStatus {
  return {
    ...run,
    state: frame.state,
    phase: frame.phase === 'analysis' ? 'analysis' : 'extraction',
    checkpoint: frame.checkpoint,
    finished: frame.ended ? run.finished : null,
  };
}
