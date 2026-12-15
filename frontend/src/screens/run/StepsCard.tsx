import type { RunEvent, RunStatus } from '../../api/types';
import { Card } from '../../components/Card';
import { Steps } from '../../components/Steps';
import { runSteps } from '../../run/runSteps';

type StepsCardProps = { run: RunStatus; events: RunEvent[] };

/** The steps of the run, with the one it is at. */
export function StepsCard({ run, events }: StepsCardProps) {
  return (
    <Card title="What happens next">
      <Steps steps={runSteps(run, events)} />
    </Card>
  );
}
