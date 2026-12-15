import { Fragment } from 'react';
import type { Kind, RunEvent, RunStatus } from '../../api/types';
import { Card } from '../../components/Card';
import { CaveatBox } from '../../components/CaveatBox';
import { Steps } from '../../components/Steps';
import { runSteps } from '../../run/runSteps';
import { ActorLabel, type Actor } from './LogItem';
import { usePictureUrl } from './pictureRun';

type StepsCardProps = { run: RunStatus; events: RunEvent[] };

/** The steps of the run, with the one it is at. */
export function StepsCard({ run, events }: StepsCardProps) {
  return (
    <Card title="What happens next">
      <Steps steps={runSteps(run, events)} />
    </Card>
  );
}

/** The kinds of piece the reading found, with how many of each. */
export function FoundSoFar({ kinds }: { kinds: Kind[] }) {
  const url = usePictureUrl();
  return (
    <Card title="Found so far">
      <ul className="list">
        {kinds.map((kind) => (
          <li key={kind.id} className="row nowrap">
            <span className="thumb thumb-list">
              {kind.image !== null && <img src={url(kind.image)} alt="" loading="lazy" />}
            </span>
            <span className="grow">{kind.name}</span>
            {kind.copies > 0 || kind.in_rules === null ? (
              <span className="num strong">{kind.copies}</span>
            ) : (
              <span className="small muted">{kind.in_rules} in the rules</span>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

const READING_ACTORS: [Actor, string][] = [
  ['ai', 'One AI leads: it cuts, sorts and checks.'],
  ['readers', 'Small AI calls, each reads one piece or rules block.'],
  ['tool', 'The program the AI runs.'],
];

const ANALYSIS_ACTORS: [Actor, string][] = [
  ['ai', 'One AI writes the game as a program and plays it many times.'],
  ['tool', 'The commands it runs.'],
];

/** Who the labels of the Logbook stand for, in the reading or in the analysis. */
export function WhoDoesWhat({ isReading }: { isReading: boolean }) {
  return (
    <Card title="Who does what">
      <dl className="legend">
        {(isReading ? READING_ACTORS : ANALYSIS_ACTORS).map(([actor, words]) => (
          <Fragment key={actor}>
            <dt>
              <ActorLabel actor={actor} />
            </dt>
            <dd className="small muted">{words}</dd>
          </Fragment>
        ))}
      </dl>
    </Card>
  );
}

/** Where the time left comes from. */
export function HowSure({ basis }: { basis: string }) {
  return (
    <CaveatBox title="How sure is this">
      <p>{basis}</p>
    </CaveatBox>
  );
}
