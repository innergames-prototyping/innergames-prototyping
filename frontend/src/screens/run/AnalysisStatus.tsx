import type { RunEvent, RunStatus } from '../../api/types';
import { Card } from '../../components/Card';
import { formatCost, minutesBetween } from '../../format/format';
import { ProgressBar } from './ProgressBar';
import { continuedAt, readingCost } from '../../run/runFacts';

type AnalysisStatusProps = { run: RunStatus; events: RunEvent[]; now: number };

/** The analysis has no rounds and no time left: only how long it runs, and the cost so far. */
export function AnalysisStatus({ run, events, now }: AnalysisStatusProps) {
  const isBuilding = run.verify.includes('B') && continuedAt(events, 'B') === undefined;
  const start =
    events.find((event) => event.kind === 'phase_started' && event.phase === 'analysis')?.at ??
    run.started;
  const reading = readingCost(run);
  const minutes = `${String(minutesBetween(start, now))} min ${isBuilding ? 'building' : 'simulating'}`;
  const cost =
    reading === null || reading === 0 ? '' : ` · ${formatCost(reading)} for reading the files;`;
  const title = isBuilding ? 'Building the game from the rules' : 'Simulating the game';
  return (
    <Card title={title} aside={<span className="muted">No time estimate for this part</span>}>
      <ProgressBar label={title} />
      <p className="small muted num mt-3">
        {minutes}
        {cost || ' ·'} the cost of the simulation shows when it ends
      </p>
    </Card>
  );
}
