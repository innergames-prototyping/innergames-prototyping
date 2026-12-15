import { useState } from 'react';
import { describeError } from '../../api/errorWords';
import { cancelRun } from '../../api/runs';
import type { RunStatus } from '../../api/types';
import { Button } from '../../components/Button';
import { Dialog } from '../../components/Dialog';
import { formatCost } from '../../format/format';
import { hasReading } from '../../run/runFacts';

type StopRunButtonProps = { run: RunStatus; onStopped: () => void };

/** "Stop the run", with a question that says what is kept. */
export function StopRunButton({ run, onStopped }: StopRunButtonProps) {
  const [isAsking, setIsAsking] = useState(false);
  return (
    <>
      <Button onClick={() => setIsAsking(true)}>Stop the run</Button>
      {isAsking && (
        <StopDialog
          run={run}
          onClose={() => setIsAsking(false)}
          onStopped={() => {
            setIsAsking(false);
            onStopped();
          }}
        />
      )}
    </>
  );
}

type StopDialogProps = StopRunButtonProps & { onClose: () => void };

function StopDialog({ run, onClose, onStopped }: StopDialogProps) {
  const [isStopping, setIsStopping] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const words = error === null ? null : describeError(error);

  const stop = async () => {
    setIsStopping(true);
    try {
      await cancelRun(run.id);
      onStopped();
    } catch (caught) {
      setError(caught);
      setIsStopping(false);
    }
  };
  return (
    <Dialog
      title="Stop this run?"
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Keep running</Button>
          <Button variant="primary" disabled={isStopping} onClick={() => void stop()}>
            Stop the run
          </Button>
        </>
      }
    >
      <p>{whatIsKept(run)}</p>
      {words && (
        <p className="alert-text mt-2" role="alert">
          {words.title}. {words.text}
        </p>
      )}
    </Dialog>
  );
}

/** What the cancel keeps, in the terms of the endings. */
function whatIsKept(run: RunStatus): string {
  if (hasReading(run)) {
    const simulation = run.phase === 'analysis' ? ' The simulation so far is not kept.' : '';
    return `The reading of your files is kept: you can simulate the game again later without reading the files again.${simulation}`;
  }
  const cost =
    run.reads_cost_usd === null
      ? ''
      : ` The readers have cost ${formatCost(run.reads_cost_usd)} so far.`;
  return `What has been read so far is not kept. To try again you add the files again, and the reading starts over.${cost}`;
}
