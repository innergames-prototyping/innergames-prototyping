/** The calls of the run API, `docs/backend/pipeline-flow.md`. Each throws an `ApiError`. */
import { getJson, request } from './request';
import type { Checkpoint, CheckpointBSteering, ComponentsFile, RunStatus } from './types';

/** The files of a run that screens read, most of them with `getFileText`. */
export const RUN_FILES = {
  rules: 'results/rules.md',
  rulesDossier: 'analysis/out/D01_rules_dossier.md',
  limitations: 'analysis/out/D09_limitations.md',
  designerQuestions: 'analysis/out/D10_designer_questions.md',
  dataNeeded: 'analysis/out/D11_data_needed.md',
  components: 'results/components.json',
} as const;

/** A file of `RUN_FILES`. */
export type RunFile = (typeof RUN_FILES)[keyof typeof RUN_FILES];

export const listRuns = (signal?: AbortSignal) => getJson('/api/v1/runs', {}, signal);

export const getRun = (runId: string, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}', { run_id: runId }, signal);

/** The events with an index above `after`. */
export const getEvents = (runId: string, after: number, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/events', { run_id: runId, after }, signal);

/** The finished run as it was `elapsedS` seconds after its start. */
export const getReplayFrame = (runId: string, elapsedS: number, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/replay', { run_id: runId, elapsed_s: elapsedS }, signal);

/** What the extraction of a run produced: the Logbook. With `elapsedS`, as it was then. */
export const getActivity = (runId: string, elapsedS?: number, signal?: AbortSignal) =>
  getJson(
    '/api/v1/runs/{run_id}/activity',
    elapsedS === undefined ? { run_id: runId } : { run_id: runId, elapsed_s: elapsedS },
    signal,
  );

export const getHeadline = (runId: string, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/headline', { run_id: runId }, signal);

export const getComponents = (runId: string, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/components', { run_id: runId }, signal);

export const getDesignerQuestions = (runId: string, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/designer-questions', { run_id: runId }, signal);

export const getMissingNumbers = (runId: string, signal?: AbortSignal) =>
  getJson('/api/v1/runs/{run_id}/missing-numbers', { run_id: runId }, signal);

/** The URL of a file in the run folder, for an `<img>` or a link. */
export function fileUrl(runId: string, path: string): string {
  const encodedPath = path.split('/').map(encodeURIComponent).join('/');
  return `/api/v1/runs/${encodeURIComponent(runId)}/files/${encodedPath}`;
}

/** The content of a text file in the run folder. */
export async function getFileText(
  runId: string,
  path: string,
  signal?: AbortSignal,
): Promise<string> {
  const response = await request(fileUrl(runId, path), { signal });
  return response.text();
}

/** Starts a run on uploaded files. It waits for a person at the checkpoints in `verify`. */
export function startRun(start: { files: File[]; verify: Checkpoint[] }): Promise<RunStatus> {
  const form = new FormData();
  for (const file of start.files) form.append('files', file);
  for (const checkpoint of start.verify) form.append('verify', checkpoint);
  return post('/api/v1/runs', form);
}

/** Simulates again on the reading of an earlier run. Such a run has no checkpoint A. */
export function startAnalysis(sourceRun: string, verify: 'B'[] = []): Promise<RunStatus> {
  return post('/api/v1/runs/analysis', { source_run: sourceRun, verify });
}

/** Continues a waiting run without changes. */
export function approveCheckpoint(runId: string): Promise<RunStatus> {
  return post(continuePath(runId));
}

/** Continues a run at checkpoint A with a corrected rules text, component file, or both. */
export function sendCorrections(
  runId: string,
  corrected: { rules?: string; components?: ComponentsFile },
): Promise<RunStatus> {
  const form = new FormData();
  if (corrected.rules !== undefined) {
    form.append('rules', new File([corrected.rules], 'rules.md'));
  }
  if (corrected.components !== undefined) {
    form.append('components', new File([JSON.stringify(corrected.components)], 'components.json'));
  }
  return post(continuePath(runId), form);
}

/** Continues a run at checkpoint B with the designer's numbers, answers or note. */
export function sendSteering(runId: string, steering: CheckpointBSteering): Promise<RunStatus> {
  return post(continuePath(runId), steering);
}

/** Stops a running or waiting run. A run that ended stays as it is. */
export function cancelRun(runId: string): Promise<RunStatus> {
  return post(`/api/v1/runs/${encodeURIComponent(runId)}/cancel`);
}

function continuePath(runId: string): string {
  return `/api/v1/runs/${encodeURIComponent(runId)}/continue`;
}

/** Every POST of the run API answers with the status of the run. */
async function post(url: string, body?: FormData | object): Promise<RunStatus> {
  const response = await request(url, postInit(body));
  return (await response.json()) as RunStatus;
}

function postInit(body?: FormData | object): RequestInit {
  if (body === undefined) return { method: 'POST' };
  if (body instanceof FormData) return { method: 'POST', body };
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}
