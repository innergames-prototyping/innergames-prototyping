import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { ReplayFrame } from '../../api/types';
import { apiError, mockApi, type Answer } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { sampleActivity, sampleRounds } from '../../test/sampleActivity';
import { RUN_ID, sampleComponents, sampleEvent, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const END_S = 72 * 60;

function frame(elapsed: number, changes: Partial<ReplayFrame> = {}): ReplayFrame {
  return {
    run_id: RUN_ID,
    elapsed_s: elapsed,
    duration_s: END_S,
    ended: false,
    state: 'running',
    phase: 'extraction',
    checkpoint: null,
    activity: '',
    events: [],
    supervisor_decisions: [],
    ...changes,
  };
}

function openReplay(answers: Record<string, Answer>) {
  const requests = mockApi({
    [RUN]: sampleRun(),
    [`${RUN}/events?after=0`]: [sampleEvent(19, 'checkpoint_reached', { checkpoint: 'A' })],
    [`${RUN}/components`]: sampleComponents,
    ...answers,
  });
  return { requests, ...renderRoute(`/runs/${RUN_ID}/replay`) };
}

describe('the replay', () => {
  it('plays the run from its start, with the Logbook as it was then', async () => {
    openReplay({
      [`${RUN}/replay?elapsed_s=0`]: frame(0),
      [`${RUN}/activity?elapsed_s=0`]: sampleActivity(),
    });

    expect(await screen.findByText('Replay of the run of 11 Dec')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Pause' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '60×' })).toHaveAttribute('aria-pressed', 'true');
    expect(await screen.findByText('Read 2 designs')).toBeInTheDocument();
    expect(screen.getByText(/The line marks where the run waited for you/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Stop the run' })).not.toBeInTheDocument();
  });

  it('goes to the end with "Back to now"', async () => {
    const done = sampleActivity({ state: 'done', rounds: sampleRounds(6) });
    const { requests } = openReplay({
      [`${RUN}/replay?elapsed_s=0`]: frame(0),
      [`${RUN}/activity?elapsed_s=0`]: sampleActivity(),
      [`${RUN}/replay?elapsed_s=${String(END_S)}`]: frame(END_S, {
        ended: true,
        state: 'done',
        phase: 'analysis',
        events: [
          sampleEvent(31, 'phase_started', { phase: 'analysis' }),
          sampleEvent(72, 'run_finished'),
        ],
      }),
      [`${RUN}/activity?elapsed_s=${String(END_S)}`]: done,
    });

    await userEvent.click(await screen.findByRole('button', { name: 'Back to now' }));

    expect(await screen.findByText('The checks passed. The review is ready.')).toBeInTheDocument();
    expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', 'at 72 of 72 min');
    expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument();
    expect(requests.some((request) => request.path.endsWith(`elapsed_s=${String(END_S)}`))).toBe(
      true,
    );
  });

  it('says why there is no replay of a run that has not ended', async () => {
    openReplay({ [`${RUN}/replay?elapsed_s=0`]: apiError(409, 'run has not ended') });

    expect(await screen.findByRole('alert')).toHaveTextContent('There is no replay yet');
    expect(screen.getByRole('link', { name: 'Open the run' })).toHaveAttribute(
      'href',
      `/runs/${RUN_ID}`,
    );
  });
});
