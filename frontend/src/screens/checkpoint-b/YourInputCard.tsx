import { describeError } from '../../api/errorWords';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { ErrorState } from '../../components/ErrorState';
import type { SteeringForm } from './useSteering';

type YourInputCardProps = {
  /** What the designer gave, a line each. */
  lines: string[];
  form: SteeringForm;
};

/** What goes into the simulation, and the button that starts it. */
export function YourInputCard({ lines, form }: YourInputCardProps) {
  const { errors, sending, start } = form;
  const hasErrors = Object.keys(errors).length > 0;
  return (
    <>
      <Card title="Your input">
        {lines.length > 0 && (
          <ul className="dot-list">
            {lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        )}
        <div className="stack gap-2 mt-4">
          <Button variant="primary" disabled={sending.status === 'sending'} onClick={start}>
            Start the simulation
          </Button>
          <div aria-live="polite">
            {hasErrors && (
              <p className="small alert-text">
                Some numbers can't be used: see the note under each. Nothing was sent.
              </p>
            )}
          </div>
          <p className="small muted">
            With nothing filled in, the simulation starts with the assumed durations.
          </p>
        </div>
      </Card>
      {sending.status === 'failed' && (
        <ErrorState words={describeError(sending.error, { call: 'continue' })} />
      )}
    </>
  );
}
