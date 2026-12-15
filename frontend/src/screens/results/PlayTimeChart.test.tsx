import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { Headline } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

async function openOverview(change: (headline: Headline) => void = () => undefined) {
  const headline = structuredClone(sampleHeadline);
  change(headline.headline);
  mockApi({ [RUN]: sampleRun(), [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results/overview?players=3`);
  return within(await screen.findByRole('region', { name: 'How long a game takes' }));
}

describe('the play-time chart', () => {
  it('shows the range and the target of every player count, the chosen one first in weight', async () => {
    const chart = await openOverview();

    const rows = chart.getAllByRole('img');
    expect(rows.map((row) => row.textContent)).toEqual([
      '2 players12–16 mintarget 30 min',
      '3 players19–23 mintarget 45 min',
      '4 players26–30 mintarget 60 min',
    ]);
    expect(rows[1]).toHaveAccessibleName(
      '3 players: 8 in 10 games take 19–23 min, the middle game 21 min. Target 45 min, 36–54 min with the tolerance of ±20%.',
    );
    expect(chart.getByText('3 players')).toHaveClass('strong');
    expect(chart.getByText('2 players')).toHaveClass('muted');
    expect(chart.getByText('target ±20%')).toBeInTheDocument();
    expect(chart.getByText(/Shaded: the target time ±20%\./)).toBeInTheDocument();
  });

  it('shows the values of a player count on keyboard focus', async () => {
    const chart = await openOverview();
    const four = chart.getByRole('img', { name: /^4 players/ });

    expect(within(four).queryByText('Middle game: 28 min')).not.toBeInTheDocument();
    act(() => {
      four.focus();
    });
    expect(four).toHaveFocus();
    expect(within(four).getByText('Middle game: 28 min')).toBeInTheDocument();
    expect(within(four).getByText('8 in 10 games: 26–30 min')).toBeInTheDocument();
    expect(within(four).getByText('Target ±20%: 48–72 min')).toBeInTheDocument();

    act(() => {
      four.blur();
    });
    expect(within(four).queryByText('Middle game: 28 min')).not.toBeInTheDocument();
  });

  it('shows the values of a player count on hover', async () => {
    const chart = await openOverview();
    const two = chart.getByRole('img', { name: /^2 players/ });

    await userEvent.hover(two);
    expect(within(two).getByText('Middle game: 14 min')).toBeInTheDocument();

    await userEvent.unhover(two);
    expect(within(two).queryByText('Middle game: 14 min')).not.toBeInTheDocument();
  });

  it('writes an unknown value as unknown, never as 0', async () => {
    const chart = await openOverview((headline) => {
      headline.playtime = headline.playtime.filter((row) => row.player_count !== 2);
    });
    const two = chart.getByRole('img', { name: /^2 players/ });

    expect(two).toHaveTextContent('2 players–target 30 min');
    expect(two).toHaveAccessibleName(
      '2 players: the range is unknown, the middle game unknown. Target 30 min, 24–36 min with the tolerance of ±20%.',
    );
    expect(two.textContent).not.toMatch(/(^|\D)0 min/);
  });

  it('has no band without a tolerance', async () => {
    const chart = await openOverview((headline) => {
      headline.targets.tolerance_pct = null;
    });

    expect(chart.queryByText(/±/)).not.toBeInTheDocument();
    expect(chart.getByRole('img', { name: /^4 players/ })).toHaveAccessibleName(
      '4 players: 8 in 10 games take 26–30 min, the middle game 28 min. Target 60 min.',
    );
    expect(chart.getByText(/Line: the target\.$/)).toBeInTheDocument();
  });
});
