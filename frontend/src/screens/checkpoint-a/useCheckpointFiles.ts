import { getActivity, getComponents, getFileText, RUN_FILES } from '../../api/runs';
import type { ActivityFeed, ComponentsFile } from '../../api/types';
import { useLoad } from '../../api/useLoad';

/** The files of checkpoint A. The activity is optional: without it the screen has no pictures. */
export type CheckpointFiles =
  | { status: 'loading' }
  | { status: 'failed'; error: unknown; retry: () => void }
  | { status: 'ready'; file: ComponentsFile; rules: string; feed: ActivityFeed | null };

const loadComponents = async (runId: string, signal: AbortSignal) =>
  (await getComponents(runId, signal)).components;
/** A textarea gives back its text with `\n` only, so the text it starts with has the same. */
const loadRules = async (runId: string, signal: AbortSignal) =>
  (await getFileText(runId, RUN_FILES.rules, signal)).replace(/\r\n?/g, '\n');
const loadActivity = (runId: string, signal: AbortSignal) => getActivity(runId, undefined, signal);

/** Loads the component file, the rules text and the activity of a run; nothing for null. */
export function useCheckpointFiles(runId: string | null): CheckpointFiles {
  const file = useLoad(loadComponents, runId);
  const rules = useLoad(loadRules, runId);
  const activity = useLoad(loadActivity, runId);
  const failed = [file, rules].find((loaded) => loaded.status === 'failed');
  if (failed?.status === 'failed') {
    const retry = () => {
      file.reload();
      rules.reload();
    };
    return { status: 'failed', error: failed.error, retry };
  }
  if (file.status !== 'ready' || rules.status !== 'ready' || activity.status === 'loading') {
    return { status: 'loading' };
  }
  const feed = activity.status === 'ready' ? activity.data : null;
  return { status: 'ready', file: file.data, rules: rules.data, feed };
}
