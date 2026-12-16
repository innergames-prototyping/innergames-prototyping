import { describe, expect, it } from 'vitest';
import { formatTime } from '../format/format';
import { sampleRun } from '../test/samples';
import { describeEnding, describeError } from './errorWords';
import { ApiError } from './request';

describe('describeError', () => {
  it('says that InnerGames is not running when nothing answers, on any call', () => {
    const words = describeError(new ApiError(null, 'The backend does not answer.'), {
      call: 'result',
    });

    expect(words.title).toBe('InnerGames is not running');
    expect(words.text).toContain('Start InnerGames again, then try again.');
  });

  it('names the busy game when a run cannot start', () => {
    const words = describeError(new ApiError(409, 'run x is still running'), {
      call: 'startRun',
      busyGame: 'Harbour Run',
    });

    expect(words.title).toBe('Another game is being read');
    expect(words.text).toContain('Harbour Run is still running.');
  });

  it('says when the busy game started, when it is known', () => {
    const started = '2026-12-15T13:52:00Z';
    const words = describeError(new ApiError(409, 'run x is still running'), {
      call: 'startRun',
      busyGame: 'Harbour Run',
      busyStarted: started,
    });

    expect(words.text).toContain(
      `Harbour Run started at ${formatTime(started)} and is still running.`,
    );
  });

  it.each([
    [400, 'startRun', "Some files can't be used"],
    [409, 'startAnalysis', 'Another game is being read'],
    [404, 'startAnalysis', 'That run is gone'],
    [422, 'startAnalysis', "The reading of that run can't be used"],
    [409, 'continue', "This run can't continue now"],
    [422, 'continue', 'The changes could not be used'],
    [409, 'replay', 'There is no replay yet'],
    [500, 'result', 'This review could not be opened'],
    [404, 'run', 'This run is not here'],
    [418, 'run', 'Something went wrong'],
  ] as const)('has words for a %i on %s', (status, call, title) => {
    const words = describeError(new ApiError(status, 'the reason'), { call });

    expect(words.title).toBe(title);
    expect(words.detail).toBe(`${String(status)} the reason`);
  });

  it('says what a result waits for while the run goes on', () => {
    const missing = new ApiError(404, 'run x has no headline.json yet');
    const textFor = (run: Parameters<typeof sampleRun>[0]) =>
      describeError(missing, { call: 'result', run: sampleRun(run) });

    expect(textFor({ state: 'running' })).toEqual({
      title: 'The review is not ready yet',
      text: 'This run is simulating the game. The review appears here when it is done.',
    });
    expect(textFor({ state: 'running', phase: 'extraction' }).text).toContain('reading the files');
    expect(textFor({ state: 'waiting' }).text).toContain('waits for you');
  });

  it('shows how the run ended when its result will not come', () => {
    const run = sampleRun({ state: 'failed', error: 'boom' });

    const words = describeError(new ApiError(404, 'no headline'), { call: 'result', run });

    expect(words).toEqual(describeEnding(run));
  });

  it('says the review file is missing on a 404 for a done run', () => {
    const run = sampleRun({ state: 'done' });

    const words = describeError(new ApiError(404, 'no headline.json'), { call: 'result', run });

    expect(words.title).toBe('The review file is missing');
    expect(words.text).not.toContain('shape');
    expect(words.detail).toBe('404 no headline.json');
  });

  it('gives the reason per file when a refused start names them', () => {
    const detail =
      'Only PDF files, images and text files are accepted. Refused: data.bin: not a PDF, an image or a UTF-8 text file; rules.pdf: the PDF is password-protected';

    const words = describeError(new ApiError(400, detail), {
      call: 'startRun',
      fileNames: ['data.bin', 'rules.pdf', 'board.png'],
    });

    expect(words.title).toBe("Some files can't be used");
    expect(words.items).toEqual([
      'data.bin: not a PDF, an image or a UTF-8 text file',
      'rules.pdf: the PDF is password-protected',
    ]);
  });

  it('keeps the reason per file when a name or a reason holds "; "', () => {
    const detail =
      'Only readable PDFs, images and plain-text files are accepted. Refused: card.eps: a PostScript or EPS file; save it as PDF; Rules; v2.txt: the text file is empty';

    const words = describeError(new ApiError(400, detail), {
      call: 'startRun',
      fileNames: ['card.eps', 'Rules; v2.txt'],
    });

    expect(words.items).toEqual([
      'card.eps: a PostScript or EPS file; save it as PDF',
      'Rules; v2.txt: the text file is empty',
    ]);
  });

  it('finds a file whose name the browser sent with %22, %0D or %0A', () => {
    const detail =
      'Only readable PDFs, images and plain-text files are accepted. Refused: The %22big%22 rules.txt: the text file is empty; Two%0D%0Alines.txt: the text file is empty';

    const words = describeError(new ApiError(400, detail), {
      call: 'startRun',
      fileNames: ['The "big" rules.txt', 'Two\r\nlines.txt'],
    });

    expect(words.items).toEqual([
      'The "big" rules.txt: the text file is empty',
      'Two\r\nlines.txt: the text file is empty',
    ]);
  });

  it('keeps one sentence when the refusal names a file that was not sent', () => {
    const detail = 'Only PDFs are accepted. Refused: other.pdf: the PDF is damaged or not a PDF';

    const words = describeError(new ApiError(400, detail), {
      call: 'startRun',
      fileNames: ['rules.pdf'],
    });

    expect(words.items).toBeUndefined();
    expect(words.detail).toBe(`400 ${detail}`);
  });

  it('keeps one sentence for a refused start without reasons per file', () => {
    const detail = "Only PDF files (real PDFs) are accepted. Refused: ['Odd.pdf']";

    const words = describeError(new ApiError(400, detail), { call: 'startRun' });

    expect(words.text).toContain('InnerGames reads PDFs, images and plain-text files.');
    expect(words.items).toBeUndefined();
  });

  it('has words for an error that is not from the API', () => {
    expect(describeError(new Error('x is undefined'))).toMatchObject({
      title: 'Something went wrong',
      detail: 'x is undefined',
    });
  });
});

describe('describeEnding', () => {
  it('says that the checks failed, and keeps the reading', () => {
    const run = sampleRun({
      state: 'failed',
      analysis_validator: 1,
      analysis_repair_rounds: 2,
      error: 'the output check still fails after 2 repair rounds: M7, H7',
    });

    const words = describeEnding(run);

    expect(words.title).toBe('The run stopped: the simulation did not pass its checks');
    expect(words.text).toContain('even after 2 tries to fix it');
    expect(words.text).toContain('The reading of your files is kept');
    expect(words.detail).toBe(run.error);
  });

  it('says that nothing was kept when the reading failed', () => {
    const run = sampleRun({ state: 'failed', phase: 'extraction', results: [], error: 'no PDF' });

    expect(describeEnding(run).title).toBe('The run stopped: the files could not be read');
    expect(describeEnding(run).text).toContain('The reading is not kept');
  });

  it('tells an interrupted run from a cancelled one', () => {
    expect(describeEnding(sampleRun({ state: 'interrupted' })).title).toBe(
      'The run stopped when InnerGames was closed',
    );
    expect(describeEnding(sampleRun({ state: 'cancelled' })).title).toBe('You stopped this run');
  });
});
