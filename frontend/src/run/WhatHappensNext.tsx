import { Card } from '../components/Card';
import { Steps } from '../components/Steps';
import { useRunContext } from './RunContext';
import { runSteps } from './runSteps';

/** The steps of the run of the screen, with the one it is at. */
export function WhatHappensNext() {
  const { run, events } = useRunContext();
  return (
    <Card title="What happens next">
      <Steps steps={runSteps(run, events)} />
    </Card>
  );
}
