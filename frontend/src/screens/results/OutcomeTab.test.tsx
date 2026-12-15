import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { HeadlineResult, Outcome } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

type Queries = { getByText: (text: string) => HTMLElement };

/** The sample headline, with the outcome row of `playerCount` changed. */
function headlineWith(playerCount: number, changes: Partial<Outcome>): HeadlineResult {
  const result = structuredClone(sampleHeadline);
  result.headline.outcome = result.headline.outcome.map((row) =>
    row.player_count === playerCount ? { ...row, ...changes } : row,
  );
  return result;
}

function showOutcome(headline: HeadlineResult, players = 4) {
  mockApi({ [RUN]: sampleRun(), [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results/outcome?players=${String(players)}`);
}

async function card(title: string) {
  return within(await screen.findByRole('region', { name: title }));
}

/** The figure card with `label`, as its text. */
function figure(ends: Queries, label: string) {
  return ends.getByText(label).parentElement;
}

describe('the outcome tab', () => {
  it('shows how a competitive game with 4 players ends', async () => {
    showOutcome(sampleHeadline, 4);

    const ends = await card('How the game ends');
    expect(ends.getByText('Competitive game')).toBeInTheDocument();
    expect(figure(ends, 'Team finished')).toHaveTextContent(
      'Team finishedn/anot applicable for this game',
    );
    expect(figure(ends, 'Tied games')).toHaveTextContent('Tied games22%competitive games only');
    expect(figure(ends, 'Winning score')).toHaveTextContent(
      'Winning score6middle game, competitive only',
    );
    expect(ends.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Seat 3 wins 27% of games (0–100%), fair share is 25%',
      'Seat 2 wins 24% of games (0–100%), fair share is 25%',
      'Teleporter wins 27% of games (0–100%), fair share is 25%',
      'Torch wins 24% of games (0–100%), fair share is 25%',
    ]);

    const perGame = await card('Per game');
    expect(perGame.getByText('Score per player').nextSibling).toHaveTextContent('3.6');
    expect(perGame.getByText('Players who end without points').nextSibling).toHaveTextContent(
      '0.3',
    );
    expect(perGame.getByText('Players who lose all lives').nextSibling).toHaveTextContent('2.1');
  });

  it('follows the chosen player count', async () => {
    showOutcome(sampleHeadline, 2);

    const ends = await card('How the game ends');
    expect(figure(ends, 'Tied games')).toHaveTextContent('14%');
    expect(figure(ends, 'Winning score')).toHaveTextContent('5');
  });

  it('shows the share of games a cooperative team wins, with its interval', async () => {
    showOutcome(
      headlineWith(4, {
        mode: 'cooperative',
        team_success_share: { share: 0.46, ci95: [0.43, 0.49] },
        tie_share: null,
        winning_score_median: null,
        win_share_by_seat: [],
        win_share_by_role: [],
      }),
    );

    const ends = await card('How the game ends');
    expect(ends.getByText('Cooperative game')).toBeInTheDocument();
    expect(figure(ends, 'Team finished')).toHaveTextContent('Team finished46%of games (43–49%)');
    expect(figure(ends, 'Tied games')).toHaveTextContent('n/a');
    expect(figure(ends, 'Winning score')).toHaveTextContent('n/a');
    expect(ends.queryAllByRole('listitem')).toHaveLength(0);
  });

  it('shows a missing figure as unknown, never as 0', async () => {
    showOutcome(
      headlineWith(4, {
        tie_share: null,
        score_per_player_mean: null,
        win_share_by_seat: [
          { seat: 1, share: null, ci95: null, fair: 0.5 },
          { seat: 2, share: 0.5, ci95: [null, null], fair: null },
        ],
        win_share_by_role: [{ role: 'lamp_green', share: 0.5, ci95: [0.4, 0.6], fair: 0.5 }],
      }),
    );

    const ends = await card('How the game ends');
    expect(figure(ends, 'Tied games')).toHaveTextContent('Tied games–');
    expect(ends.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Seat 2 wins 50% of games',
      'Seat 1: how often it wins is not known',
      'Lamp green wins 50% of games (40–60%), fair share is 50%',
    ]);
    const perGame = await card('Per game');
    expect(perGame.getByText('Score per player').nextSibling).toHaveTextContent('–');
  });

  it('says so when the result has no outcome for the player count', async () => {
    const headline = structuredClone(sampleHeadline);
    headline.headline.outcome = headline.headline.outcome.filter((row) => row.player_count !== 4);
    showOutcome(headline, 4);

    expect(
      (await card('How the game ends')).getByText('The result has no outcome for 4 players.'),
    ).toBeInTheDocument();
  });
});
