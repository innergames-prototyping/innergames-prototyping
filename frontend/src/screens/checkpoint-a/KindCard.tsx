import { useState } from 'react';
import type { ActivityFeed } from '../../api/types';
import { Button } from '../../components/Button';
import { Table, type Column } from '../../components/Table';
import { fieldLabel, type Component, type ComponentKind } from './fieldWords';
import { PieceEditor } from './PieceEditor';
import { isChanged, type PieceDraft } from './piecesDraft';
import { PieceRow } from './PieceRow';
import { designOf, isDisputed } from './readingLinks';
import type { CheckpointDraft } from './useCheckpointDraft';
import { formatCountOf, plural } from '../../format/format';

type ShownPiece = PieceDraft & { current: Component };

/** Rows shown before "and N more". */
const ROWS_SHOWN = 5;

type KindCardProps = {
  kind: ComponentKind;
  pieces: ShownPiece[];
  feed: ActivityFeed | null;
  draft: CheckpointDraft;
};

/** One kind of piece: its fields as columns, a row per entry, and a way to add one. */
export function KindCard({ kind, pieces, feed, draft }: KindCardProps) {
  const [isAllShown, setIsAllShown] = useState(false);
  const editingKey = draft.editing?.key;
  const shown = pieces.filter(
    (piece, index) =>
      isAllShown || index < ROWS_SHOWN || piece.key === editingKey || needsLook(piece, feed),
  );
  const hidden = pieces.length - shown.length;
  return (
    <>
      <section className="card" aria-label={kind.name}>
        <KindHead kind={kind} pieces={pieces} onAdd={() => draft.addPiece(kind)} />
        {pieces.length === 0 ? (
          <p className="small muted">No pieces of this kind.</p>
        ) : (
          <Table columns={columnsOf(kind)}>
            {shown.map((piece) => (
              <KindRow key={piece.key} {...{ kind, piece, feed, draft }} />
            ))}
          </Table>
        )}
      </section>
      {hidden > 0 && (
        <button
          type="button"
          className="more-pieces small muted pull-up"
          onClick={() => setIsAllShown(true)}
        >
          and {hidden} more {plural(hidden, kind.name.toLowerCase())}
        </button>
      )}
    </>
  );
}

/** An added, changed or disputed piece stays in view, wherever it is in the file. */
function needsLook(piece: ShownPiece, feed: ActivityFeed | null): boolean {
  return isChanged(piece) || isDisputed(feed, designOf(feed, piece.original ?? piece.current));
}

function columnsOf(kind: ComponentKind): Column[] {
  return [
    { label: <span className="visually-hidden">Picture</span> },
    { label: 'Title' },
    ...(kind.fields ?? []).map((field) => ({ label: fieldLabel(field.name) })),
    { label: 'Count', isNumber: true },
    { label: <span className="visually-hidden">Change</span> },
  ];
}

type KindHeadProps = { kind: ComponentKind; pieces: { current: Component }[]; onAdd: () => void };

function KindHead({ kind, pieces, onAdd }: KindHeadProps) {
  const total = pieces.reduce((sum, piece) => sum + piece.current.count, 0);
  return (
    <div className="card-head">
      <div>
        <h2 className="card-title">{kind.name}</h2>
        <p className="small muted">
          {`${formatCountOf(total, 'piece')} in ${formatCountOf(pieces.length, 'entry', 'entries')}`}
          {` · back: ${kind.back ?? 'not printed'}`}
        </p>
      </div>
      <Button isSmall onClick={onAdd}>
        Add a piece
      </Button>
    </div>
  );
}

type KindRowProps = Omit<KindCardProps, 'pieces'> & { piece: KindCardProps['pieces'][number] };

/** A piece as read, or its inputs while the designer edits it. */
function KindRow({ kind, piece, feed, draft }: KindRowProps) {
  const { editing } = draft;
  if (editing?.key !== piece.key) {
    const onEdit = () => draft.startEditing(piece.key);
    return <PieceRow draft={piece} kind={kind} feed={feed} onEdit={onEdit} />;
  }
  const image = designOf(feed, piece.original ?? piece.current)?.image ?? null;
  const actions = {
    change: draft.changeForm,
    done: () => void draft.finishEditing(),
    remove: () => draft.removePiece(piece.key),
  };
  return <PieceEditor {...{ editing, kind, image, actions }} />;
}
