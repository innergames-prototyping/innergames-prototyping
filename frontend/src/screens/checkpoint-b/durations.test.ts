import { describe, expect, it } from 'vitest';
import { durationRow } from '../../test/sampleCheckpointB';
import { groupDurations, readClock } from './durations';

describe('groupDurations', () => {
  it('gives one group per category, in the order of the table', () => {
    const groups = groupDurations([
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
    ]);

    expect(groups).toEqual([
      {
        category: 'setup',
        label: 'Setup',
        rows: 'Set up, once per game',
        fast: '5:00',
        typical: '8:00',
        slow: '12:00',
        source: 'assumed',
        isInPlay: false,
        canTime: true,
      },
      {
        category: 'move',
        label: 'Move',
        rows: 'Move · Move step, per step',
        fast: '0:10',
        typical: '0:20',
        slow: '0:40',
        source: 'assumed',
        isInPlay: true,
        canTime: true,
      },
    ]);
  });

  it('writes a range when the rows of a category differ, never a sum or an average', () => {
    const [group] = groupDurations([
      durationRow({ id: 'move', category: 'move', low_s: 10, typical_s: 20, high_s: 40 }),
      durationRow({ id: 'move_step', category: 'move', low_s: 5, typical_s: 8, high_s: 12 }),
    ]);

    expect(group).toMatchObject({ fast: '0:05–0:10', typical: '0:08–0:20', slow: '0:12–0:40' });
  });

  it('calls a category inferred when one of its rows is inferred', () => {
    const [group] = groupDurations([
      durationRow({ id: 'draw', category: 'draw_card' }),
      durationRow({ id: 'draw_two', category: 'draw_card', value_source: 'inferred' }),
    ]);

    expect(group).toMatchObject({ label: 'Draw a card', source: 'inferred' });
  });

  it('names a category the kit does not know by its own name, and takes no times for it', () => {
    const [group] = groupDurations([durationRow({ id: 'haggle', category: 'market_talk' })]);

    expect(group).toMatchObject({ label: 'Market talk', rows: 'Haggle', canTime: false });
  });
});

describe('readClock', () => {
  it('reads minutes and seconds', () => {
    expect(readClock('0:15')).toBe(15);
    expect(readClock(' 12:00 ')).toBe(720);
    expect(readClock('75:30')).toBe(4530);
  });

  it('refuses a bare number, as its unit is not known', () => {
    expect(readClock('15')).toBeNull();
  });

  it('refuses seconds of 60 or more and other text', () => {
    expect(readClock('1:60')).toBeNull();
    expect(readClock('1:5')).toBeNull();
    expect(readClock('-0:15')).toBeNull();
    expect(readClock('a:bc')).toBeNull();
  });
});
