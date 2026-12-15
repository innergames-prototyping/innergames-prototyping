import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeAll, describe, expect, it } from 'vitest';
import type { RunStatus } from '../../api/types';
import { apiError, mockApi, type Answer, type ApiRequest } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { sampleDossier, sampleMissingNumbers } from '../../test/sampleCheckpointB';
import { RUN_ID, sampleComponents, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const CONTINUE = `POST ${RUN}/continue`;
const WAITING_B: Partial<RunStatus> = {
  state: 'waiting',
  phase: 'analysis',
  checkpoint: 'B',
  verify: ['B'],
  finished: null,
};

type Setup = { run?: Partial<RunStatus>; view?: string; more?: Record<string, Answer> };

function openCheckpoint({ run = WAITING_B, view = 'durations', more = {} }: Setup = {}) {
  const requests = mockApi({
    [RUN]: sampleRun(run),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/components`]: sampleComponents,
    [`${RUN}/missing-numbers`]: sampleMissingNumbers,
    [`${RUN}/files/analysis/out/D01_rules_dossier.md`]: sampleDossier,
    [CONTINUE]: sampleRun({ ...WAITING_B, state: 'running', checkpoint: null }),
    ...more,
  });
  return { requests, ...renderRoute(`/runs/${RUN_ID}/checkpoint-b/${view}`) };
}

const continueCalls = (requests: ApiRequest[]) =>
  requests.filter((request) => request.method === 'POST');

beforeAll(() => {
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.open = false;
  };
});

describe('the durations and questions', () => {
  it('shows each assumed duration by category, with its source', async () => {
    openCheckpoint();

    const setup = (await screen.findByText('Setup')).closest('tr');
    expect(setup).not.toBeNull();
    expect(within(setup as HTMLElement).getByText('Set up, once per game')).toBeInTheDocument();
    expect(within(setup as HTMLElement).getByText('12:00')).toBeInTheDocument();
    expect(within(setup as HTMLElement).getByText('Assumed')).toBeInTheDocument();
    expect(screen.getByText('Move · Move step, per step')).toBeInTheDocument();
    expect(screen.getByText('Every duration is assumed')).toBeInTheDocument();
  });

  it('asks about each point where the rules leave a choice', async () => {
    openCheckpoint();

    expect(await screen.findByText('Can two heroes stand on one tile?')).toBeInTheDocument();
    expect(screen.getByText('Read as: Yes')).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Your answer to I1' })).toBeInTheDocument();
  });

  it('says when the analysis scaled the durations from the designer’s earlier times', async () => {
    const inferred = {
      ...sampleMissingNumbers,
      timings_file: '01_timings.json',
      rows: sampleMissingNumbers.rows.map((row) => ({ ...row, value_source: 'inferred' })),
    };
    openCheckpoint({ more: { [`${RUN}/missing-numbers`]: inferred } });

    expect(
      await screen.findByText('Some durations are scaled from your times'),
    ).toBeInTheDocument();
    expect(screen.getAllByText('Inferred')).toHaveLength(2);
  });

  it('says so when the durations cannot be opened, and tries again', async () => {
    openCheckpoint({ more: { [`${RUN}/missing-numbers`]: apiError(500, 'D03 does not match') } });

    expect(await screen.findByText('The durations could not be opened')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });
});

describe('the rules as the analysis read them', () => {
  it('shows the rules dossier with the key to its tags', async () => {
    openCheckpoint({ view: 'rules' });

    expect(await screen.findByRole('heading', { name: 'Turn structure' })).toBeInTheDocument();
    expect(
      screen.getByText('Each turn has a move, a play and a monster phase.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/\[L\] the analysis's reading/)).toBeInTheDocument();
  });
});

describe('starting the simulation', () => {
  it('approves with an empty continue and goes to the run’s progress', async () => {
    const { requests, router } = openCheckpoint();

    await userEvent.click(await screen.findByRole('button', { name: 'Start the simulation' }));

    await waitFor(() => expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}`));
    expect(continueCalls(requests)).toEqual([
      { method: 'POST', path: `${RUN}/continue`, body: undefined },
    ]);
  });

  it('sends the designer’s numbers, answers and note, also from the rules view', async () => {
    const { requests, router } = openCheckpoint();
    await userEvent.type(
      await screen.findByRole('textbox', { name: 'Move, your fast time' }),
      '0:15',
    );
    await userEvent.type(screen.getByRole('textbox', { name: 'Move, your slow time' }), '0:30');
    await userEvent.click(screen.getByRole('button', { name: 'Add a timed game' }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Players, game 1' }), '4');
    await userEvent.type(screen.getByRole('textbox', { name: 'Play, minutes, game 1' }), '42');
    await userEvent.click(screen.getByRole('checkbox', { name: 'First game for them, game 1' }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Your answer to I2' }), 'No.');
    await userEvent.type(screen.getByRole('textbox', { name: /Anything else/ }), 'Fast players.');

    await userEvent.click(screen.getByRole('link', { name: 'How the rules were read' }));
    await screen.findByRole('heading', { name: 'Turn structure' });
    const input = screen
      .getByRole('heading', { name: 'Your input' })
      .closest('section') as HTMLElement;
    expect(
      within(input)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Move: 0:15 to 0:30', '1 timed game', '1 answer', 'A note']);
    await userEvent.click(within(input).getByRole('button', { name: 'Start the simulation' }));

    await waitFor(() => expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}`));
    const [sent] = continueCalls(requests);
    expect(JSON.parse(typeof sent?.body === 'string' ? sent.body : '')).toEqual({
      timings: {
        schema: 'timings_v1',
        categories: { move: { min_s: 15, max_s: 30 } },
        sessions: [{ player_count: 4, play_min: 42, setup_min: null, first_play: true }],
      },
      answers: ['I2: No.'],
      note: 'Fast players.',
    });
  });

  it('names a wrong time next to its field and sends nothing', async () => {
    const { requests } = openCheckpoint();
    const fast = await screen.findByRole('textbox', { name: 'Move, your fast time' });
    await userEvent.type(fast, '15');

    await userEvent.click(screen.getByRole('button', { name: 'Start the simulation' }));

    expect(await screen.findByText('Write minutes and seconds, such as 0:15.')).toBeInTheDocument();
    expect(screen.getByText('Give a slow time too.')).toBeInTheDocument();
    expect(fast).toHaveAttribute('aria-invalid', 'true');
    expect(fast).toHaveFocus();
    expect(
      screen.getByText("Some numbers can't be used: see the note under each. Nothing was sent."),
    ).toBeInTheDocument();
    expect(continueCalls(requests)).toEqual([]);
  });

  it('shows a 422 in the designer’s words and stays on the checkpoint', async () => {
    const refused = apiError(422, '01_timings.json needs schema timings_v1');
    const { router } = openCheckpoint({ more: { [CONTINUE]: refused } });

    await userEvent.click(await screen.findByRole('button', { name: 'Start the simulation' }));

    expect(await screen.findByText('The changes could not be used')).toBeInTheDocument();
    expect(screen.getByText(/01_timings.json needs schema timings_v1/)).toBeInTheDocument();
    expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}/checkpoint-b/durations`);
  });

  it('shows a 409 in the designer’s words', async () => {
    openCheckpoint({ more: { [CONTINUE]: apiError(409, 'run is not waiting') } });

    await userEvent.click(await screen.findByRole('button', { name: 'Start the simulation' }));

    expect(await screen.findByText("This run can't continue now")).toBeInTheDocument();
  });
});

describe('a run that does not wait at checkpoint B', () => {
  it('goes to the screen for its state', async () => {
    const { router } = openCheckpoint({
      run: { ...WAITING_B, checkpoint: 'A', phase: 'extraction' },
    });

    await waitFor(() =>
      expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}/checkpoint-a/pieces`),
    );
  });
});
