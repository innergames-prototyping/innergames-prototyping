import { describe, expect, it } from 'vitest';
import { readInterpretations } from './interpretations';
import { sampleDossier } from './sampleCheckpointB';

describe('readInterpretations', () => {
  it('reads a table with the question and the reading used', () => {
    expect(readInterpretations(sampleDossier)).toEqual([
      {
        id: 'I1',
        text: 'Does a tile turned face up stop the move?',
        reading: 'No, the hero moves on',
      },
      { id: 'I2', text: 'Can two heroes stand on one tile?', reading: 'Yes' },
    ]);
  });

  it('reads list lines, without their tag', () => {
    const dossier = `## Where the rules leave a choice

- I1. Monsters pick up dropped scrap. [L]
- **I2**: A round ends after every player has had a turn. [L]
1. I10) Exit bonus: once per game.
`;

    expect(readInterpretations(dossier)).toEqual([
      { id: 'I1', text: 'Monsters pick up dropped scrap.' },
      { id: 'I2', text: 'A round ends after every player has had a turn.' },
      { id: 'I10', text: 'Exit bonus: once per game.' },
    ]);
  });

  it('reads a table without a question column as the text of its other cells', () => {
    const dossier = `| Id | Reading | Tag |
|---|---|---|
| I1 | Monsters pick up dropped scrap | [L] |
`;

    expect(readInterpretations(dossier)).toEqual([
      { id: 'I1', text: 'Monsters pick up dropped scrap' },
    ]);
  });

  it('gives each id once and skips text that only names one', () => {
    const dossier = `I1 and I2 are tested in D8.

- I1. Monsters pick up dropped scrap. [L]
- I1. Monsters pick up dropped scrap. [L]
`;

    expect(readInterpretations(dossier)).toEqual([
      { id: 'I1', text: 'Monsters pick up dropped scrap.' },
    ]);
  });

  it('gives nothing for a dossier without readings', () => {
    expect(readInterpretations('# D01\n\nNo choices were needed.')).toEqual([]);
  });
});
