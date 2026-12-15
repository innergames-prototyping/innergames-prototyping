import { useState } from 'react';
import { describeError } from '../api/errorWords';
import { cancelRun } from '../api/runs';
import { usePost } from '../api/usePost';
import type { RunStatus } from '../api/types';
import { formatCost } from '../format/format';
import { hasReading } from '../run/runFacts';
import { Button } from './Button';
import { Dialog } from './Dialog';

/** `readersCost` is the figure the status card shows, so the two never disagree. */
type StopRunButtonProps = { run: RunStatus; readersCost: number | null; onStopped: () => void };

/** "Stop the run", with a question that says what is kept. */
export function StopRunButton({ run, readersCost, onStopped }: StopRunButtonProps) {
  const [isAsking, setIsAsking] = useState(false);
  return (
    <>
      <Button onClick={() => setIsAsking(true)}>Stop the run</Button>
      {isAsking && (
        <StopDialog
          run={run}
          readersCost={readersCost}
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

function StopDialog({ run, readersCost, onClose, onStopped }: StopDialogProps) {
  const post = usePost();
  const words = post.error === null ? null : describeError(post.error);

  const stop = async () => {
    if ((await post.send(() => cancelRun(run.id))) !== undefined) onStopped();
  };
  return (
    <Dialog
      title="Stop this run?"
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Keep running</Button>
          <Button variant="primary" disabled={post.isBusy} onClick={() => void stop()}>
            Stop the run
          </Button>
        </>
      }
    >
      <p>{whatIsKept(run, readersCost)}</p>
      {words && (
        <p className="alert-text mt-2" role="alert">
          {words.title}. {words.text}
        </p>
      )}
    </Dialog>
  );
}

/** What the cancel keeps, in the terms of the endings. */
function whatIsKept(run: RunStatus, readersCost: number | null): string {
  if (hasReading(run)) {
    const simulation = run.phase === 'analysis' ? ' The simulation so far is not kept.' : '';
    return `The reading of your files is kept: you can simulate the game again later without reading the files again.${simulation}`;
  }
  const cost =
    readersCost === null ? '' : ` The readers have cost ${formatCost(readersCost)} so far.`;
  return `What has been read so far is not kept. To try again you add the files again, and the reading starts over.${cost}`;
}
