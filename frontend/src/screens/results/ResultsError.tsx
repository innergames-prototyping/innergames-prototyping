import { describeError } from '../../api/errorWords';
import type { RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorState } from '../../components/ErrorState';

type ResultsErrorProps = { run: RunStatus; error: unknown; onRetry: () => void };

/** The headline of a done run could not be loaded, as on "Results, error". */
export function ResultsError({ run, error, onRetry }: ResultsErrorProps) {
  return (
    <div className="cols">
      <div className="stack">
        <ErrorState
          words={describeError(error, { call: 'result', run })}
          onRetry={onRetry}
          actions={<ButtonLink to={paths.run(run.id)}>Follow the run</ButtonLink>}
        />
      </div>
      <div className="stack" />
    </div>
  );
}
