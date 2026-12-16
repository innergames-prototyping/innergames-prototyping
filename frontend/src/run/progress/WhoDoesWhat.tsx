import { Fragment } from 'react';
import { Card } from '../../components/Card';
import { ActorLabel, type Actor } from './ActorLabel';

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
