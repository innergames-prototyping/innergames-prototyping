import { describe, expect, it, vi } from 'vitest';
import { apiError, mockApi, mockUnreachableApi } from '../test/mockApi';
import { ApiError, getJson } from './request';

async function failure(call: Promise<unknown>): Promise<ApiError> {
  const error: unknown = await call.catch((reason: unknown) => reason);
  if (!(error instanceof ApiError)) throw new Error('the call did not fail with an ApiError');
  return error;
}

const getRun = () => getJson('/api/v1/runs/{run_id}', { run_id: 'a b' });

describe('getJson', () => {
  it('fills the path, sends the rest as query and returns the JSON', async () => {
    const requests = mockApi({ '/api/v1/runs/r%2F1/events?after=3': [{ index: 4 }] });

    const events = await getJson('/api/v1/runs/{run_id}/events', { run_id: 'r/1', after: 3 });

    expect(events).toEqual([{ index: 4 }]);
    expect(requests).toHaveLength(1);
  });

  it('keeps the status and the reason of an error answer', async () => {
    mockApi({ '/api/v1/runs/a%20b': apiError(409, 'run x is still running') });

    const error = await failure(getRun());

    expect(error).toMatchObject({ status: 409, detail: 'run x is still running' });
  });

  it('joins the messages of a validation error', async () => {
    const detail = [
      { loc: ['query', 'after'], msg: 'Input should be a valid integer' },
      { loc: ['body', 'files'], msg: 'Field required' },
    ];
    mockApi({ '/api/v1/runs/a%20b': Response.json({ detail }, { status: 422 }) });

    const error = await failure(getRun());

    expect(error.detail).toBe(
      'query.after: Input should be a valid integer; body.files: Field required',
    );
  });

  it('keeps the text of an error answer that is not JSON', async () => {
    mockApi({ '/api/v1/runs/a%20b': new Response('Internal Server Error', { status: 500 }) });

    expect(await failure(getRun())).toMatchObject({ status: 500, detail: 'Internal Server Error' });
  });

  it('has no status when nothing answers', async () => {
    mockUnreachableApi();

    expect((await failure(getRun())).status).toBeNull();
  });

  it('has no status when the proxy says that the backend does not answer', async () => {
    mockApi({ '/api/v1/runs/a%20b': new Response('', { status: 502 }) });

    expect((await failure(getRun())).status).toBeNull();
  });

  it('passes on an aborted call as it is', async () => {
    const aborted = new DOMException('stopped', 'AbortError');
    vi.stubGlobal('fetch', () => Promise.reject(aborted));

    await expect(getRun()).rejects.toBe(aborted);
  });
});
