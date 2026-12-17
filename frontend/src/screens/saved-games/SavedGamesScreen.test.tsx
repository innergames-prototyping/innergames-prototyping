import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { RunStatus } from '../../api/types';
import { apiError, mockApi, type Answer } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { sampleComponents, sampleHeadline, sampleRun } from '../../test/samples';

const HARBOUR = ['Harbour Run - Rules.pdf', 'Harbour Run - Cards.pdf'];

const doneRun = sampleRun({ id: '20261211-140100-aaaa', started: '2026-12-11T14:01:00Z' });
const failedRun = sampleRun({
  id: '20261209-103000-bbbb',
  started: '2026-12-09T10:30:00Z',
  state: 'failed',
  analysis_validator: 1,
  analysis_cost_usd: 3.71,
});
const waitingRun = sampleRun({
  id: '20261213-090000-cccc',
  started: '2026-12-13T09:00:00Z',
  files: HARBOUR,
  state: 'waiting',
  phase: 'extraction',
  checkpoint: 'A',
  results: [],
  agent_cost_usd: null,
  analysis_cost_usd: 0,
});

function runsAt(runs: RunStatus[], answers: Record<string, Answer> = {}) {
  mockApi({
    '/api/v1/runs': runs,
    [`/api/v1/runs/${doneRun.id}/headline`]: sampleHeadline,
    ...answers,
  });
  renderRoute('/games');
}

const headlineOf = (runId: string) => `/api/v1/runs/${runId}/headline`;
const gameHeading = (name: string) => screen.findByRole('button', { name });

/** The row of the `index`th run of `game`, the newest first. */
function runRow(game: string, index: number): HTMLElement {
  const table = within(screen.getByRole('table', { name: `Runs of ${game}` }));
  const row = table.getAllByRole('row').slice(1)[index];
  if (row === undefined) throw new Error(`${game} has no run ${String(index)}`);
  return row;
}

