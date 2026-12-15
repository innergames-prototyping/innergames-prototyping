/*
  Every backend URL the frontend will ever call, in one place.

  These are read from backend/app/extraction/api.py on branch `staging`, which
  is the code that actually runs. None of them is invented. Nothing here is
  called yet: step 12 replaces the mock bodies in index.ts with fetches to
  these, and this file is the only place a path is written down.

  Two routers exist, both in that one file:

    /api/v1/extractions   router       listing, status, events, files, cancel
    /api/v1/runs          runs_router  starting a run, and the result readers

  CAREFUL, and this needs confirming with Youri.
  docs/backend/pipeline-flow.md lists GET /api/v1/runs, GET /api/v1/runs/{id}
  and POST /api/v1/runs/{id}/cancel. Those three are NOT in the code. The code
  has them under /api/v1/extractions instead. The paths below follow the code,
  not the table, because the code is what answers a request. Checked by listing
  every route decorator in api.py; there are no other routers in the backend.
*/

const BASE = "/api/v1";

function runPath(runId: string, suffix = ""): string {
  return `${BASE}/runs/${encodeURIComponent(runId)}${suffix}`;
}

function extractionPath(runId: string, suffix = ""): string {
  return `${BASE}/extractions/${encodeURIComponent(runId)}${suffix}`;
}

export const endpoints = {
  /** POST, multipart: files, and optional timings, focus, verify, new_extraction. */
  startRun: (): string => `${BASE}/runs`,

  /** GET. Returns every run. The list the Saved games screen is built from. */
  listRuns: (): string => `${BASE}/extractions`,

  /** GET. One run's status. */
  runStatus: (runId: string): string => extractionPath(runId),

  /** POST. Ends a running or waiting run as cancelled. */
  cancelRun: (runId: string): string => extractionPath(runId, "/cancel"),

  /** GET. The run's log, from index `after` onwards. */
  runEvents: (runId: string, after = 0): string =>
    `${extractionPath(runId, "/events")}?after=${after}`,

  /** POST. Approves or steers a run waiting at a checkpoint. */
  continueRun: (runId: string): string => runPath(runId, "/continue"),

  /** GET. The playtime review. Returns HeadlineResult. */
  headline: (runId: string): string => runPath(runId, "/headline"),

  /** GET. The questions for the designer, from the same headline file. */
  designerQuestions: (runId: string): string =>
    runPath(runId, "/designer-questions"),

  /** GET. The numbers the run had to assume or infer. */
  missingNumbers: (runId: string): string => runPath(runId, "/missing-numbers"),
} as const;
