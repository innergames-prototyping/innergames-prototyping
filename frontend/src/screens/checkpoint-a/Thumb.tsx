import { fileUrl } from '../../api/runs';
import { useRunContext } from '../../run/RunContext';

/** A small picture of a piece or a page from the reading. Empty when the reading has none. */
export function Thumb({ image }: { image: string | null }) {
  const { run } = useRunContext();
  return (
    <span className="thumb thumb-list">
      {image !== null && <img src={fileUrl(run.id, image)} alt="" loading="lazy" />}
    </span>
  );
}