describe('saved games', () => {
  it('groups the runs per game, the game with the newest run first', async () => {
    runsAt([waitingRun, doneRun, failedRun]);

    await gameHeading('Harbour Run');
    const games = screen.getAllByRole('heading', { level: 2 }).map((each) => each.textContent);
    expect(games.slice(0, 2)).toEqual(['Harbour Run', 'Lethal Dungeon']);
    expect(
      screen.getByText('Two games prepared. Open one to read its playtime review.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Not reviewed yet · 1 run')).toBeInTheDocument();
    expect(
      await screen.findByText('Last review 28 min at 4 players, short · 2 runs'),
    ).toBeInTheDocument();
  });

  it('shows the runs of the chosen game, newest first, each with its state and result', async () => {
    runsAt([waitingRun, doneRun, failedRun]);

    await userEvent.click(await gameHeading('Lethal Dungeon'));

    const done = runRow('Lethal Dungeon', 0);
    const failed = runRow('Lethal Dungeon', 1);
    expect(done).toHaveTextContent('11 Dec');
    expect(within(done).getByText('Done')).toBeInTheDocument();
    expect(await within(done).findByText('28 min at 4 players, short')).toBeInTheDocument();
    expect(done).toHaveTextContent('$7.18');
    expect(failed).toHaveTextContent('9 Dec');
    expect(within(failed).getByText('Failed')).toBeInTheDocument();
    expect(failed).toHaveTextContent('The simulation did not pass its checks');
    expect(failed).toHaveTextContent('$6.02');
  });

  it('opens each run where it stands', async () => {
    runsAt([waitingRun, doneRun, failedRun]);

    await gameHeading('Harbour Run');
    expect(within(runRow('Harbour Run', 0)).getByRole('link', { name: 'Open' })).toHaveAttribute(
      'href',
      `/runs/${waitingRun.id}/checkpoint-a/pieces`,
    );
    await userEvent.click(await gameHeading('Lethal Dungeon'));
    const done = runRow('Lethal Dungeon', 0);
    const failed = runRow('Lethal Dungeon', 1);
    expect(within(done).getByRole('link', { name: 'Open' })).toHaveAttribute(
      'href',
      `/runs/${doneRun.id}/results/overview`,
    );
    expect(within(failed).getByRole('link', { name: 'Open' })).toHaveAttribute(
      'href',
      `/runs/${failedRun.id}`,
    );
  });

  it('opens the newest run of a game from the game itself', async () => {
    runsAt([waitingRun, doneRun, failedRun]);

    await gameHeading('Harbour Run');
    expect(screen.getByRole('link', { name: 'Open Lethal Dungeon' })).toHaveAttribute(
      'href',
      `/runs/${doneRun.id}/results/overview`,
    );
  });

  it('puts a run that only simulated again with the game it took the reading from', async () => {
    const again = sampleRun({
      id: '20261212-080000-dddd',
      started: '2026-12-12T08:00:00Z',
      files: [],
      source_run: doneRun.id,
      state: 'cancelled',
    });
    runsAt([waitingRun, again, doneRun]);

    await userEvent.click(await gameHeading('Lethal Dungeon'));
    expect(runRow('Lethal Dungeon', 1)).toHaveTextContent('11 Dec');
    expect(screen.queryByText('Game without a name')).not.toBeInTheDocument();
  });

  it('names a game by the title in its component file, also when its files do not', async () => {
    const generic = { ...doneRun, files: ['Cards.pdf', 'Rulebook.pdf'] };
    runsAt([generic], { [`/api/v1/runs/${doneRun.id}/components`]: sampleComponents });

    expect(await gameHeading('Lethal Dungeon')).toBeInTheDocument();
    expect(screen.queryByText('Cards')).not.toBeInTheDocument();
  });

  it('names a game by its files when its component file does not load', async () => {
    runsAt([waitingRun, { ...doneRun, files: ['Cards.pdf', 'Rulebook.pdf'] }]);

    expect(await gameHeading('Harbour Run')).toBeInTheDocument();
    expect(await gameHeading('Cards')).toBeInTheDocument();
  });

  it('shows the state of a done run whose review cannot be read, not 0 or an error', async () => {
    runsAt([doneRun, failedRun], {
      [`/api/v1/runs/${doneRun.id}/headline`]: apiError(500, 'broken headline'),
    });

    await gameHeading('Lethal Dungeon');
    const done = runRow('Lethal Dungeon', 0);
    expect(within(done).getByText('Done')).toBeInTheDocument();
    expect(await within(done).findByText('No figures to show')).toBeInTheDocument();
    expect(screen.getByText('Last review 11 Dec · 2 runs')).toBeInTheDocument();
    expect(screen.queryByText(/0 min/)).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('asks for the review of the newest done run per game, and all of the chosen game', async () => {
    const olderDone = sampleRun({ id: '20261210-090000-dddd', started: '2026-12-10T09:00:00Z' });
    const harbourDone = sampleRun({ ...waitingRun, state: 'done', checkpoint: null });
    const harbourOlder = sampleRun({ ...harbourDone, id: '20261208-090000-ffff' });
    const runs = [doneRun, olderDone, harbourDone, harbourOlder];
    const requests = mockApi({
      '/api/v1/runs': runs,
      ...Object.fromEntries(runs.map((run) => [headlineOf(run.id), sampleHeadline])),
    });
    const headlines = () =>
      requests.filter((call) => call.path.endsWith('/headline')).map((call) => call.path);
    renderRoute('/games');

    await gameHeading('Harbour Run');
    await within(runRow('Harbour Run', 1)).findByText('28 min at 4 players, short');
    expect(headlines().toSorted()).toEqual(
      [harbourDone.id, harbourOlder.id, doneRun.id].map(headlineOf).toSorted(),
    );

    await userEvent.click(await gameHeading('Lethal Dungeon'));
    await within(runRow('Lethal Dungeon', 1)).findByText('28 min at 4 players, short');
    expect(headlines().toSorted()).toEqual(runs.map((run) => headlineOf(run.id)).toSorted());
  });

  it('shows the last review of the chosen game at the right', async () => {
    runsAt([doneRun]);

    const card = within(await screen.findByRole('region', { name: 'Last review' }));
    expect(await card.findByText('28 min')).toBeInTheDocument();
    expect(card.getByText('at 4 players, play time only')).toBeInTheDocument();
    expect(card.getByText('100%')).toBeInTheDocument();
    expect(card.getByText('of games end within 60 min')).toBeInTheDocument();
  });

  it('says a running run blocks a new one and a waiting one does not', async () => {
    const running = sampleRun({
      id: '20261214-140100-eeee',
      started: '2026-12-14T14:01:00Z',
      state: 'running',
      phase: 'extraction',
      agent_cost_usd: null,
      analysis_cost_usd: 0,
      results: [],
    });
    runsAt([running, waitingRun, doneRun]);

    await userEvent.click(await gameHeading('Lethal Dungeon'));
    const row = runRow('Lethal Dungeon', 0);
    expect(within(row).getByText('Running')).toBeInTheDocument();
    expect(row).toHaveTextContent('Reading the files');
    expect(row).toHaveTextContent('$0.94 so far');
    expect(within(row).getByRole('link', { name: 'Follow' })).toHaveAttribute(
      'href',
      `/runs/${running.id}`,
    );
    expect(
      screen.getByText(
        'You can start a new run when Lethal Dungeon is done. Harbour Run waits for you, which does not block anything.',
      ),
    ).toBeInTheDocument();
  });

  it('leads to Import a game when there are no runs', async () => {
    runsAt([]);

    expect(
      await screen.findByText('No games here yet. Import a game to start a playtime review.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose files' })).toHaveAttribute('href', '/import');
  });

  it('names every file type that Import a game takes when there are no runs', async () => {
    runsAt([]);

    expect(
      await screen.findByText(
        'PDFs, images and plain-text files, several at once. Save Word files as PDF first.',
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/as PDF files\.$/)).not.toBeInTheDocument();
  });
});
