import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { formatTime } from '../../format/format';
import { apiError, mockApi, mockUnreachableApi, type ApiRequest } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { sampleRun } from '../../test/samples';

const NEW_RUN = '20261215-100000-n3w0';
const BUSY_RUN = '20261215-135200-b5y1';

const pdf = (name: string, size = 2_100_000) =>
  new File(['%PDF-1.7\n', new Uint8Array(size - 9)], name, { type: 'application/pdf' });

// The picker's `accept` would keep a refused file out before the screen sees it.
const user = () => userEvent.setup({ applyAccept: false });

const startButton = () => screen.getByRole('button', { name: 'Start the review' });
function filesAdded(): HTMLElement {
  const card = screen.getByRole('heading', { name: 'Files added' }).closest('section');
  if (!card) throw new Error('no card Files added');
  return card;
}

async function addFiles(...files: File[]) {
  await user().upload(screen.getByLabelText('Choose files'), files);
  await screen.findAllByText(files[files.length - 1]?.name ?? '');
}

function sentForm(requests: ApiRequest[]): FormData {
  const post = requests.find((call) => call.method === 'POST' && call.path === '/api/v1/runs');
  if (!(post?.body instanceof FormData)) throw new Error('no POST /api/v1/runs with a form');
  return post.body;
}

afterEach(() => {
  vi.useRealTimers();
});

