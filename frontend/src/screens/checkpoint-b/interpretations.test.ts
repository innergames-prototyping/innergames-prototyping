import { describe, expect, it } from 'vitest';
import { sampleDossier } from '../../test/sampleCheckpointB';
import { readInterpretations } from './interpretations';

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

  it('reads a bold topic after the id as the question, and the rest as the reading', () => {
    const dossier = `- **I1 [L] When the game ends.** After the last round card.
- **I2.** Monsters pick up dropped scrap. [G]
### I3 — Exit bonus once per game [L]
`;

    expect(readInterpretations(dossier)).toEqual([
      { id: 'I1', text: 'When the game ends.', reading: 'After the last round card.' },
      { id: 'I2', text: 'Monsters pick up dropped scrap.' },
      { id: 'I3', text: 'Exit bonus once per game' },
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

  it('skips a table that only refers to an id in a later column', () => {
    const dossier = `| Item | Effect | Reading |
|---|---|---|
| Lamp | Shows the next tile | I4 |

| Id | Topic | Reading used |
|---|---|---|
| I4 | What the lamp shows | One tile ahead |
`;

    expect(readInterpretations(dossier)).toEqual([
      { id: 'I4', text: 'What the lamp shows', reading: 'One tile ahead' },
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
