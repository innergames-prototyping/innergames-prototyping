import { ApiError } from '../../api/request';

/** A 404: this run, or this backend, does not have the part. The part is not available. */
export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}
