import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeAll, describe, expect, it } from 'vitest';
import type { ActivityFeed, ComponentsFile, Flag, RunStatus } from '../../api/types';
import { apiError, mockApi, type Answer, type ApiRequest } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { sampleActivity, sampleDesign } from '../../test/sampleActivity';
import { RUN_ID, sampleComponents, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const CONTINUE = `POST ${RUN}/continue`;
const RULES = '# Set up\n\nLay out the 36 map tiles.\nEach player takes a hero.\n';
const WAITING: Partial<RunStatus> = {
  state: 'waiting',
  phase: 'extraction',
  checkpoint: 'A',
  finished: null,
  verify: ['A'],
};
const FIRE_EXIT_FLAG: Flag = {
  id: 'conflicts:d007:title:1',
  type: 'conflicts',
  text: 'The second model decided the title from the picture',
  target: 'd007',
  attribute: 'title',
  versions: ['Fire Exit Card', 'Firexit Card'],
  state: 'resolved',
  resolved_by: 'second_model',
  resolution: 'Fire Exit Card',
  reason: 'The card prints it.',
  image: null,
  at: '2026-12-11T13:20:00Z',
};
const FEED: ActivityFeed = sampleActivity({
  state: 'waiting',
  designs: [sampleDesign('d007', 'Fire Exit Card')],
  flags: [FIRE_EXIT_FLAG],
});

type Setup = { view?: string; run?: Partial<RunStatus>; more?: Record<string, Answer> };

function openCheckpoint({ view = 'pieces', run = WAITING, more = {} }: Setup = {}) {
  const requests = mockApi({
    [RUN]: sampleRun(run),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/components`]: sampleComponents,
    [`${RUN}/files/results/rules.md`]: RULES,
    [`${RUN}/activity`]: FEED,
    [CONTINUE]: sampleRun({ ...WAITING, state: 'running', checkpoint: null }),
    ...more,
  });
  return { requests, ...renderRoute(`/runs/${RUN_ID}/checkpoint-a/${view}`) };
}

function continueCalls(requests: ApiRequest[]): ApiRequest[] {
  return requests.filter((request) => request.method === 'POST');
}

/** The files a continue sent, by name, as text. */
async function sentFiles(request: ApiRequest | undefined): Promise<Record<string, string>> {
  if (!(request?.body instanceof FormData)) return {};
  const files: Record<string, string> = {};
  for (const [name, value] of request.body.entries()) {
    files[name] = typeof value === 'string' ? value : await value.text();
  }
  return files;
}

async function openFireExit(user: ReturnType<typeof userEvent.setup>) {
  const roomCards = await screen.findByRole('region', { name: 'Room Card' });
  await user.click(within(roomCards).getByRole('button', { name: 'Edit Fire Exit Card' }));
  return roomCards;
}

beforeAll(() => {
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.open = true;
  };
});

describe('checkpoint A, the pieces', () => {
  it('shows each kind with its fields, and the pieces with their counts', async () => {
    openCheckpoint();

    const roomCards = await screen.findByRole('region', { name: 'Room Card' });
    expect(
      within(roomCards).getByText('50 pieces in 11 entries · back: not printed'),
    ).toBeVisible();
    const headers = within(roomCards)
      .getAllByRole('columnheader')
      .map((cell) => cell.textContent);
    expect(headers).toEqual(['Picture', 'Title', 'Card type', 'Count', 'Change']);
    const monster = within(roomCards).getAllByRole('row')[1];
    expect(monster).toHaveTextContent('Monster CardMonster Card8Edit');
    expect(screen.getByRole('link', { name: 'Pieces · 42 entries' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(screen.getByRole('button', { name: 'Open Coin' })).toBeVisible();
  });

  it('shows what the readers disagreed on first', async () => {
    openCheckpoint();

    const lookFirst = await screen.findByRole('heading', { name: 'Look at these first' });
    expect(lookFirst.parentElement).toHaveTextContent(
      'Fire Exit CardReaders disagreed on the name',
    );
    // The disputed piece is the 11th room card, but it stays in view.
    expect(screen.getByRole('button', { name: 'and 5 more room cards' })).toBeVisible();
    const fireExit = screen.getByRole('button', { name: 'Edit Fire Exit Card' }).closest('tr');
    expect(fireExit).toHaveTextContent('Fire Exit CardReaders disagreed');
  });

  it('shows the pieces without pictures when the activity cannot be read', async () => {
    openCheckpoint({ more: { [`${RUN}/activity`]: apiError(500, 'unreadable') } });

    expect(await screen.findByRole('region', { name: 'Map Tile' })).toBeVisible();
    expect(screen.queryByText('Look at these first')).not.toBeInTheDocument();
  });
});

describe('continuing', () => {
  it('approves the reading with an empty continue when nothing changed', async () => {
    const user = userEvent.setup();
    const { requests, router } = openCheckpoint();

    await user.click(await screen.findByRole('button', { name: 'Continue' }));

    await waitFor(() => expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}`));
    expect(continueCalls(requests)).toEqual([
      { method: 'POST', path: `${RUN}/continue`, body: undefined },
    ]);
  });

  it('sends only the component file when a piece changed', async () => {
    const user = userEvent.setup();
    const { requests, router } = openCheckpoint();
    const roomCards = await openFireExit(user);

    const count = within(roomCards).getByRole('textbox', { name: 'Count' });
    await user.clear(count);
    await user.type(count, '2');
    await user.click(within(roomCards).getByRole('button', { name: 'Done' }));

    expect(screen.getByText('Fire Exit Card: count 1 to 2')).toBeVisible();
    expect(within(roomCards).getByText('2, was 1')).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Send corrections and continue' }));

    await waitFor(() => expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}`));
    const files = await sentFiles(continueCalls(requests)[0]);
    expect(Object.keys(files)).toEqual(['components']);
    const sent = JSON.parse(files.components ?? '') as ComponentsFile;
    expect(sent.components.find((piece) => piece.title === 'Fire Exit Card')?.count).toBe(2);
    expect(sent.components).toHaveLength(42);
  });

  it('sends only the rules text when it changed, and both when both changed', async () => {
    const user = userEvent.setup();
    const { requests } = openCheckpoint({ view: 'rules' });

    const rules = await screen.findByRole('textbox', { name: 'Rules text' });
    await user.type(rules, 'The youngest player starts.');
    expect(screen.getByText('Rules text: 1 line changed')).toBeVisible();
    await user.click(screen.getByRole('link', { name: 'Pieces · 42 entries' }));
    await openFireExit(user);
    await user.click(screen.getByRole('button', { name: 'Remove' }));
    await user.click(screen.getByRole('button', { name: 'Send corrections and continue' }));

    await waitFor(() => expect(continueCalls(requests)).toHaveLength(1));
    const files = await sentFiles(continueCalls(requests)[0]);
    expect(files.rules).toBe(`${RULES}The youngest player starts.`);
    const sent = JSON.parse(files.components ?? '') as ComponentsFile;
    expect(sent.components).toHaveLength(41);
  });

  it('says what is wrong with a piece and sends nothing', async () => {
    const user = userEvent.setup();
    const { requests } = openCheckpoint();
    const roomCards = await openFireExit(user);

    await user.clear(within(roomCards).getByRole('textbox', { name: 'Count' }));
    await user.click(screen.getByRole('button', { name: 'Send corrections and continue' }));

    expect(within(roomCards).getByRole('alert')).toHaveTextContent(
      'The count must be a whole number, 1 or more.',
    );
    expect(
      screen.getByText(/A piece you are editing has a wrong value\. Correct it/),
    ).toBeVisible();
    expect(screen.getAllByText(/A piece you are editing has a wrong value/)).toHaveLength(1);
    expect(continueCalls(requests)).toEqual([]);
  });

  it('refuses an empty rules text', async () => {
    const user = userEvent.setup();
    const { requests } = openCheckpoint({ view: 'rules' });

    await user.clear(await screen.findByRole('textbox', { name: 'Rules text' }));
    await user.click(screen.getByRole('button', { name: 'Send corrections and continue' }));

    expect(screen.getByText(/The rules text is empty/)).toBeVisible();
    expect(continueCalls(requests)).toEqual([]);
  });

  it('keeps the changes after the run is loaded again', async () => {
    const user = userEvent.setup();
    const { requests } = openCheckpoint({ view: 'rules' });

    await user.type(await screen.findByRole('textbox', { name: 'Rules text' }), 'More.');
    const runLoads = () => requests.filter((request) => request.path === RUN).length;
    const before = runLoads();
    await waitFor(() => expect(runLoads()).toBeGreaterThan(before), { timeout: 3000 });

    expect(screen.getByRole('textbox', { name: 'Rules text' })).toHaveValue(`${RULES}More.`);
  });

  it.each([
    [409, 'run 1 is running', "This run can't continue now"],
    [422, 'components.json must be a JSON object', 'The changes could not be used'],
  ])('shows a %i in words, and keeps the changes', async (status, detail, title) => {
    const user = userEvent.setup();
    openCheckpoint({ view: 'rules', more: { [CONTINUE]: apiError(status, detail) } });

    await user.type(await screen.findByRole('textbox', { name: 'Rules text' }), 'More.');
    await user.click(screen.getByRole('button', { name: 'Send corrections and continue' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(title);
    expect(alert).toHaveTextContent(detail);
    expect(screen.getByText('Rules text: 1 line changed')).toBeVisible();
  });
});

it('says so when the run does not wait at checkpoint A', async () => {
  openCheckpoint({ run: { state: 'running', phase: 'analysis' } });

  expect(await screen.findByText('This run does not wait for you here')).toBeVisible();
  expect(screen.getByRole('link', { name: 'Open the run' })).toHaveAttribute(
    'href',
    `/runs/${RUN_ID}`,
  );
});
