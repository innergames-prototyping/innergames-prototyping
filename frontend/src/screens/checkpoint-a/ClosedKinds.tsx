import type { ActivityFeed } from '../../api/types';
import { Button } from '../../components/Button';
import { type Component, type ComponentKind } from './fieldWords';
import { Thumb } from './Thumb';
import { formatCountOf } from '../../format/format';

type ClosedKindsProps = {
  kinds: ComponentKind[];
  pieces: Component[];
  feed: ActivityFeed | null;
  onOpen: (kind: ComponentKind) => void;
};

/** The kinds that are not open, one line each with their count. */
export function ClosedKinds({ kinds, pieces, feed, onOpen }: ClosedKindsProps) {
  return (
    <section className="card" aria-label="Other kinds of piece">
      <ul className="list">
        {kinds.map((kind) => {
          const ofKind = pieces.filter((piece) => piece.kind === kind.id);
          const total = ofKind.reduce((sum, piece) => sum + piece.count, 0);
          const image = feed?.kinds.find((found) => found.id === kind.id)?.image ?? null;
          return (
            <li key={kind.id} className="row nowrap">
              <Thumb image={image} />
              <span className="grow strong">{kind.name}</span>
              <span className="muted small">
                {formatCountOf(total, 'piece')} in{' '}
                {formatCountOf(ofKind.length, 'entry', 'entries')}
              </span>
              <Button
                isSmall
                variant="quiet"
                onClick={() => onOpen(kind)}
                aria-label={`Open ${kind.name}`}
              >
                Open
              </Button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
