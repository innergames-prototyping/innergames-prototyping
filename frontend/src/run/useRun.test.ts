import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { POLL_MS } from '../api/useLoad';
import { mockApi } from '../test/mockApi';
import { RUN_ID, sampleEvent, sampleRun } from '../test/samples';
import { useRun } from './useRun';

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const settle = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
const RUN = `/api/v1/runs/${RUN_ID}`;

it('follows a run to its end and asks only for new events', async () => {
  const states = ['running', 'done'] as const;
  let asked = 0;
  const requests = mockApi({
    [RUN]: () => sampleRun({ state: states[Math.min(asked++, 1)] }),
    [`${RUN}/events?after=0`]: [sampleEvent(1, 'phase_started'), sampleEvent(2, 'step_started')],
    // The status is done already, the last event is not there yet.
    [`${RUN}/events?after=2`]: () => (asked > 2 ? [sampleEvent(3, 'run_finished')] : []),
    [`${RUN}/events?after=3`]: [],
  });
  const { result } = renderHook(() => useRun(RUN_ID));

  await settle();
  expect(result.current).toMatchObject({ data: { run: { state: 'running' } } });

  await settle(10 * POLL_MS);

  expect(result.current).toMatchObject({
    data: { run: { state: 'done' }, events: [{ index: 1 }, { index: 2 }, { index: 3 }] },
  });
  expect(requests.map((request) => request.path.replace(RUN, ''))).toEqual([
    '',
    '/events?after=0',
    '',
    '/events?after=2',
    '',
    '/events?after=2',
  ]);
});
