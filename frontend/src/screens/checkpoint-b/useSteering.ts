import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { approveCheckpoint, sendSteering } from '../../api/runs';
import { paths, type CheckpointBView } from '../../app/paths';
import { useRunContext } from '../../run/RunContext';
import type { DurationGroup } from './durations';
import { checkDraft, emptyDraft, type Draft, type FieldErrors } from './steering';

type Sending = { status: 'idle' } | { status: 'sending' } | { status: 'failed'; error: unknown };

export type SteeringForm = {
  draft: Draft;
  setDraft: (change: (draft: Draft) => Draft) => void;
  /** Shown once the designer tried to start, and kept up to date while they correct. */
  errors: FieldErrors;
  sending: Sending;
  start: () => void;
};

/**
 * The form of checkpoint B and its send. Both views share it, so nothing typed is lost when the
 * designer switches. After `continue` the run's progress shows.
 */
export function useSteering(view: CheckpointBView, groups: DurationGroup[]): SteeringForm {
  const { run, reload } = useRunContext();
  const navigate = useNavigate();
  const [draft, setDraft] = useState(emptyDraft);
  const [hasTried, setHasTried] = useState(false);
  const [sending, setSending] = useState<Sending>({ status: 'idle' });
  const [focusRequest, setFocusRequest] = useState(0);
  const focused = useRef(0);
  const checked = checkDraft(draft, groups);
  const hasErrors = Object.keys(checked.errors).length > 0;

  // The fields are in the durations view: go there first, then focus the first wrong one.
  useEffect(() => {
    if (focused.current === focusRequest || view !== 'durations') return;
    focused.current = focusRequest;
    document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [focusRequest, view]);

  const send = async () => {
    setSending({ status: 'sending' });
    try {
      if (checked.steering === null) await approveCheckpoint(run.id);
      else await sendSteering(run.id, checked.steering);
      reload();
      void navigate(paths.run(run.id));
    } catch (error) {
      setSending({ status: 'failed', error });
    }
  };

  const start = () => {
    if (sending.status === 'sending') return;
    setHasTried(true);
    if (!hasErrors) {
      void send();
      return;
    }
    setFocusRequest((count) => count + 1);
    if (view !== 'durations') void navigate(paths.checkpointB(run.id, 'durations'));
  };

  return { draft, setDraft, errors: hasTried ? checked.errors : {}, sending, start };
}
