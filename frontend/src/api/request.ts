import type { paths } from './schema';

/** A call to the API that did not succeed. `errorWords.ts` turns it into words for the screen. */
export class ApiError extends Error {
  /** The HTTP status, or null when the backend did not answer. */
  readonly status: number | null;
  /** The reason the backend gave, for "Technical detail". */
  readonly detail: string;

  constructor(status: number | null, detail: string) {
    super(status === null ? detail : `${String(status)} ${detail}`);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/** A 404: this run, or this backend, does not have the part. The part is not available. */
export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

type JsonAnswer<Operation> = Operation extends {
  responses: { 200: { content: { 'application/json': infer Body } } };
}
  ? Body
  : never;

/** Every path of the API that answers a GET. */
export type GetPath = {
  [Path in keyof paths]: paths[Path] extends { get: object } ? Path : never;
}[keyof paths];

export type GetAnswer<Path extends GetPath> = paths[Path] extends { get: infer Operation }
  ? JsonAnswer<Operation>
  : never;

/**
 * GETs a path of the API, such as `/api/v1/runs/{run_id}/events`. The answer has the type the
 * backend describes for that path. `parameters` fill the braces; the others become the query.
 * Throws an `ApiError` when the call does not succeed.
 */
export async function getJson<Path extends GetPath>(
  path: Path,
  parameters: Record<string, string | number> = {},
  signal?: AbortSignal,
): Promise<GetAnswer<Path>> {
  const response = await request(fillPath(path, parameters), { signal });
  // The backend checks its answers against the models the types are generated from.
  return (await response.json()) as GetAnswer<Path>;
}

/** Fetches a URL of the API. Throws an `ApiError` unless the answer has a success status. */
export async function request(url: string, init: RequestInit = {}): Promise<Response> {
  const response = await send(url, init);
  if (response.ok) return response;
  // The proxy in vite.config.ts answers 502 when the backend is down. The backend never does.
  if (response.status === 502) throw unreachable();
  throw new ApiError(response.status, readDetail(await response.text()));
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (error) {
    // fetch fails with a TypeError when nothing answers. An aborted call is not an API error.
    if (error instanceof TypeError) throw unreachable();
    throw error;
  }
}

function unreachable(): ApiError {
  return new ApiError(null, 'The backend does not answer.');
}

function fillPath(path: string, parameters: Record<string, string | number>): string {
  const query = new URLSearchParams();
  let filled = path;
  for (const [name, value] of Object.entries(parameters)) {
    const hole = `{${name}}`;
    if (filled.includes(hole)) filled = filled.replace(hole, encodeURIComponent(value));
    else query.set(name, String(value));
  }
  return query.size > 0 ? `${filled}?${query.toString()}` : filled;
}

/** The `detail` of a FastAPI error: a string, or a list of validation errors. */
function readDetail(body: string): string {
  let answer: unknown;
  try {
    answer = JSON.parse(body);
  } catch {
    return body;
  }
  if (!isRecord(answer)) return body;
  if (typeof answer.detail === 'string') return answer.detail;
  if (Array.isArray(answer.detail)) return answer.detail.map(readValidationError).join('; ');
  return body;
}

function readValidationError(error: unknown): string {
  if (!isRecord(error) || !Array.isArray(error.loc)) return JSON.stringify(error);
  return `${error.loc.join('.')}: ${String(error.msg)}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}
