import { describe, expect, it } from 'vitest';
import { sampleEvent, sampleRun } from '../../test/samples';
import { analysisLines, analysisParts } from './analysisLog';

describe('the lines of the analysis', () => {
  it('join calls in a row into one line of files or of commands', () => {
    const lines = analysisLines([
      sampleEvent(1, 'tool_call', { text: 'Write D02_engine_v1.py' }),
      sampleEvent(2, 'tool_call', { text: 'Write out/D02_run.py' }),
      sampleEvent(3, 'tool_call', { text: 'Bash python D02_run.py --players 4' }),
      sampleEvent(4, 'tool_call', { text: 'Bash python -m pytest' }),
      sampleEvent(5, 'tool_call', { text: 'Bash Check the output' }),
    ]);

    expect(lines.map((line) => line.text)).toEqual(['Wrote 2 files', 'Ran 3 commands']);
    expect(lines[0]?.files).toEqual(['D02_engine_v1.py', 'D02_run.py']);
    expect(lines[1]?.detail?.text).toContain('python -m pytest');
  });

  it('say one command in its own words', () => {
    const [line] = analysisLines([sampleEvent(1, 'tool_call', { text: 'Bash Build the engine' })]);

    expect(line?.text).toBe('Build the engine');
  });

  it('read the tool calls of older runs, whose input is JSON and may be cut', () => {
    const lines = analysisLines([
      sampleEvent(1, 'tool_call', {
        text: 'Bash {"command": "ls -la && cat start.md", "description": "List the folder"}',
      }),
      sampleEvent(2, 'text', { text: 'Now the engine.' }),
      sampleEvent(3, 'tool_call', {
        text: 'Write {"file_path": "/tmp/work/engine_dev.py", "content": "#!/usr/bin/env python3\\n\\"\\"\\"Ru',
      }),
      sampleEvent(4, 'text', { text: 'Patch it.' }),
      sampleEvent(5, 'tool_call', {
        text: 'Bash {"command": "cd /tmp/work && python3 - <<\'EOF\'\\nimport re\\ns = open(',
      }),
      sampleEvent(6, 'tool_call', { text: 'SubagentHandback' }),
      sampleEvent(7, 'tool_call', { text: 'Bash {"description": "Cut \\u12", "command": "ls"}' }),
    ]);

    expect(lines.map((line) => line.text)).toEqual([
      'List the folder',
      'Now the engine.',
      'Wrote 1 file',
      'Patch it.',
      'Ran 2 commands',
    ]);
    expect(lines[0]?.detail?.text).toBe('ls -la && cat start.md');
    expect(lines[2]?.files).toEqual(['engine_dev.py']);
    expect(lines[4]?.detail?.text).toContain('cd /tmp/work');
    expect(lines[4]?.detail?.text.split('\n').at(-1)).toBe('ls');
    expect(lines.every((line) => !line.text.includes('{'))).toBe(true);
  });

  it('never say a command without a description as the line', () => {
    const [line] = analysisLines([sampleEvent(1, 'tool_call', { text: 'Bash $ cd /tmp && ls' })]);

    expect(line?.text).toBe('Ran a command');
    expect(line?.detail).toEqual({ label: 'Technical detail', text: 'cd /tmp && ls' });
  });

  it('show the first line of a long text, with the rest behind "Show all"', () => {
    const text = '1,000 games at 4 players are done.\nBatch D5-4p: seed 400000';
    const [line] = analysisLines([sampleEvent(1, 'text', { text })]);

    expect(line).toMatchObject({ actor: 'ai', text: '1,000 games at 4 players are done.' });
    expect(line?.detail).toEqual({ label: 'Show all', text });
  });

  it('say the repairs, the end and a stop in words', () => {
    const lines = analysisLines([
      sampleEvent(1, 'repair_started', { text: 'repair 1/2: M7, H7' }),
      sampleEvent(2, 'run_finished', { text: 'done' }),
      sampleEvent(3, 'run_cancelled', { text: 'cancelled' }),
    ]);

    expect(lines.map((line) => [line.actor, line.text])).toEqual([
      ['ai', 'Repair 1 of 2: fixing the failed checks M7, H7'],
      ['tool', 'The checks passed. The review is ready.'],
      ['you', 'Stopped the run'],
    ]);
  });
});

describe('the parts of the analysis', () => {
  const start = sampleEvent(10, 'phase_started', { phase: 'analysis', text: 'analysis' });
  const reading = [sampleEvent(1, 'phase_started', { phase: 'extraction' })];

  it('are one part without checkpoint B, newest line first', () => {
    const events = [...reading, start, sampleEvent(11, 'text'), sampleEvent(12, 'run_finished')];
    const parts = analysisParts(sampleRun({ verify: [] }), events);

    expect(parts.build).toBeUndefined();
    expect(parts.simulate?.lines.map((line) => line.actor)).toEqual(['tool', 'ai']);
  });

  it('split at checkpoint B', () => {
    const events = [
      start,
      sampleEvent(11, 'text', { text: 'Writing the rules out.' }),
      sampleEvent(12, 'checkpoint_reached', { checkpoint: 'B' }),
      sampleEvent(20, 'checkpoint_continued', { checkpoint: 'B' }),
      sampleEvent(21, 'text', { text: 'Simulating.' }),
    ];
    const parts = analysisParts(sampleRun({ verify: ['B'] }), events);

    expect(parts.build?.lines.map((line) => line.text)).toEqual(['Writing the rules out.']);
    expect(parts.checkedB).toBe(events[3]?.at);
    expect(parts.simulate?.lines.map((line) => line.text)).toEqual(['Simulating.']);
  });

  it('are none while the files are read', () => {
    expect(analysisParts(sampleRun({ phase: 'extraction', state: 'running' }), reading)).toEqual(
      {},
    );
  });
});
