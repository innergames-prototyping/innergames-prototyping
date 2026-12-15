import type { Kind } from '../../api/types';
import { Card } from '../../components/Card';
import { usePictureUrl } from './pictureRun';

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
