import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Headline } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

async function openPlaytime(change: (headline: Headline) => void = () => undefined) {
  const headline = structuredClone(sampleHeadline);
  change(headline.headline);
  mockApi({ [RUN]: sampleRun(), [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results/playtime?players=3`);
  const table = await screen.findByRole('table', { name: 'Play time per player count' });
  return within(table)
    .getAllByRole('row')
    .map((row) => Array.from(row.querySelectorAll('th, td'), (cell) => cell.textContent));
}

describe('the Playtime tab', () => {
  it('lists the play time, the target and the share that ends in time per player count', async () => {
    expect(await openPlaytime()).toEqual([
      ['Players', 'Short end', 'Middle', 'Long end', 'Target', 'Ends in time'],
      ['2 players', '12 min', '14 min', '16 min', '30 min', '100%'],
      ['3 players', '19 min', '21 min', '23 min', '45 min', '100%'],
      ['4 players', '26 min', '28 min', '30 min', '60 min', '100%'],
    ]);
    expect(
      screen.getByText(
        'Short end and long end: 1 in 10 games is shorter, 1 in 10 is longer. Play time only: setting up takes about 8 minutes more.',
      ),
    ).toBeInTheDocument();
  });

  it('writes an unknown value as a dash, never as 0', async () => {
    const rows = await openPlaytime((headline) => {
      headline.playtime = headline.playtime.filter((row) => row.player_count !== 2);
      const [three] = headline.playtime;
      if (three === undefined) throw new Error('the sample has no rows');
      three.p_play_exceeds_target.typical = 0.25;
      three.session_min_typical_median = null;
    });

    expect(rows[1]).toEqual(['2 players', '–', '–', '–', '30 min', '–']);
    expect(rows[2]).toEqual(['3 players', '19 min', '21 min', '23 min', '45 min', '75%']);
    expect(
      screen.getByText('Short end and long end: 1 in 10 games is shorter, 1 in 10 is longer.'),
    ).toBeInTheDocument();
  });
});
