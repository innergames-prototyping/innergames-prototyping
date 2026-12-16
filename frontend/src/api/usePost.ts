import { useState } from 'react';

/** A POST that a button starts. */
export type Post = {
  /**
   * Sends the POST that `post` makes. Returns its answer, or undefined when it failed: `error`
   * then says why. It stays busy after an answer, as the screen moves on or closes.
   */
  send: <T>(post: () => Promise<T>) => Promise<T | undefined>;
  isBusy: boolean;
  /** Why the last POST failed, for `describeError`; null when it did not. */
  error: unknown;
  clearError: () => void;
};

/** The state of a POST of the run API: busy while it runs, and its error when it fails. */
export function usePost(): Post {
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function send<T>(post: () => Promise<T>): Promise<T | undefined> {
    setIsBusy(true);
    setError(null);
    try {
      return await post();
    } catch (caught) {
      setError(caught);
      setIsBusy(false);
      return undefined;
    }
  }

  return { send, isBusy, error, clearError: () => setError(null) };
}
