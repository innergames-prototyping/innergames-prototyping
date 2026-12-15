/*
  The one place this app talks to the network.

  Everything above it works in types; everything below it is HTTP. Keeping
  that line sharp is why step 12 is a change to two files and not to twelve
  screens.

  WHERE THE REQUEST GOES, AND WHY IT DIFFERS BY SIDE.

  In the browser the path is left relative. It then hits this app's own
  server, which forwards /api/v1 to the backend, as set up in next.config.ts.
  The browser only ever sees one origin, so no CORS header is needed and the
  backend, which has none, does not have to change.

  On the server there is no such thing as a relative URL, and going out to
  our own proxy only to come back again would be a round trip for nothing.
  So the server calls the backend directly, at the same origin the proxy
  uses.

  WHAT AN ERROR MEANS HERE.

    404        asked for something that is not there. An ordinary answer,
               handed back as null, not thrown.
    other 4xx  the request was wrong. Thrown, with whatever the backend said.
    5xx        the backend broke. Thrown.
    no reply   the backend is not running, or the network is out. Thrown.

  The split matters to the screens: a null draws the "no such run" page, and
  a thrown error reaches the error boundary. See app/(shell)/error.tsx.
*/

/** How long to wait before giving up on one request. */
const TIMEOUT_MS = 15000;

/* Longer, because starting a run uploads files. */
const UPLOAD_TIMEOUT_MS = 120000;

function origin(): string {
  /*
    No window means this is running on the server. BACKEND_ORIGIN is the same
    variable next.config.ts reads, so there is one setting, not two.
  */
  if (typeof window === "undefined") {
    return process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";
  }
  return "";
}

/** A backend reply that was not ok and was not a 404. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/*
  FastAPI puts its message in a "detail" field. It can be a string or, for a
  validation failure, a list of objects. Anything else, fall back to the
  status line, because an error about an error helps nobody.
*/
async function messageFrom(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string") return detail;
      return JSON.stringify(detail);
    }
  } catch {
    /* Not JSON. The status line below is all there is. */
  }
  return `${response.status} ${response.statusText}`;
}

async function send(path: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  try {
    return await fetch(`${origin()}${path}`, {
      ...init,
      /* Run data changes while you watch it. Never serve it from a cache. */
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (cause) {
    /*
      fetch only rejects when the request could not be completed at all: the
      backend is not running, the name does not resolve, or the timeout above
      fired. None of those is an answer, so none of them is a null.
    */
    throw new ApiError(0, `The review service did not answer. ${String(cause)}`);
  }
}

/** GET, where a 404 is a real failure. */
export async function getJson<T>(path: string): Promise<T> {
  const response = await send(path, { method: "GET" }, TIMEOUT_MS);
  if (!response.ok) throw new ApiError(response.status, await messageFrom(response));
  return (await response.json()) as T;
}

/** GET, where a 404 means "there is no such thing" and is answered with null. */
export async function getJsonOrNull<T>(path: string): Promise<T | null> {
  const response = await send(path, { method: "GET" }, TIMEOUT_MS);
  if (response.status === 404) return null;
  if (!response.ok) throw new ApiError(response.status, await messageFrom(response));
  return (await response.json()) as T;
}

/** POST with no body, the shape both cancel and continue use. */
export async function postJsonOrNull<T>(path: string): Promise<T | null> {
  const response = await send(path, { method: "POST" }, TIMEOUT_MS);
  if (response.status === 404) return null;
  if (!response.ok) throw new ApiError(response.status, await messageFrom(response));
  return (await response.json()) as T;
}

/**
 * POST a multipart form. Used by startRun to upload the game files.
 *
 * Content-Type is deliberately not set: the browser has to add the multipart
 * boundary itself, and setting the header by hand removes it.
 */
export async function postForm<T>(path: string, form: FormData): Promise<T> {
  const response = await send(path, { method: "POST", body: form }, UPLOAD_TIMEOUT_MS);
  if (!response.ok) throw new ApiError(response.status, await messageFrom(response));
  return (await response.json()) as T;
}
