import { classNames } from '../../components/classNames';
import { usePictureUrl } from './pictureRun';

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
