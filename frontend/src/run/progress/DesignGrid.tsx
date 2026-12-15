import type { Design } from '../../api/types';
import { Piece } from './Piece';
import { plural } from '../../format/format';

/** How a design looks in the grid for each outcome of its reads. */
const STATE_CLASS: Record<Design['state'], string | undefined> = {
  agree: undefined,
  again: 'is-second',
  disagree: 'is-flagged',
  unread: 'is-waiting',
};

type DesignGridProps = {
  designs: Design[];
  /** Mark each design with the outcome of its reads. */
  shouldShowOutcome?: boolean;
  /** Show the number of copies of each design. */
  shouldShowCount?: boolean;
  /** Show this many, and the number of the others. */
  limit?: number;
};

/** The designs of the game as a grid of pictures. */
export function DesignGrid({
  designs,
  shouldShowOutcome,
  shouldShowCount,
  limit,
}: DesignGridProps) {
  const shown = limit === undefined ? designs : designs.slice(0, limit);
  const more = designs.length - shown.length;
  return (
    <>
      <div className="pieces">
        {shown.map((design) => (
          <Piece
            key={design.id}
            image={design.image}
            caption={design.title ?? (shouldShowOutcome ? 'Not read yet' : undefined)}
            count={shouldShowCount ? design.copies : undefined}
            className={shouldShowOutcome ? STATE_CLASS[design.state] : undefined}
          />
        ))}
      </div>
      {more > 0 && (
        <p className="small muted">
          and {more} more {plural(more, 'design')}
        </p>
      )}
    </>
  );
}
