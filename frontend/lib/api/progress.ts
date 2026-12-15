/*
  Turns a RunStatus from the backend into what the Processing screen draws.

  This is a pure function. It does no fetching, so it can be reasoned about
  and checked on its own, and the screen stays about layout.

  THE BAR IS AN ESTIMATE. This is a known limit, written down rather than
  hidden. The backend reports `state` and `phase`. It does not report a percentage,
  and it does not report "step 2 of 3". Those are the wireframe's idea, not
  the backend's. So the position below is worked out from the phase, which
  means it moves in three jumps rather than smoothly. Nothing here is a
  measured number, and no percentage is shown to the user as if it were one.
  If the team later adds a real progress field, this file is the only place
  that changes.

  The three steps are the ones the wireframe names on the Import and
  Processing screens.
*/

import type { RunProgress, RunStatus } from "./types";

export const RUN_STEPS = [
  "Add the game files",
  "Prepare the run",
  "Read the review",
] as const;

/*
  The same three steps written as what is happening now.

  Figma names them twice and differently. The side panel lists "Prepare the
  run"; the line above the bar reads "Step 2 of 3, preparing the run". Both
  wordings are real, so both live here rather than one being bent into the
  other by a string trick that would break on the next step name.

  RunStatus from the backend carries an activity field, which says what the
  run is doing right now rather than which of three steps it is on. Step 12
  started using it for a run in progress, with this list as the fallback for
  an empty one and for every other state.

  It goes into the sentence as the backend wrote it, bar the capital on the
  first word, which lib/format.ts drops so the line still reads as one
  sentence. An acronym keeps its capitals.
*/
export const RUN_ACTIVITY = [
  "adding the game files",
  "preparing the run",
  "reading the review",
] as const;

/** Where the bar sits during each phase. A position, not a measurement. */
const PHASE_POSITION: Record<string, number> = {
  extraction: 0.35,
  analysis: 0.75,
};

export function toRunProgress(status: RunStatus): RunProgress {
  const stepCount = RUN_STEPS.length;

  if (status.state === "done") {
    return {
      stepIndex: 3,
      stepCount,
      stepLabel: RUN_STEPS[2],
      activity: RUN_ACTIVITY[2],
      fraction: 1,
      state: status.state,
      canViewResults: true,
      problem: null,
    };
  }

  if (status.state === "failed" || status.state === "cancelled" || status.state === "interrupted") {
    return {
      stepIndex: 2,
      stepCount,
      stepLabel: RUN_STEPS[1],
      activity: RUN_ACTIVITY[1],
      /* A stopped run has no honest position, so the bar shows nothing. */
      fraction: null,
      state: status.state,
      canViewResults: false,
      problem: status.error || `The run ${status.state}.`,
    };
  }

  /*
    Running, or waiting at a checkpoint. The run is on step 2 either way: the
    files are in, the review is not ready. A waiting run is holding for an
    answer, which is worth saying rather than pretending it is still working.
  */
  return {
    stepIndex: 2,
    stepCount,
    stepLabel: RUN_STEPS[1],
    activity: status.activity.trim() || RUN_ACTIVITY[1],
    fraction: status.state === "waiting" ? null : (PHASE_POSITION[status.phase] ?? null),
    state: status.state,
    canViewResults: false,
    problem: null,
  };
}
