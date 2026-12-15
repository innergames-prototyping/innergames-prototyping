import { describe, expect, it } from 'vitest';
import { roundChapters, roundHeading, shownLine } from './logbook';
import {
  atMinute,
  sampleActivity,
  sampleEntry,
  sampleRounds,
} from '../../screens/run/sampleActivity';

describe('the chapters of the Logbook', () => {
  it('have the rounds that began, newest first', () => {
    const chapters = roundChapters(sampleActivity());

    expect(chapters.map((chapter) => roundHeading(chapter.round))).toEqual([
      'Reading every piece',
      'Cutting out the pieces',
      'Looking through your files',
    ]);
  });

  it('turn the reads into one line for the designs and one for the rules blocks', () => {
    const [reading] = roundChapters(sampleActivity());

    expect(reading?.lines.map((line) => line.type)).toEqual(['designs', 'regions', 'entry']);
    const designs = reading?.lines[0];
    expect(designs?.type === 'designs' && designs.readCount).toBe(2);
    expect(designs?.at).toBe(atMinute(13));
  });

  it('put a settled flag in the round it was settled in', () => {
    const flag = {
      id: 'conflicts:d002:title:1',
      type: 'conflicts',
      text: 'Readers disagree: title',
      target: 'd002',
      attribute: 'title',
      versions: ['Fire Exit Card', 'Firexit Card'],
      state: 'resolved' as const,
      resolved_by: 'second_model' as const,
      resolution: 'Fire Exit Card',
      reason: 'The card prints it.',
      image: null,
      at: atMinute(27),
    };
    const chapters = roundChapters(sampleActivity({ rounds: sampleRounds(4), flags: [flag] }));

    expect(chapters[0]?.round.number).toBe(4);
    expect(chapters[0]?.lines[0]?.type).toBe('flags');
  });

  it('add the line of the person who stopped the run', () => {
    const [reading] = roundChapters(sampleActivity(), atMinute(14));

    expect(reading?.lines[0]?.type).toBe('stopped');
  });

  it('keep every line of a run recorded before the rounds were known in one chapter', () => {
    const rounds = sampleRounds(5).map((round) =>
      round.number === 1 ? round : { ...round, started: null },
    );
    const log = [sampleEntry(1), sampleEntry(20, { kind: 'tool_call', text: 'Cut' })];
    const chapters = roundChapters(sampleActivity({ rounds, log, designs: [], regions: [] }));

    expect(chapters).toHaveLength(1);
    expect(chapters[0]?.lines).toHaveLength(2);
  });

  it('are empty without rounds, as when the log could not be read', () => {
    expect(roundChapters(sampleActivity({ rounds: [], log: [] }))).toEqual([]);
  });
});

describe('the line a folded chapter shows', () => {
  it('is the newest line that shows the game', () => {
    const chapter = roundChapters(
      sampleActivity({
        rounds: sampleRounds(2),
        log: [
          sampleEntry(1, { actor: 'tool', kind: 'tool_call', images: ['work/page 1.png'] }),
          sampleEntry(2, { text: 'Three files.' }),
        ],
        designs: [],
        regions: [],
      }),
    ).find(({ round }) => round.number === 1);
    const lines = chapter?.lines ?? [];
    expect(lines[shownLine(lines)]).toMatchObject({
      type: 'entry',
      entry: { images: ['work/page 1.png'] },
    });
  });

  it('is the newest line when no line shows the game', () => {
    expect(shownLine([{ type: 'stopped', at: atMinute(3) }])).toBe(0);
  });
});
