import { describe, expect, it } from 'vitest';
import { sampleEvent, sampleRun } from '../test/samples';
import { gameName, hasReading, isEnded, runCost } from './runFacts';
import { runSteps } from './runSteps';

describe('gameName', () => {
  it('is the title in the component file when there is one', () => {
    expect(gameName(sampleRun(), 'Harbour Run')).toBe('Harbour Run');
  });

  it('is what the uploaded file names share', () => {
    expect(gameName(sampleRun())).toBe('Lethal Dungeon');
  });

  it('is the first file name when the names share nothing', () => {
    expect(gameName(sampleRun({ files: ['cards.pdf', 'rules.pdf'] }))).toBe('cards');
  });

  it('says when a run has no files of its own', () => {
    expect(gameName(sampleRun({ files: [] }))).toBe('Game without a name');
  });
});

describe('the state of a run', () => {
  it('has ended unless it runs or waits', () => {
    expect(isEnded(sampleRun({ state: 'running' }))).toBe(false);
    expect(isEnded(sampleRun({ state: 'waiting' }))).toBe(false);
    expect(isEnded(sampleRun({ state: 'interrupted' }))).toBe(true);
  });

  it('keeps its reading only when both files of the reading are there', () => {
    expect(hasReading(sampleRun())).toBe(true);
    expect(hasReading(sampleRun({ results: ['results/rules.md'] }))).toBe(false);
  });
});

describe('run cost', () => {
  it("includes the Supervisor's cost", () => {
    expect(runCost(sampleRun({ supervisor_cost_usd: 0.4 }))).toBe('$7.58');
  });

  it("shows the cost as a lower bound when the Supervisor's cost is unknown", () => {
    expect(runCost(sampleRun({ supervisor_cost_usd: null }))).toBe('at least $7.18');
  });

  it('shows the reading cost as a lower bound when the analysis cost is unknown', () => {
    expect(runCost(sampleRun({ analysis_cost_usd: null }))).toBe('at least $2.31');
  });

  it('has no known cost when the reading was reused and the analysis cost is unknown', () => {
    expect(
      runCost(
        sampleRun({
          source_run: '20261210-090000-aaaa',
          agent_cost_usd: null,
          reads_cost_usd: 0,
          analysis_cost_usd: null,
        }),
      ),
    ).toBeNull();
  });

  it('has no known cost before any cost is known', () => {
    expect(
      runCost(
        sampleRun({
          state: 'running',
          phase: 'extraction',
          agent_cost_usd: null,
          reads_cost_usd: null,
          analysis_cost_usd: 0,
          supervisor_cost_usd: 0,
        }),
      ),
    ).toBeNull();
  });
});

describe('runSteps', () => {
  const summary = (...input: Parameters<typeof runSteps>) =>
    runSteps(...input).map((step) => `${step.state}: ${step.label}${step.isYou ? ' (you)' : ''}`);

  it('shows the reading as the current step', () => {
    const run = sampleRun({ state: 'running', phase: 'extraction', verify: ['A'] });

    expect(summary(run, [])).toEqual([
      'done: Add the game files',
      'current: Read the files',
      'next: Check the pieces and rules text (you)',
      'next: Simulate the game',
      'next: Read the review',
    ]);
  });

  it('stops at the person at checkpoint A', () => {
    const run = sampleRun({ state: 'waiting', phase: 'extraction', checkpoint: 'A' });

    expect(summary(run, [])[2]).toBe('current: Check the pieces and rules text (you)');
  });

  it('builds the game before checkpoint B', () => {
    const run = sampleRun({ state: 'running', verify: ['B'] });

    expect(summary(run, [])).toEqual([
      'done: Add the game files',
      'done: Read the files',
      'current: Build the game from the rules',
      'next: Check durations and questions (you)',
      'next: Simulate the game',
      'next: Read the review',
    ]);
  });

  it('simulates after a person continued at checkpoint B', () => {
    const run = sampleRun({ state: 'running', verify: ['B'] });
    const events = [sampleEvent(1, 'checkpoint_continued', { checkpoint: 'B' })];

    expect(summary(run, events)[4]).toBe('current: Simulate the game');
  });

  it('has every step done when the run is done', () => {
    expect(runSteps(sampleRun(), []).every((step) => step.state === 'done')).toBe(true);
  });
});
