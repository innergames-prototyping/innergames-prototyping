import type { ActivityFeed } from '../../api/types';
import { Button } from '../../components/Button';
import { Chip } from '../../components/Chip';
import { formatFieldValue, type Component, type ComponentKind } from './fieldWords';
import type { PieceDraft } from './piecesDraft';
import { designOf, isDisputed } from './readingLinks';
import { Thumb } from './Thumb';

type PieceRowProps = {
  draft: PieceDraft & { current: Component };
  kind: ComponentKind;
  feed: ActivityFeed | null;
  onEdit: () => void;
};

/** One entry of the component file, as read; a corrected value shows what it was. */
export function PieceRow({ draft, kind, feed, onEdit }: PieceRowProps) {
  const { current, original } = draft;
  const design = designOf(feed, original ?? current);
  const was = (read: (piece: Component) => string) => (original ? read(original) : null);
  return (
    <tr>
      <td>
        <Thumb image={design?.image ?? null} />
      </td>
      <td>
        <Changed now={current.title ?? ''} was={was((piece) => piece.title ?? '')} />
        {isDisputed(feed, design) && <Chip variant="strong">Readers disagreed</Chip>}
        {original === null && <Chip>Added</Chip>}
      </td>
      {(kind.fields ?? []).map((field) => {
        const read = (piece: Component) => formatFieldValue(piece.fields?.[field.name]);
        return (
          <td key={field.name}>
            <Changed now={read(current)} was={was(read)} />
          </td>
        );
      })}
      <td className="num">
        <Changed now={String(current.count)} was={was((piece) => String(piece.count))} />
      </td>
      <td>
        <Button
          isSmall
          variant="quiet"
          onClick={onEdit}
          aria-label={`Edit ${current.title ?? kind.name}`}
        >
          Edit
        </Button>
      </td>
    </tr>
  );
}

/** A value; when the designer changed it, with the value the reading gave. */
function Changed({ now, was }: { now: string; was: string | null }) {
  if (was === null || was === now) return <>{now}</>;
  return <Chip>{`${now || 'none'}, was ${was || 'none'}`}</Chip>;
}
