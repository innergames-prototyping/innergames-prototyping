import type { RunEvent, RunStatus } from '../api/types';

/** A step of "What happens next". `isYou` marks the steps where the run waits for the person. */
export type Step = { label: string; state: 'done' | 'current' | 'next'; isYou?: boolean };

/** What the steps depend on. A `ReplayFrame` with the run's `verify` has it too. */
type Progress = Pick<RunStatus, 'state' | 'phase' | 'checkpoint' | 'verify'>;

const READ = 'Read the files';
const CHECK_PIECES = 'Check the pieces and rules text';
const BUILD = 'Build the game from the rules';
const CHECK_DURATIONS = 'Check durations and questions';
const SIMULATE = 'Simulate the game';

/**
 * The steps of a run, with the one it is at or stopped at. The checkpoints are steps only when
 * the run stops there; with checkpoint B the analysis is two steps, before and after it.
 */
export function runSteps(run: Progress, events: RunEvent[]): Step[] {
  const labels = [
    'Add the game files',
    READ,
    ...(run.verify.includes('A') ? [CHECK_PIECES] : []),
    ...(run.verify.includes('B') ? [BUILD, CHECK_DURATIONS] : []),
    SIMULATE,
    'Read the review',
  ];
  const current = run.state === 'done' ? labels.length : labels.indexOf(currentStep(run, events));
  return labels.map((label, i) => ({
    label,
    state: i < current ? 'done' : i === current ? 'current' : 'next',
    isYou: label === CHECK_PIECES || label === CHECK_DURATIONS,
  }));
}

function currentStep(run: Progress, events: RunEvent[]): string {
  if (run.checkpoint === 'A') return CHECK_PIECES;
  if (run.checkpoint === 'B') return CHECK_DURATIONS;
  if (run.phase === 'extraction') return READ;
  const isPastB = events.some(
    (event) => event.kind === 'checkpoint_continued' && event.checkpoint === 'B',
  );
  return run.verify.includes('B') && !isPastB ? BUILD : SIMULATE;
}
