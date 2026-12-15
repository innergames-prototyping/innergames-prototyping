import { describeError } from '../../api/errorWords';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { CaveatBox } from '../../components/CaveatBox';
import { ErrorState } from '../../components/ErrorState';
import type { Sending } from './useContinue';

type ChangesCardProps = { changes: string[]; sending: Sending; onUndo: () => void };

/** What the designer changed, and the one button that lets the run go on. */
export function ChangesCard({ changes, sending, onUndo }: ChangesCardProps) {
  const hasChanges = changes.length > 0;
  return (
    <Card title="Your changes">
      {hasChanges ? (
        <ul className="dot-list">
          {changes.map((change, index) => (
            <li key={index}>{change}</li>
          ))}
        </ul>
      ) : (
        <p className="small muted">None. Continue uses the pieces and rules text as they are.</p>
      )}
      {sending.problems.length > 0 && (
        <CaveatBox title="Correct this first" isAlert className="mt-4">
          <ul className="problems">
            {sending.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </CaveatBox>
      )}
      {sending.error !== null && (
        <div className="mt-4">
          <ErrorState words={describeError(sending.error, { call: 'continue' })} />
        </div>
      )}
      <div className="stack gap-2 mt-4">
        <Button variant="primary" disabled={sending.isSending} onClick={() => void sending.send()}>
          {hasChanges ? 'Send corrections and continue' : 'Continue'}
        </Button>
        {hasChanges && (
          <Button disabled={sending.isSending} onClick={onUndo}>
            Undo my changes
          </Button>
        )}
      </div>
    </Card>
  );
}
