import { describeError, type ErrorWords } from '../../api/errorWords';
import { ApiError } from '../../api/request';

/**
 * Why a file of the checkpoint could not be opened. The run wrote both files before it stopped
 * at B, so anything but a stopped backend is a fault for the team, not a review that is not ready.
 */
export function describeLoadError(error: unknown, what: string): ErrorWords {
  const words = describeError(error, { call: 'result' });
  if (error instanceof ApiError && error.status === null) return words;
  return {
    title: `${what} could not be opened`,
    text: 'The run still waits for you. Try again in a minute; if it stays like this, send the technical detail to the team.',
    detail: words.detail,
  };
}
