import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { RunStatus } from '../../api/types';
import { apiError, mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;

function showResultsOf(changes: Partial<RunStatus>) {
  mockApi({
    [RUN]: sampleRun({ finished: null, ...changes }),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/headline`]: apiError(404, 'no headline'),
  });
  renderRoute(`/runs/${RUN_ID}/results`);
}

describe('results that are not ready', () => {
  it('show empty result cards while the run simulates', async () => {
    showResultsOf({ state: 'running', phase: 'analysis' });

    expect(await screen.findByText('The review is not ready yet')).toBeInTheDocument();
    expect(
      screen.getByText('This run is simulating the game. The review appears here when it is done.'),
    ).toBeInTheDocument();
    for (const label of ['Typical playtime', 'Ends in time', 'Verdict']) {
      const card = within(screen.getByRole('region', { name: label }));
      expect(card.getByText('not known')).toBeInTheDocument();
      expect(card.getByText('after the simulation')).toBeInTheDocument();
    }
  });

  it('show empty result cards while the run waits at a checkpoint', async () => {
    showResultsOf({ state: 'waiting', phase: 'analysis', checkpoint: 'B' });

    expect(await screen.findByText('The review is not ready yet')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Verdict' })).toBeInTheDocument();
  });

  it('show how a failed run ended, without result cards', async () => {
    showResultsOf({ state: 'failed', phase: 'analysis', analysis_validator: 1 });

    expect(
      await screen.findByText('The run stopped: the simulation did not pass its checks'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Verdict' })).not.toBeInTheDocument();
    expect(screen.queryByText('after the simulation')).not.toBeInTheDocument();
  });

  it('show how a cancelled run ended, without result cards', async () => {
    showResultsOf({ state: 'cancelled', phase: 'extraction' });

    expect(await screen.findByText('You stopped this run')).toBeInTheDocument();
    expect(screen.queryByText('after the simulation')).not.toBeInTheDocument();
  });
});
