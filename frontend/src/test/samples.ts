/** Sample answers of the API for tests, with the recorded Lethal Dungeon run as its results. */
import recordedHeadline from '../../../backend/tests/recorded/lethal-dungeon/analysis/out/headline.json';
import recordedComponents from '../../../backend/tests/recorded/lethal-dungeon/results/components.json';
import type { ComponentsResult, HeadlineResult, RunEvent, RunStatus } from '../api/types';

export const RUN_ID = '20261211-130100-d09e';

/** A finished run. Give what differs: `sampleRun({ state: 'waiting', checkpoint: 'A' })`. */
export function sampleRun(changes: Partial<RunStatus> = {}): RunStatus {
  return {
    id: RUN_ID,
    state: 'done',
    phase: 'analysis',
    files: ['Lethal Dungeon - Cards.pdf', 'Lethal Dungeon - Rulebook.pdf'],
    started: '2026-12-11T13:01:00Z',
    finished: '2026-12-11T14:13:00Z',
    activity: 'run_finished: done',
    reply: '',
    error: '',
    results: ['results/components.json', 'results/rules.md'],
    verify: ['A'],
    checkpoint: null,
    checkpoint_files: [],
    reads_cost_usd: 0.94,
    agent_cost_usd: 1.37,
    analysis_cost_usd: 4.87,
    analysis_validator: 0,
    analysis_repair_rounds: 0,
    supervisor_decisions: [],
    supervisor_cost_usd: 0,
    ...changes,
  };
}

export function sampleEvent(
  index: number,
  kind: RunEvent['kind'],
  changes: Partial<RunEvent> = {},
): RunEvent {
  const at = new Date(Date.UTC(2026, 11, 11, 13, index)).toISOString();
  return { index, at, kind, text: kind, ...changes };
}

// JSON imports widen literals such as "enum" to string, so the types need one step over unknown.
export const sampleHeadline = {
  schema_version: 1,
  run_id: RUN_ID,
  headline: recordedHeadline,
} as unknown as HeadlineResult;

export const sampleComponents = {
  schema_version: 1,
  run_id: RUN_ID,
  components: recordedComponents,
} as unknown as ComponentsResult;
