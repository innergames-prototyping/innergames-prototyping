import type { ActivityFeed, RunEvent, RunStatus } from '../../api/types';
import type { Loaded } from '../../api/useLoad';
import { Button } from '../../components/Button';
import { CaveatBox } from '../../components/CaveatBox';
import { LoadingState } from '../../components/LoadingState';
import { TechnicalDetail } from '../../components/TechnicalDetail';
import { runSteps } from '../../run/runSteps';
import { AnalysisChapter } from './AnalysisChapter';
import { analysisParts } from './analysisLog';
import { CheckedChapter } from './Chapter';
import { ReadingSummary } from './ReadingSummary';
import { RoundChapters } from './RoundChapters';
import { continuedAt } from './runWords';

export type LogbookProps = {
  /** The run as it is, or as it was at a moment of the replay. */
  run: RunStatus;
  events: RunEvent[];
  /** The activity of the reading: of this run, or of the run whose reading it reuses. */
  activity: Loaded<ActivityFeed> & { reload?: () => void };
};

/** The chapters of the run, newest on top: the analysis, the checkpoints, and the reading. */
export function Logbook({ run, events, activity }: LogbookProps) {
  const steps = runSteps(run, events).map((step) => step.label);
  const parts = analysisParts(run, events);
  const isAnalysing = run.state === 'running' && run.phase === 'analysis';
  const checkedA = continuedAt(events, 'A');
  return (
    <>
      {parts.simulate && (
        <AnalysisChapter
          title="Simulating the game"
          number={steps.indexOf('Simulate the game') + 1}
          part={parts.simulate}
          isCurrent={isAnalysing}
        />
      )}
      {parts.checkedB && (
        <CheckedChapter title="You checked durations and questions" at={parts.checkedB} />
      )}
      {parts.build && (
        <AnalysisChapter
          title="Building the game from the rules"
          number={steps.indexOf('Build the game from the rules') + 1}
          part={parts.build}
          isCurrent={isAnalysing && parts.simulate === undefined}
        />
      )}
      {checkedA && (
        <CheckedChapter title="You checked the pieces" at={checkedA}>
          <p className="mt-3">
            {run.corrected_at_a
              ? 'Sent corrections to the pieces or the rules text.'
              : 'Approved the pieces and the rules text as they were read.'}
          </p>
        </CheckedChapter>
      )}
      <Reading run={run} activity={activity} />
    </>
  );
}

function Reading({ run, activity }: Pick<LogbookProps, 'run' | 'activity'>) {
  if (activity.status === 'loading') return <LoadingState label="Loading the Logbook" />;
  if (activity.status === 'failed') {
    return <ActivityError error={activity.error} onRetry={activity.reload} />;
  }
  const isReading = run.phase === 'extraction' && !run.source_run;
  if (!isReading) return <ReadingSummary run={run} activity={activity.data} />;
  return (
    <RoundChapters
      activity={activity.data}
      isLive={run.state === 'running'}
      stoppedAt={run.state === 'cancelled' ? (run.finished ?? undefined) : undefined}
    />
  );
}

type ActivityErrorProps = { error: unknown; onRetry?: () => void };

/** The run is shown without the reading when its activity cannot be loaded. */
function ActivityError({ error, onRetry }: ActivityErrorProps) {
  const detail = error instanceof Error ? error.message : String(error);
  return (
    <CaveatBox
      title="The Logbook of the reading could not be loaded"
      isAlert
      actions={onRetry && <Button onClick={onRetry}>Try again</Button>}
    >
      <p>
        This does not change the run. Try again; if it stays like this, send the technical detail to
        the team.
      </p>
      <div className="mt-2">
        <TechnicalDetail detail={detail} />
      </div>
    </CaveatBox>
  );
}
