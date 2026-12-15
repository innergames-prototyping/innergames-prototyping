import type { Design } from '../../api/types';
import { classNames } from '../../components/classNames';
import { usePictureUrl } from './pictureRun';

/** How a design looks in the grid for each outcome of its reads. */
const STATE_CLASS: Record<Design['state'], string | undefined> = {
  agree: undefined,
  again: 'is-second',
  disagree: 'is-flagged',
  unread: 'is-waiting',
};

type PieceProps = {
  image: string | null;
  caption?: string;
  /** For a picture without a caption. */
  alt?: string;
  count?: number | null;
  className?: string;
};

/** One picture of the game: a piece, a page or a rules block. */
export function Piece({ image, caption, alt = '', count, className }: PieceProps) {
  const url = usePictureUrl();
  return (
    <figure className={classNames('piece', className)}>
      {image === null ? (
        <div className="piece-blank" />
      ) : (
        <img src={url(image)} alt={alt} loading="lazy" />
      )}
      {count != null && count > 1 && <span className="count">×{count}</span>}
      {caption !== undefined && <figcaption title={caption}>{caption}</figcaption>}
    </figure>
  );
}

type DesignGridProps = {
  designs: Design[];
  /** Mark each design with the outcome of its reads. */
  withOutcome?: boolean;
  /** Show the number of copies of each design. */
  withCount?: boolean;
  /** Show this many, and the number of the others. */
  limit?: number;
};

/** The designs of the game as a grid of pictures. */
export function DesignGrid({ designs, withOutcome, withCount, limit }: DesignGridProps) {
  const shown = limit === undefined ? designs : designs.slice(0, limit);
  const more = designs.length - shown.length;
  return (
    <>
      <div className="pieces">
        {shown.map((design) => (
          <Piece
            key={design.id}
            image={design.image}
            caption={design.title ?? (withOutcome ? 'Not read yet' : undefined)}
            count={withCount ? design.copies : undefined}
            className={withOutcome ? STATE_CLASS[design.state] : undefined}
          />
        ))}
      </div>
      {more > 0 && (
        <p className="small muted">
          and {more} more {more === 1 ? 'design' : 'designs'}
        </p>
      )}
    </>
  );
}

/** What the borders of the pieces in the grid of reads mean. */
export function OutcomeKey() {
  return (
    <div className="key">
      <span>
        <i />
        Readers agree
      </span>
      <span>
        <i className="is-second" />
        Read again
      </span>
      <span>
        <i className="is-flagged" />
        Readers disagree
      </span>
      <span>
        <i className="is-waiting" />
        Not read yet
      </span>
    </div>
  );
}
