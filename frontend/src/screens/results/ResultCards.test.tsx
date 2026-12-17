import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { HeadlineResult, Playtime } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

/** The sample headline, with the playtime row of `playerCount` changed. */
function headlineWith(playerCount: number, changes: Partial<Playtime>): HeadlineResult {
  const result = structuredClone(sampleHeadline);
  result.headline.playtime = result.headline.playtime.map((row) =>
    row.player_count === playerCount ? { ...row, ...changes } : row,
  );
  return result;
}

function showResults(headline: HeadlineResult, players = 4) {
  mockApi({ [RUN]: sampleRun(), [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results?players=${String(players)}`);
}

async function card(label: string) {
  return within(await screen.findByRole('region', { name: label }));
}

describe('the result cards', () => {
  it('show the typical playtime, the share that ends in time and the verdict for 4 players', async () => {
    showResults(sampleHeadline, 4);

    const playtime = await card('Typical playtime');
    expect(playtime.getByText('28 min')).toBeInTheDocument();
    expect(
      playtime.getByText('middle game of 1,000, play time only. 8 in 10 take 26–30 min.'),
    ).toBeInTheDocument();
    const endsInTime = await card('Ends in time');
    expect(endsInTime.getByText('100%')).toBeInTheDocument();
    expect(endsInTime.getByText('of games end within 60 min')).toBeInTheDocument();
    const verdict = await card('Verdict');
    expect(verdict.getByText('Short')).toBeInTheDocument();
    expect(verdict.getByText('below 48 min, the low end of the target')).toBeInTheDocument();
  });

  it('follow the chosen player count', async () => {
    showResults(sampleHeadline, 2);

    expect((await card('Typical playtime')).getByText('14 min')).toBeInTheDocument();
    expect(
      (await card('Ends in time')).getByText('of games end within 30 min'),
    ).toBeInTheDocument();
    expect(
      (await card('Verdict')).getByText('below 24 min, the low end of the target'),
    ).toBeInTheDocument();
  });

  it('show the share of games that end in time', async () => {
    showResults(headlineWith(4, { p_play_exceeds_target: { typical: 0.22, sampled: 0.3 } }), 4);

    expect((await card('Ends in time')).getByText('78%')).toBeInTheDocument();
  });

  it('show a missing value as unknown, never as 0 or 100%', async () => {
    const row = sampleHeadline.headline.playtime.find((playtime) => playtime.player_count === 4);
    if (!row) throw new Error('the sample has no row for 4 players');
    showResults(
      headlineWith(4, {
        n_games: null,
        play_min: { ...row.play_min, typical: { ...row.play_min.typical, median: null } },
        p_play_exceeds_target: { typical: null, sampled: null },
      }),
      4,
    );

    const playtime = await card('Typical playtime');
    expect(playtime.getByText('–')).toBeInTheDocument();
    expect(
      playtime.getByText('middle simulated game, play time only. 8 in 10 take 26–30 min.'),
    ).toBeInTheDocument();
    expect(playtime.queryByText('0 min')).not.toBeInTheDocument();
    const endsInTime = await card('Ends in time');
    expect(endsInTime.getByText('–')).toBeInTheDocument();
    expect(endsInTime.queryByText('100%')).not.toBeInTheDocument();
  });

  it('leave the range out when an end of it is missing', async () => {
    const row = sampleHeadline.headline.playtime.find((playtime) => playtime.player_count === 4);
    if (!row) throw new Error('the sample has no row for 4 players');
    showResults(
      headlineWith(4, {
        play_min: { ...row.play_min, typical: { ...row.play_min.typical, p10: null } },
      }),
      4,
    );

    const playtime = await card('Typical playtime');
    expect(playtime.getByText('middle game of 1,000, play time only')).toBeInTheDocument();
    expect(playtime.queryByText(/8 in 10/)).not.toBeInTheDocument();
  });

  it('name the band a game on target falls in', async () => {
    showResults(headlineWith(4, { verdict: 'on_target' }), 4);

    const verdict = await card('Verdict');
    expect(verdict.getByText('On target')).toBeInTheDocument();
    expect(verdict.getByText('within 48–72 min, the target ±20%')).toBeInTheDocument();
  });

  it('name the high end of the target for a long game', async () => {
    showResults(headlineWith(4, { verdict: 'long' }), 4);

    const verdict = await card('Verdict');
    expect(verdict.getByText('Long')).toBeInTheDocument();
    expect(verdict.getByText('above 72 min, the high end of the target')).toBeInTheDocument();
  });

  it('show a verdict they do not know as unknown', async () => {
    showResults(headlineWith(4, { verdict: 'unclear' }), 4);

    const verdict = await card('Verdict');
    expect(verdict.getByText('–')).toBeInTheDocument();
    expect(verdict.queryByText('unclear')).not.toBeInTheDocument();
  });

  it('say games, not sessions', async () => {
    showResults(sampleHeadline, 4);

    const cards = await screen.findByRole('region', { name: 'Typical playtime' });
    expect(cards.parentElement).not.toHaveTextContent(/session/i);
  });
  it('say there is no target when the rules give no playing time', async () => {
    const result = structuredClone(sampleHeadline);
    result.headline.targets = {
      ...result.headline.targets,
      tolerance_pct: null,
      min_by_player_count: {},
    };
    result.headline.playtime = result.headline.playtime.map((row) => ({
      ...row,
      p_play_exceeds_target: { typical: null, sampled: null },
      verdict: null,
    }));
    showResults(result, 4);

    const endsInTime = await card('Ends in time');
    expect(endsInTime.getByText('–')).toBeInTheDocument();
    expect(endsInTime.getByText('no target: the rules give no playing time')).toBeInTheDocument();
    const verdict = await card('Verdict');
    expect(verdict.getByText('–')).toBeInTheDocument();
    expect(verdict.getByText('no target: the rules give no playing time')).toBeInTheDocument();
  });

  it('give no verdict without a tolerance, but still the share that ends in time', async () => {
    const result = headlineWith(4, { verdict: null });
    result.headline.targets = { ...result.headline.targets, tolerance_pct: null };
    showResults(result, 4);

    expect(
      (await card('Ends in time')).getByText('of games end within 60 min'),
    ).toBeInTheDocument();
    const verdict = await card('Verdict');
    expect(verdict.getByText('–')).toBeInTheDocument();
    expect(verdict.getByText('no tolerance: the rules give none')).toBeInTheDocument();
  });
});
