import { describeEnding } from '../../api/errorWords';
import { paths, pathForRun } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';
import { isEnded } from '../../run/runFacts';
import { useRunContext } from '../../run/RunContext';
import { WhatHappensNext } from '../../run/WhatHappensNext';

/** The progress of a run: the Logbook while it reads, its events while it simulates. Issue #138. */
export function RunScreen() {
  const { run, title } = useRunContext();
  const ending = run.state === 'done' || !isEnded(run) ? null : describeEnding(run);
  const next = pathForRun(run);
  return (
    <>
      <PageHeader title={title} subtitle={`This run is ${run.state}.`} />
      <div className="cols">
        <div className="stack">
          {ending && (
            <CaveatBox title={ending.title} isAlert>
              <p>{ending.text}</p>
            </CaveatBox>
          )}
          <Placeholder title="Logbook" issue="#138">
            <div className="row mt-3">
              {next !== paths.run(run.id) && (
                <ButtonLink to={next}>Open where it stands</ButtonLink>
              )}
              {isEnded(run) && <ButtonLink to={paths.replay(run.id)}>Replay</ButtonLink>}
            </div>
          </Placeholder>
        </div>
        <div className="stack">
          <WhatHappensNext />
        </div>
      </div>
    </>
  );
}
