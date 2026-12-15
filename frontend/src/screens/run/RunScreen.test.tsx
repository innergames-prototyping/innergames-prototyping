import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeAll, describe, expect, it } from 'vitest';
import type { RunEvent, RunStatus } from '../../api/types';
import { apiError, mockApi, type Answer } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleComponents, sampleEvent, sampleRun } from '../../test/samples';
import { sampleActivity, sampleRounds } from '../../test/sampleActivity';

const RUN = `/api/v1/runs/${RUN_ID}`;
const MOMENT_AT = '2026-12-11T13:20:00Z';
const READING: Partial<RunStatus> = {
  state: 'running',
  phase: 'extraction',
  results: [],
  finished: null,
};

type Setup = {
  run?: Partial<RunStatus>;
  events?: RunEvent[];
  activity?: Answer;
  more?: Record<string, Answer>;
};

function openRun({ run = {}, events = [], activity = sampleActivity(), more = {} }: Setup) {
  const status = sampleRun(run);
  const requests = mockApi({
    [RUN]: status,
    [`${RUN}/events?after=0`]: events,
    [`${RUN}/components`]: sampleComponents,
    [`${RUN}/activity`]: activity,
    ...more,
  });
  return { requests, ...renderRoute(`/runs/${RUN_ID}`) };
}

beforeAll(() => {
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.open = false;
  };
});

describe('a run that reads its files', () => {
  it('shows the round, the time left and the Logbook, newest on top', async () => {
    openRun({ run: READING });

    expect(await screen.findByText('Round 3 of 5')).toBeInTheDocument();
    expect(screen.getByText('Reading your files. Newest on top.')).toBeInTheDocument();
    expect(screen.getByText('About 6 to 9 min left')).toBeInTheDocument();
    const chapters = screen.getAllByRole('heading', { level: 2 }).map((title) => title.textContent);
    expect(chapters.slice(0, 4)).toEqual([
      'Reading every piece',
      '3Reading every piece',
      '2Cutting out the pieces',
      '1Looking through your files',
    ]);
    expect(screen.getByText('Read 2 designs')).toBeInTheDocument();
    expect(screen.getByText('The time left comes from 31 earlier runs.')).toBeInTheDocument();
  });

  it('shows the pieces of the run folder, also when their names have spaces', async () => {
    openRun({ run: READING });

    const [caption] = await screen.findAllByText('Spike Trap Card', { selector: 'figcaption' });
    expect(caption?.closest('figure')?.querySelector('img')).toHaveAttribute(
      'src',
      `${RUN}/files/work/skill/work/items/d001%20front.png`,
    );
  });

  it('still works when parts of the activity are missing', async () => {
    const bare = sampleActivity({
      rounds: sampleRounds(1),
      time_left: null,
      log: [],
      designs: [],
      kinds: [],
      regions: [],
      parts: [{ name: 'log', state: 'missing', reason: 'no session file' }],
    });
    openRun({ run: READING, activity: bare });

    expect(await screen.findByText('No time estimate yet')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Found so far' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Stop the run' })).toBeInTheDocument();
  });

  it('keeps asking for the activity while the reading has no rounds yet', async () => {
    let calls = 0;
    const activity = () => {
      calls += 1;
      return calls === 1 ? sampleActivity({ rounds: [], log: [] }) : sampleActivity();
    };
    openRun({ run: READING, activity });

    expect(await screen.findByText('Round 3 of 5', {}, { timeout: 3000 })).toBeInTheDocument();
    expect(calls).toBeGreaterThan(1);
  });

  it('keeps its state and buttons when the activity cannot be loaded', async () => {
    openRun({ run: READING, activity: apiError(500, 'session.jsonl is broken') });

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The Logbook of the reading could not be loaded',
    );
    expect(screen.getByText('Reading your files. Newest on top.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Stop the run' })).toBeInTheDocument();
  });

  it('says InnerGames is not running when the activity gets no answer', async () => {
    openRun({ run: READING, activity: apiError(502, 'proxy error') });

    expect(await screen.findByRole('alert')).toHaveTextContent('InnerGames is not running');
  });

  it('leaves out a count of reads it does not know, instead of 0', async () => {
    const counts = { ...sampleActivity().counts, designs_read: null };
    openRun({ run: READING, activity: sampleActivity({ counts }) });

    expect(await screen.findByText(/min so far/)).toHaveTextContent(/· 1 of 2 rules blocks read$/);
    expect(screen.queryByText(/of 3 designs/)).not.toBeInTheDocument();
  });
});

