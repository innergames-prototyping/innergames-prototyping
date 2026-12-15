import { useEffect, useRef } from 'react';
import { getActivity } from '../../api/runs';
import type { ActivityFeed, RunEvent, RunStatus } from '../../api/types';
import { useLoad } from '../../api/useLoad';
import { PageHeader } from '../../components/PageHeader';
import { StopRunButton } from '../../components/StopRunButton';
import { RunProgress } from '../../run/progress/RunProgress';
import { useRunContext } from '../../run/RunContext';
import { isReadingFiles } from '../../run/runFacts';
import { AnalysisStatus } from './AnalysisStatus';
import { DoneCard } from './DoneCard';
import { EndingBox } from './EndingBox';
import { ReadingStatus } from './ReadingStatus';
import { runSubtitle } from './runSubtitle';
import { YourTurn } from './YourTurn';

const loadActivity = (runId: string, signal: AbortSignal) => getActivity(runId, undefined, signal);

/** The reading changes until its last round is done; a run that just began has no rounds yet. */
const isReadingLive = (feed: ActivityFeed) =>
  feed.state === 'running' &&
  (feed.rounds.length === 0 || feed.rounds.some((round) => round.state !== 'done'));

/** The progress of a run: the Logbook while it reads, its events while it simulates. Issue #138. */
export function RunScreen() {
  const { run, events, title, reload } = useRunContext();
  const pictureRun = run.source_run ?? run.id;
  const activity = useLoad(loadActivity, pictureRun, isReadingLive);
  useReloadOnStep(run, activity.reload);
  const isActive = run.state === 'running' || run.state === 'waiting';
  const feed = activity.status === 'ready' ? activity.data : undefined;
  return (
    <>
      <PageHeader
        title={title}
        subtitle={runSubtitle(run, events)}
        actions={
          isActive ? (
            <StopRunButton
              run={run}
              readersCost={feed?.cost.readers_usd ?? run.reads_cost_usd}
              onStopped={reload}
            />
          ) : undefined
        }
      />
      <RunProgress
        run={run}
        events={events}
        activity={activity}
        pictureRun={pictureRun}
        top={<TopCard run={run} events={events} feed={feed} />}
      />
    </>
  );
}

/** The reading is read once more when the run moves on, so its last state is shown. */
function useReloadOnStep(run: RunStatus, reload: () => void) {
  const step = `${run.state} ${run.phase}`;
  const shown = useRef(step);
  useEffect(() => {
    if (shown.current === step) return;
    shown.current = step;
    reload();
  }, [step, reload]);
}

type TopCardProps = { run: RunStatus; events: RunEvent[]; feed?: ActivityFeed };

/** Where the run is: its progress, the checkpoint it waits at, its review, or how it ended. */
function TopCard({ run, events, feed }: TopCardProps) {
  switch (run.state) {
    case 'running':
      return isReadingFiles(run) ? (
        <ReadingStatus activity={feed} />
      ) : (
        <AnalysisStatus run={run} events={events} now={Date.now()} />
      );
    case 'waiting':
      return <YourTurn run={run} events={events} />;
    case 'done':
      return <DoneCard run={run} />;
    default:
      return <EndingBox run={run} />;
  }
}