describe('Import a game', () => {
  it('starts with no files, both checkpoints on and the review not startable', () => {
    mockApi({});
    renderRoute('/import');

    expect(screen.getByRole('heading', { level: 1, name: 'Import a game' })).toBeInTheDocument();
    expect(screen.getByText('Drag game files here')).toBeInTheDocument();
    expect(screen.getByRole('checkbox', { name: /The pieces and rules text/ })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: /Durations and rules questions/ })).toBeChecked();
    expect(startButton()).toBeDisabled();
    expect(screen.getByRole('link', { name: 'Back to saved games' })).toHaveAttribute(
      'href',
      '/games',
    );
  });

  it('lists the added files with their size, and removes one', async () => {
    mockApi({});
    renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'), pdf('Cards.pdf', 4_800_000));

    expect(within(filesAdded()).getByText('Rulebook.pdf')).toBeInTheDocument();
    expect(within(filesAdded()).getByText('4.8 MB')).toBeInTheDocument();
    expect(startButton()).toBeEnabled();

    await user().click(screen.getByRole('button', { name: 'Remove Rulebook.pdf' }));
    expect(within(filesAdded()).queryByText('Rulebook.pdf')).not.toBeInTheDocument();
    expect(within(filesAdded()).getByText('Cards.pdf')).toBeInTheDocument();
  });

  it('takes the files of a drop', async () => {
    mockApi({});
    renderRoute('/import');

    fireEvent.drop(screen.getByText('Drag game files here'), {
      dataTransfer: { files: [pdf('Dropped.pdf')], items: [] },
    });

    await screen.findByText('Dropped.pdf');
    expect(within(filesAdded()).getByText('Dropped.pdf')).toBeInTheDocument();
  });

  it('takes a dropped item without an entry as a file', async () => {
    mockApi({});
    renderRoute('/import');
    const item = { kind: 'file', getAsFile: () => pdf('Made by a page.pdf') };

    fireEvent.drop(screen.getByText('Drag game files here'), {
      dataTransfer: { files: [], items: [item] },
    });

    expect(await screen.findByText('Made by a page.pdf')).toBeInTheDocument();
  });

  it('keeps a drop next to the drop zone from opening the file in the tab', () => {
    mockApi({});
    renderRoute('/import');

    const isKept = !fireEvent.drop(screen.getByRole('heading', { name: 'Import a game' }));

    expect(isKept).toBe(true);
  });

  it('says per file why it is refused, and starts when they are removed', async () => {
    mockApi({});
    renderRoute('/import');

    await addFiles(
      pdf('Rulebook.pdf'),
      new File([new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00])], 'Room cards.docx'),
      new File(['<html>'], 'Round cards.pdf'),
    );

    expect(screen.getByRole('alert')).toHaveTextContent("2 files can't be used");
    expect(screen.getByText('A Word file. Save it as PDF and add it again.')).toBeInTheDocument();
    expect(
      screen.getByText('Named .pdf, but it is not a PDF inside. Export it as PDF again.'),
    ).toBeInTheDocument();
    expect(startButton()).toBeDisabled();

    await user().click(screen.getByRole('button', { name: 'Remove Room cards.docx' }));
    await user().click(screen.getByRole('button', { name: 'Remove Round cards.pdf' }));

    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(startButton()).toBeEnabled();
  });

  it('adds the same file once, and refuses another file with the same name', async () => {
    mockApi({});
    renderRoute('/import');
    const rulebook = pdf('Rulebook.pdf');

    await addFiles(rulebook);
    await addFiles(rulebook);
    expect(within(filesAdded()).getAllByText('Rulebook.pdf')).toHaveLength(1);

    await addFiles(pdf('Rulebook.pdf', 900_000));
    expect(within(filesAdded()).getAllByText('Rulebook.pdf')).toHaveLength(2);
    expect(screen.getByText(/Another file has this name/)).toBeInTheDocument();
    expect(startButton()).toBeDisabled();
  });

  it('starts the run with the files and checkpoints, then follows it', async () => {
    const requests = mockApi({
      'POST /api/v1/runs': sampleRun({ id: NEW_RUN, state: 'running', phase: 'extraction' }),
    });
    const { router } = renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'), pdf('Cards.pdf'));
    await user().click(screen.getByRole('checkbox', { name: /Durations and rules questions/ }));
    await user().click(startButton());

    await vi.waitFor(() => {
      expect(router.state.location.pathname).toBe(`/runs/${NEW_RUN}`);
    });
    const form = sentForm(requests);
    expect(form.getAll('files').map((file) => (file as File).name)).toEqual([
      'Rulebook.pdf',
      'Cards.pdf',
    ]);
    expect(form.getAll('verify')).toEqual(['A']);
  });

  it('sends both checkpoints when they stay on', async () => {
    const requests = mockApi({ 'POST /api/v1/runs': sampleRun({ id: NEW_RUN, state: 'running' }) });
    const { router } = renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'));
    await user().click(startButton());

    await vi.waitFor(() => {
      expect(router.state.location.pathname).toBe(`/runs/${NEW_RUN}`);
    });
    expect(sentForm(requests).getAll('verify')).toEqual(['A', 'B']);
  });

  it('shows the refusal of the API in words, with what it said', async () => {
    mockApi({
      'POST /api/v1/runs': apiError(
        400,
        "Only PDF files (real PDFs) are accepted. Refused: ['Odd.pdf']",
      ),
    });
    renderRoute('/import');

    await addFiles(pdf('Odd.pdf'));
    await user().click(startButton());

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent("Some files can't be used");
    expect(alert).toHaveTextContent("Refused: ['Odd.pdf']");
  });

  it('lists the reason per refused file, also when a name holds "; "', async () => {
    mockApi({
      'POST /api/v1/runs': apiError(
        400,
        'Only readable PDFs, images and plain-text files are accepted. Refused: Rules; v2.pdf: the PDF is password-protected',
      ),
    });
    renderRoute('/import');

    await addFiles(pdf('Rules; v2.pdf'), pdf('Cards.pdf'));
    await user().click(startButton());

    const alert = await screen.findByRole('alert');
    expect(
      within(alert)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Rules; v2.pdf: the PDF is password-protected']);
  });

  it('names the busy game, links to it, and lets the review start when it is done', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const started = '2026-12-15T13:52:00Z';
    let busyState: 'running' | 'done' = 'running';
    const busyRun = () =>
      sampleRun({
        id: BUSY_RUN,
        state: busyState,
        phase: 'extraction',
        files: ['Harbour Run - Rules.pdf', 'Harbour Run - Cards.pdf'],
        started,
        results: [],
      });
    mockApi({
      'POST /api/v1/runs': apiError(409, `run ${BUSY_RUN} is still running`),
      '/api/v1/runs': () => [sampleRun(), busyRun()],
      [`/api/v1/runs/${BUSY_RUN}`]: busyRun,
    });
    renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'));
    await user().click(startButton());

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Another game is being read');
    expect(alert).toHaveTextContent(
      `Harbour Run started at ${formatTime(started)} and is still running.`,
    );
    expect(within(alert).getByRole('link', { name: 'Follow Harbour Run' })).toHaveAttribute(
      'href',
      `/runs/${BUSY_RUN}`,
    );
    expect(startButton()).toBeDisabled();

    await addFiles(pdf('Cards.pdf'));
    expect(screen.getByRole('alert')).toHaveTextContent('Another game is being read');
    expect(startButton()).toBeDisabled();

    busyState = 'done';
    await act(() => vi.advanceTimersByTimeAsync(5_000));

    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(startButton()).toBeEnabled();
  });

  it('says it could not find the busy game when the list of runs fails', async () => {
    mockApi({
      'POST /api/v1/runs': apiError(409, `run ${BUSY_RUN} is still running`),
      '/api/v1/runs': apiError(500, 'runs folder is broken'),
    });
    renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'));
    await user().click(startButton());

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Another game is being read');
    expect(alert).toHaveTextContent('InnerGames could not say which game is running');
    expect(alert).toHaveTextContent('500 runs folder is broken');
  });

  it('says so when InnerGames is not running', async () => {
    mockUnreachableApi();
    renderRoute('/import');

    await addFiles(pdf('Rulebook.pdf'));
    await user().click(startButton());

    expect(await screen.findByRole('alert')).toHaveTextContent('InnerGames is not running');
  });
});
