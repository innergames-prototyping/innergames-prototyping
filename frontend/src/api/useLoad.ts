import { useCallback, useEffect, useState } from 'react';
import { ApiError } from './request';

/** How long to wait between two calls for something that still changes. */
export const POLL_MS = 2000;

/** What a screen knows of something it loads. */
export type Loaded<T> =
  | { status: 'loading' }
  | { status: 'failed'; error: unknown }
  /** `error` is set when the last refresh failed; `data` is then the last known answer. */
  | { status: 'ready'; data: T; error?: unknown };

export type Load<T> = (argument: string, signal: AbortSignal, previous?: T) => Promise<T>;

type Entry<T> = { argument: string | null; result: Loaded<T> };

/**
 * Loads something for a screen, and loads it again every two seconds while `isLive` says it can
 * still change. A failed refresh keeps the data; a live load goes on when the backend is back.
 * `argument` is mostly a run id; with null nothing is loaded yet.
 *
 * `load` and `isLive` must keep the same identity between renders: define them outside the
 * component, as the functions in `runs.ts` are.
 *
 * @example const headline = useLoad(loadHeadline, run.id);
 */
export function useLoad<T>(
  load: Load<T>,
  argument: string | null,
  isLive?: (data: T) => boolean,
): Loaded<T> & { reload: () => void } {
  const [entry, setEntry] = useState<Entry<T>>({ argument, result: { status: 'loading' } });
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => {
    setAttempt((count) => count + 1);
  }, []);

  useEffect(() => {
    if (argument === null) return;
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let last: { data: T } | undefined;

    const refresh = async () => {
      let isWorthAnother: boolean;
      try {
        const data = await load(argument, signal, last?.data);
        if (signal.aborted) return;
        last = { data };
        isWorthAnother = isLive?.(data) ?? false;
        setEntry({ argument, result: { status: 'ready', data } });
      } catch (error) {
        if (signal.aborted) return;
        isWorthAnother = isLive !== undefined && isWorthRetry(error, last !== undefined);
        setEntry((before) => ({ argument, result: keepData(before, argument, error) }));
      }
      if (isWorthAnother) timer = setTimeout(() => void refresh(), POLL_MS);
    };
    void refresh();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [load, argument, isLive, attempt]);

  const result: Loaded<T> = entry.argument === argument ? entry.result : { status: 'loading' };
  return { ...result, reload };
}

function keepData<T>(before: Entry<T>, argument: string, error: unknown): Loaded<T> {
  const { result } = before;
  const hasData = before.argument === argument && result.status === 'ready';
  return hasData ? { ...result, error } : { status: 'failed', error };
}

/** Without any data yet, only a backend that is down can get better by itself. */
function isWorthRetry(error: unknown, hasData: boolean): boolean {
  return hasData || (error instanceof ApiError && error.status === null);
}
