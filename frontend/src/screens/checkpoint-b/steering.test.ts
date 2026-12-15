import { describe, expect, it } from 'vitest';
import { groupDurations } from './durations';
import { sampleMissingNumbers } from '../../test/sampleCheckpointB';
import { checkDraft, emptyDraft, emptyGame, summarize, type Draft } from './steering';

const groups = groupDurations(sampleMissingNumbers.rows);

function draft(changes: Partial<Draft>): Draft {
  return { ...emptyDraft(), ...changes };
}

describe('checkDraft', () => {
  it('sends nothing when nothing is filled in, so the run is approved', () => {
    expect(checkDraft(emptyDraft(), groups)).toEqual({ errors: {}, steering: null });
  });

  it('turns times, timed games, answers and a note into the continue body', () => {
    const filled = draft({
      times: { move: { fast: '0:15', slow: ' 0:30 ' } },
      games: [{ players: '4', playMinutes: '42', setupMinutes: '10', isFirstPlay: true }],
      answers: { I1: '  ', I3: 'Every time.' },
      note: ' Players trade a lot. ',
    });

    expect(checkDraft(filled, groups)).toEqual({
      errors: {},
      steering: {
        timings: {
          schema: 'timings_v1',
          categories: { move: { min_s: 15, max_s: 30 } },
          sessions: [{ player_count: 4, play_min: 42, setup_min: 10, first_play: true }],
        },
        answers: ['I3: Every time.'],
        note: 'Players trade a lot.',
      },
    });
  });

  it('leaves the timings out when only answers or a note are given', () => {
    expect(checkDraft(draft({ note: 'Look at the market.' }), groups).steering).toEqual({
      note: 'Look at the market.',
    });
  });

  it('skips a timed game that is left empty, and sends no setup time when none is given', () => {
    const games = [emptyGame(), { ...emptyGame(), players: '3', playMinutes: '55' }];

    expect(checkDraft(draft({ games }), groups).steering?.timings).toEqual({
      schema: 'timings_v1',
      categories: {},
      sessions: [{ player_count: 3, play_min: 55, setup_min: null, first_play: false }],
    });
  });

  it('names each wrong time next to its field and sends nothing', () => {
    const times = {
      setup: { fast: '15', slow: '' },
      move: { fast: '0:40', slow: '0:20' },
    };

    expect(checkDraft(draft({ times }), groups)).toEqual({
      steering: null,
      errors: {
        'fast setup': 'Write minutes and seconds, such as 0:15.',
        'slow setup': 'Give a slow time too.',
        'slow move': 'The slow time is shorter than the fast time.',
      },
    });
  });

  it('refuses a time of zero and one too long for a sensible action', () => {
    const times = {
      setup: { fast: '0:00', slow: '200:00' },
      move: { fast: '0:10', slow: '45:00' },
    };

    expect(checkDraft(draft({ times }), groups).errors).toEqual({
      'fast setup': 'Give a time above 0:00.',
      'slow setup': 'That is more than 180:00 for one action. Check the minutes and seconds.',
      'slow move': 'That is more than 30:00 for one action. Check the minutes and seconds.',
    });
  });

  it('asks for the players and the play time of a timed game', () => {
    const games = [
      { players: '', playMinutes: '42', setupMinutes: '', isFirstPlay: false },
      { players: '2.5', playMinutes: '0', setupMinutes: 'ten', isFirstPlay: false },
      { players: '4', playMinutes: '900', setupMinutes: '', isFirstPlay: false },
    ];

    expect(checkDraft(draft({ games }), groups).errors).toEqual({
      'players 0': 'Give the number of players, from 1 to 20.',
      'players 1': 'Give the number of players, from 1 to 20.',
      'play 1': 'Give the play time in minutes, such as 42.',
      'setup 1': 'Give the setup time in minutes, such as 10.',
      'play 2': 'That is more than 600 minutes. Give the play time in minutes.',
    });
  });
});

describe('summarize', () => {
  it('lists what the designer gave', () => {
    const filled = draft({
      times: { move: { fast: '0:15', slow: '0:30' }, setup: { fast: '5:00', slow: '' } },
      games: [{ ...emptyGame(), players: '4', playMinutes: '42' }, emptyGame()],
      answers: { I3: 'Every time.' },
      note: 'Trading takes long.',
    });

    expect(summarize(filled, groups)).toEqual([
      'Move: 0:15 to 0:30',
      '1 timed game',
      '1 answer',
      'A note',
    ]);
  });

  it('lists nothing for an empty form', () => {
    expect(summarize(emptyDraft(), groups)).toEqual([]);
  });
});
