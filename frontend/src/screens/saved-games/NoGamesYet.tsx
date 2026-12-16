import { Link } from 'react-router';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { Card } from '../../components/Card';
import { Steps } from '../../components/Steps';
import { ACCEPTED_LONG, ACCEPTED_SHORT } from '../import/acceptedFiles';

const STEPS = [
  { label: 'Add the game files' },
  { label: 'The group tools prepare a run' },
  { label: 'Read the playtime review' },
];

const REVIEW_SHOWS = [
  'Typical playtime per player count',
  'Chance of finishing inside one lesson',
  'The assumptions behind the estimate',
  'A comparison between game variants',
];

/** Saved games before the first run: everything leads to Import a game. */
export function NoGamesYet() {
  return (
    <div className="cols">
      <div className="stack">
        {/* The same way in as "Choose files", for the pointer: the keyboard skips it. */}
        <Link to={paths.importGame} className="dropzone saved-games-start" tabIndex={-1}>
          <span className="thumb" aria-hidden="true" />
          <span className="dropzone-title">Add your first game</span>
          <span className="muted">{ACCEPTED_SHORT}</span>
        </Link>
        <div className="row">
          <ButtonLink variant="primary" to={paths.importGame}>
            Choose files
          </ButtonLink>
          <span className="muted">on the Import a game screen</span>
        </div>
        <Card isCompact>
          <p className="strong">What you can import</p>
          <p className="muted">{ACCEPTED_LONG}</p>
        </Card>
      </div>
      <div className="stack">
        <Card title="What happens after import">
          <Steps steps={STEPS} variant="yellow" />
        </Card>
        <Card title="What the review shows">
          <ul className="muted list gap-2">
            {REVIEW_SHOWS.map((line) => (
              <li key={line}>- {line}</li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
