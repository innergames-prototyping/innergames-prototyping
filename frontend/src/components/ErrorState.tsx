import type { ReactNode } from 'react';
import type { ErrorWords } from '../api/errorWords';
import { Button } from './Button';
import { CaveatBox } from './CaveatBox';
import { TechnicalDetail } from './TechnicalDetail';

type ErrorStateProps = {
  /** From `describeError`: also the words for a backend that does not answer. */
  words: ErrorWords;
  /** Shows "Try again" as the main action. */
  onRetry?: () => void;
  /** More buttons after "Try again". */
  actions?: ReactNode;
};

/** Why something could not be shown, and what the designer can do. */
export function ErrorState({ words, onRetry, actions }: ErrorStateProps) {
  const hasActions = onRetry !== undefined || actions !== undefined;
  return (
    <CaveatBox
      title={words.title}
      isAlert
      actions={
        hasActions ? (
          <>
            {onRetry && (
              <Button variant="primary" onClick={onRetry}>
                Try again
              </Button>
            )}
            {actions}
          </>
        ) : undefined
      }
    >
      <p>{words.text}</p>
      {words.items && (
        <ul className="dot-list mt-2">
          {words.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      {words.detail ? (
        <div className="mt-2">
          <TechnicalDetail detail={words.detail} />
        </div>
      ) : null}
    </CaveatBox>
  );
}
