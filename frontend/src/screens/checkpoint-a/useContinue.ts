import { useState } from 'react';
import { useNavigate } from 'react-router';
import { approveCheckpoint, sendCorrections } from '../../api/runs';
import { usePost } from '../../api/usePost';
import type { ComponentsFile } from '../../api/types';
import { paths } from '../../app/paths';
import { useRunContext } from '../../run/RunContext';
import { prepareCorrections } from './corrections';
import type { CheckpointDraft } from './useCheckpointDraft';

/** The state of "Continue": what is wrong before sending, or the answer of the API. */
export type Sending = {
  send: () => Promise<void>;
  isSending: boolean;
  problems: string[];
  error: unknown;
};

/** Why "Continue" sent nothing while a piece is being edited with a wrong value. */
export const STILL_EDITING =
  'A piece you are editing has a wrong value. Correct it, then press Done.';

/**
 * Continues the run: without changes it approves the reading, else it sends the changed files.
 * After that the run goes on, so the screen goes to the run's progress.
 */
export function useContinue(
  file: ComponentsFile,
  originalRules: string,
  draft: CheckpointDraft,
): Sending {
  const { run, reload } = useRunContext();
  const navigate = useNavigate();
  const post = usePost();
  const [problems, setProblems] = useState<string[]>([]);

  const send = async () => {
    const pieces = draft.finishEditing();
    const prepared = pieces
      ? prepareCorrections({ file, pieces, originalRules, rules: draft.rules })
      : { corrections: null, problems: [STILL_EDITING] };
    setProblems(prepared.problems);
    post.clearError();
    if (prepared.corrections === null) return;
    const { corrections } = prepared;
    const hasCorrections = Object.keys(corrections).length > 0;
    const sent = await post.send(() =>
      hasCorrections ? sendCorrections(run.id, corrections) : approveCheckpoint(run.id),
    );
    if (sent === undefined) return;
    reload();
    void navigate(paths.run(run.id));
  };
  return { send, isSending: post.isBusy, problems, error: post.error };
}
