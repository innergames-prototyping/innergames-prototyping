import { describe, expect, it } from 'vitest';
import type { ComponentsFile } from '../../api/types';
import { fromForm, newPiece, toForm } from './pieceForm';
import {
  changedLineCount,
  correctedFile,
  describePieceChanges,
  isChanged,
  startPieces,
  type PieceDraft,
} from './piecesDraft';

const CARD = {
  id: 'room_card',
  name: 'Room Card',
  fields: [
    { name: 'card_type', type: 'enum' as const, enum_values: ['Trap', 'Exit'], description: '' },
    { name: 'value', type: 'integer' as const, description: '' },
    { name: 'ports', type: 'list' as const, description: '' },
  ],
};
const FIRE_EXIT = {
  kind: 'room_card',
  count: 1,
  title: 'Fire Exit Card',
  fields: { card_type: 'Exit', value: 3, ports: ['anchor', 4] },
};
const FILE: ComponentsFile = {
  game: { title: 'Harbour Run' },
  component_kinds: [CARD],
  components: [FIRE_EXIT],
};

describe('the form of a piece', () => {
  it('gives back the same piece when nothing is typed', () => {
    const result = fromForm(toForm(FIRE_EXIT, CARD), FIRE_EXIT, CARD);
    expect(result.piece).toEqual(FIRE_EXIT);
  });

  it('reads the count, a whole number, a list and an empty value', () => {
    const form = {
      title: ' Fire Exit ',
      count: '2',
      values: { card_type: '', value: '5', ports: 'anchor, 6' },
    };
    expect(fromForm(form, FIRE_EXIT, CARD).piece).toEqual({
      kind: 'room_card',
      title: 'Fire Exit',
      count: 2,
      fields: { card_type: null, value: 5, ports: ['anchor', 6] },
    });
  });

  it('says what is wrong with the count and a number', () => {
    const form = {
      title: '',
      count: '0',
      values: { card_type: 'Exit', value: 'three', ports: '' },
    };
    expect(fromForm(form, FIRE_EXIT, CARD).problems).toEqual([
      'The count must be a whole number, 1 or more.',
      'Value must be a whole number.',
    ]);
  });

  it('makes a new piece with count 1 and every field unknown', () => {
    expect(newPiece(CARD)).toEqual({
      kind: 'room_card',
      count: 1,
      fields: { card_type: null, value: null, ports: null },
    });
  });
});

describe('the corrections', () => {
  it('starts with the pieces as the reading delivered them', () => {
    expect(startPieces(FILE)).toEqual([
      { key: 'piece-0', original: FIRE_EXIT, current: FIRE_EXIT },
    ]);
  });

  it('lists each changed piece in one line, and leaves out what was typed back', () => {
    const fireExit: PieceDraft = { key: 'piece-0', original: FIRE_EXIT, current: FIRE_EXIT };
    const counted = { ...fireExit, current: { ...FIRE_EXIT, count: 2 } };
    const typedBack = { ...fireExit, current: { ...FIRE_EXIT } };
    const added = { key: 'new', original: null, current: newPiece(CARD) };
    const removed = { ...fireExit, current: null };

    expect(isChanged(typedBack)).toBe(false);
    expect(describePieceChanges(FILE, [counted, added])).toEqual([
      'Fire Exit Card: count 1 to 2',
      'A room card: added',
    ]);
    expect(describePieceChanges(FILE, [removed])).toEqual(['Fire Exit Card: removed']);
    expect(correctedFile(FILE, [removed, added]).components).toEqual([newPiece(CARD)]);
  });

  it('names a changed field and a value that is no longer known', () => {
    const fireExit: PieceDraft = { key: 'piece-0', original: FIRE_EXIT, current: FIRE_EXIT };
    const changed = {
      ...fireExit,
      current: { ...FIRE_EXIT, fields: { ...FIRE_EXIT.fields, card_type: null } },
    };
    expect(describePieceChanges(FILE, [changed])).toEqual([
      'Fire Exit Card: card type Exit to none',
    ]);
  });

  it('counts the lines of the rules text that changed', () => {
    const rules = 'one\ntwo\nthree\nfour';
    expect(changedLineCount(rules, rules)).toBe(0);
    expect(changedLineCount(rules, 'one\nTWO\nthree\nfour')).toBe(1);
    expect(changedLineCount(rules, 'one\ntwo\nnew\nthree\nfour')).toBe(1);
    expect(changedLineCount(rules, 'one\nfour')).toBe(2);
  });
});
