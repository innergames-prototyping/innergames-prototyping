import type { ReactNode } from 'react';
import { isReadingFiles } from '../runFacts';
import { FoundSoFar } from './FoundSoFar';
import { HowSure } from './HowSure';
import { Logbook, type LogbookProps } from './Logbook';
import { PictureRun } from './pictureRun';
import './run.css';
import { StepsCard } from './StepsCard';
import { WhoDoesWhat } from './WhoDoesWhat';

type RunProgressProps = LogbookProps & {
  /** The run whose folder has the pictures of the reading. */
  pictureRun: string;
  /** The card above the Logbook: where the run is, or the replay controls. */
  top: ReactNode;
  /** A replay shows no time left: the run is over. */
  isReplay?: boolean;
};

/** The progress of a run, live or replayed: a card on top, the Logbook, and the side cards. */
export function RunProgress(props: RunProgressProps) {
  const { run, events, activity, pictureRun, top, isReplay } = props;
  const feed = activity.status === 'ready' ? activity.data : undefined;
  const isReading = isReadingFiles(run);
  const isReadingLive = isReading && run.state === 'running' && !isReplay;
  return (
    <PictureRun value={pictureRun}>
      <div className="cols">
        <div className="stack">
          {top}
          <Logbook run={run} events={events} activity={activity} />
        </div>
        <div className="stack">
          <StepsCard run={run} events={events} />
          {isReading && feed && feed.kinds.length > 0 && <FoundSoFar kinds={feed.kinds} />}
          <WhoDoesWhat isReading={isReading} />
          {isReadingLive && feed?.time_left && <HowSure basis={feed.time_left.basis} />}
        </div>
      </div>
    </PictureRun>
  );
}
