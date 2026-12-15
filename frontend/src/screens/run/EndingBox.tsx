import { useState } from 'react';
import { useNavigate } from 'react-router';
import { describeEnding, describeError } from '../../api/errorWords';
import { startAnalysis } from '../../api/runs';
import type { RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { ErrorState } from '../../components/ErrorState';
import { TechnicalDetail } from '../../components/TechnicalDetail';
import { hasReading } from '../../run/runFacts';

/**
 * How a failed, cancelled or interrupted run ended, and what is next: simulate again on its
 * reading when it is kept, else import the files again.
 */
export function EndingBox({ run }: { run: RunStatus }) {
  const ending = describeEnding(run);
  const { simulateAgain, isStarting, error } = useSimulateAgain(run);
  const main = hasReading(run) ? (
    <Button variant="primary" disabled={isStarting} onClick={() => void simulateAgain()}>
      Simulate again
    </Button>
  ) : (
    <ButtonLink variant="primary" to={paths.importGame}>
      Import the files again
    </ButtonLink>
  );
  return (
    <>
      <CaveatBox
        title={ending.title}
        isAlert
        actions={
          <>
            {main}
            <ButtonLink to={paths.savedGames}>Back to saved games</ButtonLink>
          </>
        }
      >
        <p>{ending.text}</p>
        {ending.detail ? (
          <div className="mt-2">
            <TechnicalDetail detail={ending.detail} />
          </div>
        ) : null}
      </CaveatBox>
      {error !== null && <ErrorState words={describeError(error, { call: 'startAnalysis' })} />}
    </>
  );
}

/** Starts the analysis again on the reading of `run`, and opens the new run. */
function useSimulateAgain(run: RunStatus) {
  const navigate = useNavigate();
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const simulateAgain = async () => {
    setIsStarting(true);
    setError(null);
    try {
      const started = await startAnalysis(run.id, run.verify.includes('B') ? ['B'] : []);
      void navigate(paths.run(started.id));
    } catch (caught) {
      setError(caught);
      setIsStarting(false);
    }
  };
  return { simulateAgain, isStarting, error };
}
