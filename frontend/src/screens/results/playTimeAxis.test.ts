import { describe, expect, it } from 'vitest';
import { sampleHeadline } from '../../test/samples';
import { playTimeAxis } from './playTimeAxis';
import { playTimeFigures } from './playTimeRows';

describe('playTimeAxis', () => {
  it('runs from 0 past the highest value in steps of a round number of minutes', () => {
    const axis = playTimeAxis(playTimeFigures(sampleHeadline.headline).rows);

    expect(axis.ticks).toEqual([0, 15, 30, 45, 60, 75]);
    expect(axis.percentOf(12)).toBe('16.00%');
    expect(axis.percentOf(24)).toBe('32.00%');
  });

  it.each([
    [8, [0, 5, 10]],
    [100, [0, 30, 60, 90, 120]],
    [0, [0, 5]],
  ])('takes a step that fits %s minutes', (longest, ticks) => {
    const row = {
      playerCount: 2,
      shortEnd: null,
      middle: null,
      longEnd: longest,
      target: null,
      band: null,
      endsInTime: null,
      setupMinutes: null,
    };

    expect(playTimeAxis([row]).ticks).toEqual(ticks);
  });
});
