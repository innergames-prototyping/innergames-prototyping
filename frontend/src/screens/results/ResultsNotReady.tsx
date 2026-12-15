import { ApiError } from '../../api/request';
import { describeError } from '../../api/errorWords';
import type { RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { WhatHappensNext } from '../../run/WhatHappensNext';
import { ResultCard } from './ResultCard';

type ResultsNotReadyProps = { run: RunStatus };

const PENDING_LABELS = ['Typical playtime', 'Ends in time', 'Verdict'];

/** The results of a run that is not done: still busy, or ended without a review. Issue #65. */
export function ResultsNotReady({ run }: ResultsNotReadyProps) {
  const words = describeError(new ApiError(404, 'no headline'), { call: 'result', run });
  // A run that ended has no simulation to wait for, so only a busy run shows the empty cards.
  const isBusy = run.state === 'running' || run.state === 'waiting';
  return (
    <div className="cols">
      <div className="stack">
        <CaveatBox
          title={words.title}
          actions={
            <ButtonLink to={paths.run(run.id)} variant="primary">
              Follow the run
            </ButtonLink>
          }
        >
          <p>{words.text}</p>
        </CaveatBox>
        {isBusy && (
          <div className="result-cards">
            {PENDING_LABELS.map((label) => (
              <ResultCard key={label} label={label} value={null} sub="after the simulation" />
            ))}
          </div>
        )}
      </div>
      <div className="stack">
        <WhatHappensNext />
      </div>
    </div>
  );
}
