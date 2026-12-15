import { useState } from 'react';
import type { ActivityFeed, ComponentsFile } from '../../api/types';
import { ClosedKinds } from './ClosedKinds';
import type { Component } from './fieldWords';
import { KindCard } from './KindCard';
import type { PieceDraft } from './piecesDraft';
import { designOf, isDisputed } from './readingLinks';
import type { CheckpointDraft } from './useCheckpointDraft';

/** Kinds open from the start: those the readers disagreed on first, then the first in the file. */
const KINDS_OPEN = 3;

type PiecesViewProps = { file: ComponentsFile; feed: ActivityFeed | null; draft: CheckpointDraft };

/** The pieces of the component file, by kind. */
export function PiecesView({ file, feed, draft }: PiecesViewProps) {
  const [openKinds, setOpenKinds] = useState(() => kindsToOpen(file, feed));
  const pieces = draft.pieces.filter(
    (piece): piece is PieceDraft & { current: Component } => piece.current !== null,
  );
  const kinds = file.component_kinds;
  const closed = kinds.filter((kind) => !openKinds.includes(kind.id));
  return (
    <>
      {openKinds.flatMap((id) => {
        const kind = kinds.find((found) => found.id === id);
        if (!kind) return [];
        const ofKind = pieces.filter((piece) => piece.current.kind === id);
        return [<KindCard key={id} kind={kind} pieces={ofKind} feed={feed} draft={draft} />];
      })}
      {closed.length > 0 && (
        <ClosedKinds
          kinds={closed}
          pieces={pieces.map((piece) => piece.current)}
          feed={feed}
          onOpen={(kind) => setOpenKinds((before) => [...before, kind.id])}
        />
      )}
    </>
  );
}

function kindsToOpen(file: ComponentsFile, feed: ActivityFeed | null): string[] {
  const ids = file.component_kinds.map((kind) => kind.id);
  const disputed = ids.filter((id) =>
    file.components.some((piece) => piece.kind === id && isDisputed(feed, designOf(feed, piece))),
  );
  const others = ids.filter((id) => !disputed.includes(id));
  return [...disputed, ...others.slice(0, Math.max(0, KINDS_OPEN - disputed.length))];
}
