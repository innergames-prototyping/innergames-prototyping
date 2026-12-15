/** Sample answers for the checkpoint B tests. The texts are made up. */
import type { MissingNumbersResult } from '../api/types';
import type { DurationRow } from '../screens/checkpoint-b/durations';
import { RUN_ID } from './samples';

/** A duration row of `missing-numbers`. Give what differs. */
export function durationRow(changes: Partial<DurationRow> = {}): DurationRow {
  const values = { low_s: 10, typical_s: 20, high_s: 40 };
  return {
    id: 'move',
    category: 'move',
    per: 'event',
    in_play: true,
    ...values,
    value_source: 'assumed',
    assumed: values,
    note: null,
    ...changes,
  };
}

/** The durations of the recorded run: setup, and a move with its steps. */
export const sampleMissingNumbers: MissingNumbersResult = {
  schema_version: 1,
  run_id: RUN_ID,
  rows: [
    durationRow({
      id: 'set_up',
      category: 'setup',
      in_play: false,
      low_s: 300,
      typical_s: 480,
      high_s: 720,
    }),
    durationRow({ id: 'move', category: 'move' }),
    durationRow({ id: 'move_step', category: 'move', per: 'step' }),
  ],
  scale_factors: { low: 1, typical: 1, high: 1 },
  timings_file: null,
};

/** A rules dossier with its readings as a table, as the fixture run has it. */
export const sampleDossier = `# D01 Rules dossier

## Turn structure

Each turn has a move, a play and a monster phase.

## Readings of unclear rules

| Id | Question | Reading used | Tag |
|----|----------|--------------|-----|
| I1 | Does a tile turned face up stop the move? | No, the hero moves on | L |
| I2 | Can two heroes stand on one tile? | Yes | G |
`;
