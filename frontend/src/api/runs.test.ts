import { describe, expect, it } from 'vitest';
import { mockApi } from '../test/mockApi';
import {
  approveCheckpoint,
  fileUrl,
  getFileText,
  sendCorrections,
  sendSteering,
  startAnalysis,
  startRun,
} from './runs';

const CONTINUE = 'POST /api/v1/runs/r1/continue';

async function fileText(form: BodyInit | null | undefined, name: string): Promise<string> {
  const file = form instanceof FormData ? form.get(name) : null;
  if (!(file instanceof File)) throw new Error(`the form has no file ${name}`);
  return file.text();
}

describe('the calls that start or continue a run', () => {
  it('sends the files and the checkpoints of a new run', async () => {
    const requests = mockApi({ 'POST /api/v1/runs': { id: 'r1' } });
    const files = [new File(['%PDF-1'], 'rules.pdf'), new File(['%PDF-2'], 'cards.pdf')];

    expect((await startRun({ files, verify: ['A', 'B'] })).id).toBe('r1');

    const form = requests[0]?.body;
    if (!(form instanceof FormData)) throw new Error('the body is not a form');
    expect(form.getAll('files').map((file) => (file as File).name)).toEqual([
      'rules.pdf',
      'cards.pdf',
    ]);
    expect(form.getAll('verify')).toEqual(['A', 'B']);
  });

  it('starts an analysis on an earlier run', async () => {
    const requests = mockApi({ 'POST /api/v1/runs/analysis': { id: 'r2' } });

    await startAnalysis('r1', ['B']);

    expect(requests[0]?.body).toBe('{"source_run":"r1","verify":["B"]}');
  });

  it('approves a checkpoint with an empty body', async () => {
    const requests = mockApi({ [CONTINUE]: { id: 'r1' } });

    await approveCheckpoint('r1');

    expect(requests[0]).toEqual({ method: 'POST', path: '/api/v1/runs/r1/continue' });
  });

  it('sends only the corrected file at checkpoint A', async () => {
    const requests = mockApi({ [CONTINUE]: { id: 'r1' } });

    await sendCorrections('r1', { rules: 'Draw one card.' });

    const form = requests[0]?.body;
    expect(await fileText(form, 'rules')).toBe('Draw one card.');
    expect(form instanceof FormData && form.has('components')).toBe(false);
  });

  it('sends the steering of checkpoint B as JSON', async () => {
    const requests = mockApi({ [CONTINUE]: { id: 'r1' } });

    await sendSteering('r1', { answers: ['I3: every time'], note: 'Two classes' });

    expect(requests[0]?.body).toBe('{"answers":["I3: every time"],"note":"Two classes"}');
  });
});

describe('the files of a run', () => {
  it('gives a URL for an image, with the folders kept', () => {
    expect(fileUrl('r1', 'work/skill/page 1#a.png')).toBe(
      '/api/v1/runs/r1/files/work/skill/page%201%23a.png',
    );
  });

  it('reads a text file', async () => {
    mockApi({ '/api/v1/runs/r1/files/results/rules.md': '# Rules' });

    expect(await getFileText('r1', 'results/rules.md')).toBe('# Rules');
  });
});
