import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { ApiError } from './request';
import { POLL_MS, useLoad } from './useLoad';

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const settle = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
const isAlwaysLive = () => true;

it('loads once when the answer does not change any more', async () => {
  const load = vi.fn(() => Promise.resolve('answer'));
  const { result } = renderHook(() => useLoad(load, 'run-1'));
  expect(result.current.status).toBe('loading');

  await settle(10 * POLL_MS);

  expect(result.current).toMatchObject({ status: 'ready', data: 'answer' });
  expect(load).toHaveBeenCalledTimes(1);
});

it('loads again while the answer is live, with the previous answer', async () => {
  const load = vi.fn((_id: string, _signal: AbortSignal, previous = 0) =>
    Promise.resolve(previous + 1),
  );
  const isBelowThree = (data: number) => data < 3;
  const { result } = renderHook(() => useLoad(load, 'run-1', isBelowThree));

  await settle(10 * POLL_MS);

  expect(result.current).toMatchObject({ status: 'ready', data: 3 });
  expect(load).toHaveBeenCalledTimes(3);
});

it('keeps the last answer when a refresh fails, and goes on after it', async () => {
  const error = new ApiError(null, 'down');
  const load = vi.fn<() => Promise<string>>();
  load.mockResolvedValueOnce('first').mockRejectedValueOnce(error).mockResolvedValue('second');
  const { result } = renderHook(() => useLoad(load, 'run-1', isAlwaysLive));

  await settle(POLL_MS);
  expect(result.current).toMatchObject({ status: 'ready', data: 'first', error });

  await settle(POLL_MS);
  expect(result.current).toMatchObject({ status: 'ready', data: 'second' });
  expect(result.current).not.toHaveProperty('error');
});

it('waits for a backend that is down, but does not repeat a refused call', async () => {
  const isDown = vi.fn(() => Promise.reject(new ApiError(null, 'down')));
  const isRefused = vi.fn(() => Promise.reject(new ApiError(404, 'unknown run')));
  renderHook(() => useLoad(isDown, 'run-1', isAlwaysLive));
  const refused = renderHook(() => useLoad(isRefused, 'run-1', isAlwaysLive));

  await settle(2 * POLL_MS);

  expect(isDown).toHaveBeenCalledTimes(3);
  expect(isRefused).toHaveBeenCalledTimes(1);
  expect(refused.result.current.status).toBe('failed');
});

it('loads again when the person asks for it', async () => {
  const load = vi.fn<() => Promise<string>>();
  load.mockRejectedValueOnce(new ApiError(500, 'broken')).mockResolvedValue('answer');
  const { result } = renderHook(() => useLoad(load, 'run-1'));
  await settle();
  expect(result.current.status).toBe('failed');

  act(() => {
    result.current.reload();
  });
  await settle();

  expect(result.current).toMatchObject({ status: 'ready', data: 'answer' });
});

it('never shows the answer of another run', async () => {
  const load = (id: string) => Promise.resolve(id);
  const { result, rerender } = renderHook(({ id }) => useLoad(load, id), {
    initialProps: { id: 'run-1' },
  });
  await settle();

  rerender({ id: 'run-2' });
  expect(result.current.status).toBe('loading');

  await settle();
  expect(result.current).toMatchObject({ data: 'run-2' });
});

it('stops when the screen closes', async () => {
  const load = vi.fn(() => Promise.resolve('answer'));
  const { unmount } = renderHook(() => useLoad(load, 'run-1', isAlwaysLive));
  await settle();

  unmount();
  await settle(5 * POLL_MS);

  expect(load).toHaveBeenCalledTimes(1);
});
