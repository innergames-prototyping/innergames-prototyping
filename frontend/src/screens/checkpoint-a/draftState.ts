/** The steps of the designer's corrections at checkpoint A, as functions from one state to the next. */
import type { ComponentsFile } from '../../api/types';
import type { ComponentKind } from './fieldWords';
import { fromForm, newPiece, toForm, type PieceForm } from './pieceForm';
import { startPieces, type PieceDraft } from './piecesDraft';

/** The piece the designer edits, with what is wrong with its inputs after "Done". */
export type Editing = { key: string; form: PieceForm; problems: string[] };

export type DraftState = {
  pieces: PieceDraft[];
  rules: string;
  editing: Editing | null;
  /** How many pieces were added, for the key of the next one. */
  added: number;
};

export function startDraft(file: ComponentsFile, rules: string): DraftState {
  return { pieces: startPieces(file), rules, editing: null, added: 0 };
}

/** Takes the inputs of the piece being edited into it. With a wrong input it stays open. */
export function finishEditing(state: DraftState, file: ComponentsFile): DraftState {
  const { editing } = state;
  const piece = state.pieces.find((draft) => draft.key === editing?.key);
  if (!editing || !piece?.current) return { ...state, editing: null };
  const result = fromForm(editing.form, piece.current, kindOf(file, piece.current.kind));
  if (result.piece === null)
    return { ...state, editing: { ...editing, problems: result.problems } };
  const corrected = { ...piece, current: result.piece };
  return {
    ...state,
    pieces: state.pieces.map((draft) => (draft.key === piece.key ? corrected : draft)),
    editing: null,
  };
}

/** Opens a piece for editing, after the one that was open. */
export function startEditing(state: DraftState, file: ComponentsFile, key: string): DraftState {
  const finished = finishEditing(state, file);
  const piece = finished.pieces.find((draft) => draft.key === key)?.current;
  if (finished.editing || !piece) return finished;
  const form = toForm(piece, kindOf(file, piece.kind));
  return { ...finished, editing: { key, form, problems: [] } };
}

/** Adds a piece of a kind and opens it for editing. */
export function addPiece(state: DraftState, file: ComponentsFile, kind: ComponentKind): DraftState {
  const finished = finishEditing(state, file);
  if (finished.editing) return finished;
  const piece = newPiece(kind);
  const key = `added-${String(state.added)}`;
  return {
    ...finished,
    pieces: [...finished.pieces, { key, original: null, current: piece }],
    editing: { key, form: toForm(piece, kind), problems: [] },
    added: state.added + 1,
  };
}

/** Removes a piece. An added piece goes; a piece of the reading stays as removed. */
export function removePiece(state: DraftState, key: string): DraftState {
  const pieces = state.pieces.flatMap((draft) => {
    if (draft.key !== key) return [draft];
    return draft.original === null ? [] : [{ ...draft, current: null }];
  });
  return { ...state, pieces, editing: null };
}

function kindOf(file: ComponentsFile, id: string): ComponentKind | undefined {
  return file.component_kinds.find((kind) => kind.id === id);
}
