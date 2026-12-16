import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Answer } from '../../test/mockApi';
import { apiError, mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

function questionsAnswer(questions: object[]): object {
  return { schema_version: 1, run_id: RUN_ID, questions };
}

function showResults(questions?: Answer) {
  const answers: Record<string, Answer> = {
    [RUN]: sampleRun(),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/headline`]: sampleHeadline,
  };
  if (questions !== undefined) answers[`${RUN}/designer-questions`] = questions;
  mockApi(answers);
  renderRoute(`/runs/${RUN_ID}/results`);
}

async function card() {
  return within(await screen.findByRole('region', { name: 'What to try next' }));
}

describe('what to try next', () => {
  it('lists the designer questions in their rank, each with the measured difference', async () => {
    showResults(
      questionsAnswer([
        {
          rank: 2,
          question: 'May a player pass?',
          measured_difference: '+2 min per game when passing is allowed',
          source_arm_ids: ['R-I2'],
        },
        {
          rank: 1,
          question: 'Does the bonus count once?',
          measured_difference: '+1.0 points per player when it counts every time',
          source_arm_ids: ['R-I1'],
        },
      ]),
    );

    const items = await (await card()).findAllByRole('listitem');
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent(
      '1Does the bonus count once?Measured: +1.0 points per player when it counts every time',
    );
    expect(items[1]).toHaveTextContent('2May a player pass?Measured: +2 min per game');
  });

  it('says so when the analysis found no question to try', async () => {
    showResults(questionsAnswer([]));

    expect(
      await (
        await card()
      ).findByText('The simulation found no rules question that changes the result.'),
    ).toBeInTheDocument();
  });

  it('says the questions are not available when the call answers 404', async () => {
    showResults();

    expect(await (await card()).findByText('Not available for this run.')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Typical playtime' })).toBeInTheDocument();
  });

  it('shows a failed call in the card only, with a way to try again', async () => {
    showResults(apiError(500, 'designer questions do not match the model'));

    const questions = await card();
    expect(await questions.findByText('This review could not be opened')).toBeInTheDocument();
    expect(questions.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Typical playtime' })).toBeInTheDocument();
  });
});
