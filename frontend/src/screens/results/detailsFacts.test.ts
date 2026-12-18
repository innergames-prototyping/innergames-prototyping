import { describe, expect, it } from 'vitest';
import { runCost } from '../../run/runFacts';
import { sampleHeadline, sampleRun } from '../../test/samples';
import { behindThisResult } from './detailsFacts';

function detailsCost(...overrides: Parameters<typeof sampleRun>) {
  const facts = behindThisResult(sampleHeadline.headline, sampleRun(...overrides), 2);
  return facts.find((fact) => fact.label === 'Cost')?.value;
}

describe('the cost behind the result', () => {
  const reused = {
    source_run: '20261210-090000-aaaa',
    agent_cost_usd: null,
    reads_cost_usd: 0,
    analysis_cost_usd: 4.87,
  };

  it('is a lower bound for a reused reading when the Supervisor cost is unknown', () => {
    const run = { ...reused, supervisor_cost_usd: null };

    expect(detailsCost(run)).toBe('at least $4.87, reading reused');
    expect(runCost(sampleRun(run))).toBe('at least $4.87');
  });

  it('is exact for a reused reading when every cost it paid is known', () => {
    expect(detailsCost({ ...reused, supervisor_cost_usd: 0.13 })).toBe('$5.00, reading reused');
  });
});
