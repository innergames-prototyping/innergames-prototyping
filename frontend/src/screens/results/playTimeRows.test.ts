import { describe, expect, it } from 'vitest';
import type { Headline } from '../../api/types';
import { sampleHeadline } from '../../test/samples';
import { playTimeFigures } from './playTimeRows';

function headline(change: (headline: Headline) => void = () => undefined): Headline {
  const copy = structuredClone(sampleHeadline.headline);
  change(copy);
  return copy;
}

describe('playTimeFigures', () => {
  it('gives the typical play time and the target band per player count', () => {
    const figures = playTimeFigures(headline());

    expect(figures.tolerancePct).toBe(20);
    expect(figures.rows.map((row) => row.playerCount)).toEqual([2, 3, 4]);
    expect(figures.rows[2]).toEqual({
      playerCount: 4,
      shortEnd: 26,
      middle: 28,
      longEnd: 30,
      target: 60,
      band: { low: 48, high: 72 },
      endsInTime: 1,
      setupMinutes: 8,
    });
  });

  it('keeps an unknown value unknown, never 0', () => {
    const figures = playTimeFigures(
      headline((changed) => {
        const [two] = changed.playtime;
        if (two === undefined) throw new Error('the sample has no rows');
        two.play_min.typical.p90 = null;
        two.p_play_exceeds_target.typical = null;
        two.session_min_typical_median = null;
      }),
    );

    expect(figures.rows[0]).toMatchObject({ longEnd: null, endsInTime: null, setupMinutes: null });
  });

  it('gives a row of unknowns for a player count without results', () => {
    const figures = playTimeFigures(
      headline((changed) => {
        changed.playtime = changed.playtime.filter((row) => row.player_count !== 3);
      }),
    );

    expect(figures.rows[1]).toMatchObject({
      playerCount: 3,
      shortEnd: null,
      middle: null,
      longEnd: null,
      target: 45,
      endsInTime: null,
    });
  });

  it('has no band without a tolerance and no target without one for the count', () => {
    const figures = playTimeFigures(
      headline((changed) => {
        changed.targets.tolerance_pct = null;
        delete changed.targets.min_by_player_count['2'];
      }),
    );

    expect(figures.tolerancePct).toBeNull();
    expect(figures.rows[0]).toMatchObject({ target: null, band: null });
    expect(figures.rows[1]).toMatchObject({ target: 45, band: null });
  });
});
