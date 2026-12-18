import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { HeadlineResult, RunStatus } from '../../api/types';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

type Queries = { getByText: (text: string) => HTMLElement };

function headlineWith(change: (result: HeadlineResult) => void): HeadlineResult {
  const result = structuredClone(sampleHeadline);
  change(result);
  return result;
}

function showDetails(headline: HeadlineResult = sampleHeadline, run: RunStatus = sampleRun()) {
  mockApi({ [RUN]: run, [`${RUN}/events?after=0`]: [], [`${RUN}/headline`]: headline });
  renderRoute(`/runs/${RUN_ID}/results/details?players=4`);
}

async function card(title: string) {
  return within(await screen.findByRole('region', { name: title }));
}

/** The value next to `label` in a list of facts. */
function fact(list: Queries, label: string) {
  return list.getByText(label).nextElementSibling;
}

describe('the details tab', () => {
  it('shows what is behind the result of the recorded run', async () => {
    showDetails();

    const behind = await card('Behind this result');
    expect(fact(behind, 'Games simulated')).toHaveTextContent('6,621');
    expect(fact(behind, 'Engine version')).toHaveTextContent('v2');
    expect(fact(behind, 'Questions for the designer')).toHaveTextContent('1');
    expect(fact(behind, 'Checks')).toHaveTextContent('Passed, no repairs needed');
    expect(fact(behind, 'Clock used')).toHaveTextContent('middle of three');
    expect(fact(behind, 'Last run')).toHaveTextContent(/^11 Dec 2026, \d\d:\d\d$/);
    expect(fact(behind, 'Cost')).toHaveTextContent('$7.18');
  });

  it('names the engine the figures come from when it is not the last one', async () => {
    showDetails(
      headlineWith(({ headline }) => {
        headline.engine_version_final = 'v3';
      }),
    );

    expect(fact(await card('Behind this result'), 'Engine version')).toHaveTextContent(
      'v3, figures from v2',
    );
  });

  it.each([
    [{ analysis_validator: 0, analysis_repair_rounds: 1 }, 'Passed after 1 repair round'],
    [{ analysis_validator: 0, analysis_repair_rounds: 2 }, 'Passed after 2 repair rounds'],
    [{ analysis_validator: 1, analysis_repair_rounds: 2 }, 'Not passed'],
  ])('says how the checks went: %o', async (changes, words) => {
    showDetails(sampleHeadline, sampleRun(changes));

    expect(fact(await card('Behind this result'), 'Checks')).toHaveTextContent(words);
  });

  it('shows unknown facts as a dash, never as 0', async () => {
    showDetails(
      headlineWith(({ headline }) => {
        headline.games_executed = null;
      }),
      sampleRun({
        analysis_validator: null,
        finished: null,
        agent_cost_usd: null,
        reads_cost_usd: null,
        analysis_cost_usd: 4.52,
      }),
    );

    const behind = await card('Behind this result');
    expect(fact(behind, 'Games simulated')).toHaveTextContent('–');
    expect(fact(behind, 'Checks')).toHaveTextContent('–');
    expect(fact(behind, 'Last run')).toHaveTextContent('–');
    expect(fact(behind, 'Cost')).toHaveTextContent('at least $4.52');
  });

  it("adds the Supervisor's cost to the total", async () => {
    showDetails(sampleHeadline, sampleRun({ supervisor_cost_usd: 0.4 }));

    expect(fact(await card('Behind this result'), 'Cost')).toHaveTextContent('$7.58');
  });

  it('shows the reading cost as a lower bound when the analysis cost is unknown', async () => {
    showDetails(sampleHeadline, sampleRun({ analysis_cost_usd: null }));

    expect(fact(await card('Behind this result'), 'Cost')).toHaveTextContent('at least $2.31');
  });

  it('shows a dash when the reading was reused and the analysis cost is unknown', async () => {
    showDetails(
      sampleHeadline,
      sampleRun({
        source_run: '20261210-090000-aaaa',
        agent_cost_usd: null,
        reads_cost_usd: 0,
        analysis_cost_usd: null,
      }),
    );

    expect(fact(await card('Behind this result'), 'Cost')).toHaveTextContent('–');
  });

  it('says the reading was reused when the cost has no reading', async () => {
    showDetails(
      sampleHeadline,
      sampleRun({
        source_run: '20261210-090000-aaaa',
        agent_cost_usd: null,
        reads_cost_usd: 0,
        analysis_cost_usd: 4.52,
      }),
    );

    expect(fact(await card('Behind this result'), 'Cost')).toHaveTextContent(
      '$4.52, reading reused',
    );
  });

  it('shows what was tested and what was not', async () => {
    showDetails(
      headlineWith(({ headline }) => {
        headline.interpretations.push({
          id: 'I4',
          topic: 'pass',
          reading: 'no passing',
          tag: 'G',
          tested_arm_ids: [],
        });
        headline.untested = [
          { item: 'A turn of two moves', reason: 'the rules give one move per turn' },
        ];
      }),
    );

    const tested = await card('What was tested');
    expect(fact(tested, 'Rule readings tested')).toHaveTextContent('1 of 2');
    expect(fact(tested, 'Alternatives simulated')).toHaveTextContent('3');
    expect(tested.getByRole('listitem')).toHaveTextContent(
      'A turn of two movesThe rules give one move per turn.',
    );
  });

  it('says so when the analysis left nothing untested', async () => {
    showDetails();

    expect(
      (await card('What was tested')).getByText('The analysis lists nothing it left untested.'),
    ).toBeInTheDocument();
  });
});