describe('stopping a run', () => {
  it('asks first, and says the reading is not kept', async () => {
    const { requests } = openRun({
      run: { ...READING, reads_cost_usd: 0.31 },
      more: { [`POST ${RUN}/cancel`]: sampleRun({ state: 'cancelled' }) },
    });

    expect(await screen.findByText(/\$0\.94 for the readers so far/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Stop the run' }));
    const dialog = screen.getByRole('dialog', { name: 'Stop this run?' });
    expect(dialog).toHaveTextContent('What has been read so far is not kept.');
    expect(dialog).toHaveTextContent('The readers have cost $0.94 so far.');

    await userEvent.click(within(dialog).getByRole('button', { name: 'Keep running' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(requests.some((request) => request.method === 'POST')).toBe(false);

    await userEvent.click(screen.getByRole('button', { name: 'Stop the run' }));
    const again = screen.getByRole('dialog');
    await userEvent.click(within(again).getByRole('button', { name: 'Stop the run' }));
    expect(requests.some((request) => request.path === `${RUN}/cancel`)).toBe(true);
  });

  it('says the reading is kept once the files are read', async () => {
    openRun({ run: { state: 'running', phase: 'analysis', finished: null } });

    await userEvent.click(await screen.findByRole('button', { name: 'Stop the run' }));
    expect(screen.getByRole('dialog')).toHaveTextContent('The reading of your files is kept');
  });
});

describe('a run that waits or ended', () => {
  it('leads a waiting run to its checkpoint', async () => {
    const reached = sampleEvent(19, 'checkpoint_reached', { checkpoint: 'A' });
    openRun({
      run: {
        state: 'waiting',
        phase: 'extraction',
        checkpoint: 'A',
        finished: null,
        analysis_cost_usd: 0,
      },
      events: [reached],
      activity: sampleActivity({ state: 'waiting', rounds: sampleRounds(6) }),
    });

    const link = await screen.findByRole('link', { name: 'Check the pieces' });
    expect(link).toHaveAttribute('href', `/runs/${RUN_ID}/checkpoint-a/pieces`);
    expect(screen.getByText(/Waiting since/)).toHaveTextContent('ran 18 min · $2.31');
  });

  it('offers the review and the replay of a done run', async () => {
    const events = [
      sampleEvent(30, 'checkpoint_continued', { checkpoint: 'A' }),
      sampleEvent(31, 'phase_started', { phase: 'analysis' }),
      sampleEvent(40, 'text', { text: 'The engine plays a full game.' }),
      sampleEvent(72, 'run_finished'),
    ];
    openRun({ events, activity: sampleActivity({ state: 'done', rounds: sampleRounds(6) }) });

    expect(await screen.findByRole('link', { name: 'Read the review' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Replay the run' })).toHaveAttribute(
      'href',
      `/runs/${RUN_ID}/replay`,
    );
    expect(screen.getByText('Done in 1 h 12 min · $7.18')).toBeInTheDocument();
    expect(screen.getByText('The engine plays a full game.')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '✓You checked the pieces' })).toBeInTheDocument();
    expect(await screen.findByText(/pieces in 2 kinds, and the rules text/)).toBeInTheDocument();
  });

  it('lists the kinds of the component list when no piece was cut out of the files', async () => {
    const components = {
      ...sampleComponents,
      components: {
        game: { title: 'Test Game' },
        component_kinds: [
          { id: 'die', name: 'Die' },
          { id: 'card', name: 'Event Card' },
        ],
        components: [
          { kind: 'card', count: 12 },
          { kind: 'card', count: 3 },
          { kind: 'die', count: 2 },
        ],
      },
    };
    const results = [{ path: 'results/components.json', at: MOMENT_AT, size: 1, entries: 3 }];
    openRun({
      activity: sampleActivity({ state: 'done', rounds: sampleRounds(6), kinds: [], results }),
      more: { [`${RUN}/components`]: components },
    });

    expect(await screen.findByText('17 pieces in 2 kinds, and the rules text')).toBeInTheDocument();
    expect(screen.getByText('Die 2 · Event Card 15')).toBeInTheDocument();
  });

  it('simulates a failed run again on its reading', async () => {
    const { router } = openRun({
      run: { state: 'failed', error: 'analysis output check failed' },
      more: { 'POST /api/v1/runs/analysis': sampleRun({ id: 'next-run', state: 'running' }) },
    });

    await userEvent.click(await screen.findByRole('button', { name: 'Simulate again' }));
    expect(router.state.location.pathname).toBe('/runs/next-run');
  });

  it('asks to import the files again when the reading is not kept', async () => {
    openRun({
      run: { state: 'cancelled', phase: 'extraction', results: [] },
      activity: sampleActivity({ state: 'cancelled' }),
    });

    expect(await screen.findByRole('link', { name: 'Import the files again' })).toHaveAttribute(
      'href',
      '/import',
    );
    expect(await screen.findByText('Stopped the run')).toBeInTheDocument();
  });

  it('shows the reading of the run it reuses, with its pictures', async () => {
    const source = '20261201-090000-abcd';
    const { requests } = openRun({
      run: { state: 'running', finished: null, source_run: source },
      activity: apiError(404, 'no reading here'),
      more: { [`/api/v1/runs/${source}/activity`]: sampleActivity({ state: 'done' }) },
    });

    expect(await screen.findByRole('link', { name: 'Open that run' })).toHaveAttribute(
      'href',
      `/runs/${source}`,
    );
    expect(requests.some((request) => request.path === `${RUN}/activity`)).toBe(false);
  });
});
