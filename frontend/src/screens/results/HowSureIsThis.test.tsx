import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { HeadlineResult } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

function headlineWith(change: (result: HeadlineResult) => void): HeadlineResult {
  const result = structuredClone(sampleHeadline);
  change(result);
  return result;
}

async function note(headline: HeadlineResult) {
  mockApi({ [RUN]: sampleRun(), [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results?players=4`);
  const title = await screen.findByText('How sure is this');
  return title.parentElement;
}

describe('how sure is this', () => {
  it('says every duration is assumed when nobody timed the game', async () => {
    expect(await note(sampleHeadline)).toHaveTextContent(
      'Every duration is assumed: nobody timed this game yet. Each figure is a range from 1,000 simulated games per player count.',
    );
  });

  it('gives the share of the play time that rests on assumed durations', async () => {
    const headline = headlineWith(({ headline: { timings } }) => {
      timings.assumed_share_of_play_time = 0.4;
    });

    expect(await note(headline)).toHaveTextContent(
      '40% of the play time rests on assumed durations.',
    );
  });

  it('says so when no duration is assumed', async () => {
    const headline = headlineWith(({ headline: { timings } }) => {
      timings.assumed_share_of_play_time = 0;
    });

    expect(await note(headline)).toHaveTextContent('No duration is assumed.');
  });

  it('does not guess what it does not know', async () => {
    const headline = headlineWith(({ headline }) => {
      headline.timings.assumed_share_of_play_time = null;
      headline.playtime = headline.playtime.map((row) => ({ ...row, n_games: null }));
    });

    const text = await note(headline);
    expect(text).toHaveTextContent(
      'How much of the play time rests on assumed durations is not known. Each figure is a range from simulated games.',
    );
    expect(text).not.toHaveTextContent(/\b0\b/);
  });
});
