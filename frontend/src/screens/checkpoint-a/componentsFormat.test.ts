import { describe, expect, it } from 'vitest';
import type { ComponentsFile } from '../../api/types';
import { sampleComponents } from '../../test/samples';
import { checkComponentsFile, cleanComponentsFile } from './componentsFormat';

const recorded = sampleComponents.components;

function withPiece(piece: object): object {
  return { ...recorded, components: [...recorded.components, piece] };
}

describe('checkComponentsFile', () => {
  it('accepts the recorded component file', () => {
    expect(checkComponentsFile(cleanComponentsFile(recorded))).toEqual([]);
  });

  it('names the piece whose count is not a whole number of 1 or more', () => {
    expect(checkComponentsFile(withPiece({ kind: 'room_card', title: 'Trap', count: 0 }))).toEqual([
      'Trap: the count must be a whole number, 1 or more.',
    ]);
    expect(checkComponentsFile(withPiece({ kind: 'room_card', count: 1.5 }))).toEqual([
      `Room Card ${String(recorded.components.length + 1)}: the count must be a whole number, 1 or more.`,
    ]);
  });

  it('refuses a kind that is not declared, and a field the kind does not have', () => {
    expect(checkComponentsFile(withPiece({ kind: 'spaceship', title: 'Ship', count: 1 }))).toEqual([
      'Ship: its kind "spaceship" is not in the file.',
    ]);
    const piece = { kind: 'room_card', title: 'Trap', count: 1, fields: { colour: 'red' } };
    expect(checkComponentsFile(withPiece(piece))).toEqual([
      'Trap: "Colour" is not a field of Room Card.',
    ]);
  });

  it('checks a value against the type of its field', () => {
    const piece = { kind: 'room_card', title: 'Trap', count: 1, fields: { card_type: 'Boat' } };
    const [problem] = checkComponentsFile(withPiece(piece));
    expect(problem).toMatch(/^Trap: "Card type" must be one of: Monster Card, /);
    const unknown = { kind: 'room_card', title: 'Trap', count: 1, fields: { card_type: null } };
    expect(checkComponentsFile(withPiece(unknown))).toEqual([]);
  });

  it('refuses keys the format does not have, and a file without kinds', () => {
    expect(checkComponentsFile(withPiece({ kind: 'coin', count: 1, colour: 'gold' }))).toEqual([
      expect.stringContaining('"colour" is not part of the format.'),
    ]);
    expect(checkComponentsFile({ ...recorded, component_kinds: [], components: [] })).toEqual([
      'The file needs at least one kind of piece.',
    ]);
    expect(checkComponentsFile([])).toEqual(['The component file is not a JSON object.']);
  });
});

describe('cleanComponentsFile', () => {
  it('leaves out optional keys that are null, but keeps a null value of a field', () => {
    const file: ComponentsFile = {
      game: { title: 'Harbour Run', credits: null },
      component_kinds: [{ id: 'card', name: 'Card', fields: null, back: null }],
      components: [
        { kind: 'card', count: 2, title: null, fields: { value: null }, text: null, back: null },
      ],
    };
    expect(cleanComponentsFile(file)).toEqual({
      game: { title: 'Harbour Run' },
      component_kinds: [{ id: 'card', name: 'Card' }],
      components: [{ kind: 'card', count: 2, fields: { value: null } }],
    });
  });
});
