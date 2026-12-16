/** Loading a Markdown file of a run, such as D01 or D09, for a screen that gives it a heading. */
import { getFileText, type RunFile } from '../api/runs';
import { useLoad, type Load } from '../api/useLoad';

/** The file's own first heading names the file; the screen shows its own heading instead. */
const FILE_TITLE = /^\s*#\s[^\n]*\n/;

/** One loader per file, so `useLoad` gets the same function at every render. */
const loaders = new Map<RunFile, Load<string>>();

/**
 * Loads a Markdown file of the run, without its first heading. A 404 (`isNotFound`) means this run
 * does not have the file; any other error goes to `describeError`. `reload` tries again.
 */
export function useRunMarkdown(runId: string, path: RunFile) {
  return useLoad(loaderFor(path), runId);
}

function loaderFor(path: RunFile): Load<string> {
  const known = loaders.get(path);
  if (known) return known;
  const load: Load<string> = async (runId, signal) =>
    (await getFileText(runId, path, signal)).replace(FILE_TITLE, '');
  loaders.set(path, load);
  return load;
}
