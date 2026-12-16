import { useState } from 'react';
import type { ComponentsFile } from '../../api/types';
import * as step from './draftState';
import type { ComponentKind } from './fieldWords';
import type { PieceForm } from './pieceForm';
import type { PieceDraft } from './piecesDraft';

/** The designer's corrections at checkpoint A. They stay when the view changes. */
export type CheckpointDraft = {
  pieces: PieceDraft[];
  /** The pieces with the inputs of the open piece in them, when those inputs are right. */
  preview: { pieces: PieceDraft[]; hasWrongInput: boolean };
  rules: string;
  editing: step.Editing | null;
  startEditing: (key: string) => void;
  changeForm: (form: PieceForm) => void;
  /** Takes the inputs into the piece. Returns the pieces, or null when an input is wrong. */
  finishEditing: () => PieceDraft[] | null;
  addPiece: (kind: ComponentKind) => void;
  removePiece: (key: string) => void;
  changeRules: (rules: string) => void;
  undo: () => void;
};

export function useCheckpointDraft(file: ComponentsFile, originalRules: string): CheckpointDraft {
  const [state, setState] = useState(() => step.startDraft(file, originalRules));
  const previewed = step.finishEditing(state, file);
  return {
    pieces: state.pieces,
    preview: { pieces: previewed.pieces, hasWrongInput: previewed.editing !== null },
    rules: state.rules,
    editing: state.editing,
    startEditing: (key) => setState(step.startEditing(state, file, key)),
    changeForm: (form) => {
      setState((before) =>
        before.editing ? { ...before, editing: { ...before.editing, form } } : before,
      );
    },
    finishEditing: () => {
      const next = step.finishEditing(state, file);
      setState(next);
      return next.editing ? null : next.pieces;
    },
    addPiece: (kind) => setState(step.addPiece(state, file, kind)),
    removePiece: (key) => setState(step.removePiece(state, key)),
    changeRules: (rules) => setState((before) => ({ ...before, rules })),
    undo: () => setState(step.startDraft(file, originalRules)),
  };
}
