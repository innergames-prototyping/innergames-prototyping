import { vi } from 'vitest';

/** An answer of the fake API: JSON with status 200, or a `Response` for anything else. */
export type Answer = object | string | Response | (() => object | string | Response);

export type ApiRequest = { method: string; path: string; body: RequestInit['body'] };

function toResponse(answer: Answer): Response {
  const value: object | string = typeof answer === 'function' ? (answer as () => object)() : answer;
  if (value instanceof Response) return value.clone();
  if (typeof value === 'string') return new Response(value);
  return Response.json(value);
}

/**
 * Replaces `fetch` for one test. Keys are a path, or a method and a path, with the query string:
 * `{ '/api/v1/runs': [run], 'POST /api/v1/runs': apiError(409, 'busy') }`. A call without an
 * answer gets a 404. Returns the calls that were made, in order.
 */
export function mockApi(answers: Record<string, Answer>): ApiRequest[] {
  const requests: ApiRequest[] = [];
  vi.stubGlobal('fetch', (path: string, init: RequestInit = {}) => {
    const method = init.method ?? 'GET';
    requests.push({ method, path, body: init.body });
    const answer = answers[`${method} ${path}`] ?? (method === 'GET' ? answers[path] : undefined);
    return Promise.resolve(answer ? toResponse(answer) : apiError(404, `no answer for ${path}`));
  });
  return requests;
}

/** An error answer as FastAPI sends it. */
export function apiError(status: number, detail: string): Response {
  return Response.json({ detail }, { status });
}

/** Makes every call fail as when the backend is not running. */
export function mockUnreachableApi(): void {
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')));
}
