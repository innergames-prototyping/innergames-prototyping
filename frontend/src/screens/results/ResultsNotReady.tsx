import { ApiError } from '../../api/request';
import { describeError } from '../../api/errorWords';
import type { RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { WhatHappensNext } from '../../run/WhatHappensNext';

type ResultsNotReadyProps = { run: RunStatus };

/** The results of a run that is not done: still busy, or ended without a review. Issue #65. */
export function ResultsNotReady({ run }: ResultsNotReadyProps) {
  const words = describeError(new ApiError(404, 'no headline'), { call: 'result', run });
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
      </div>
      <div className="stack">
        <WhatHappensNext />
      </div>
    </div>
  );
}
