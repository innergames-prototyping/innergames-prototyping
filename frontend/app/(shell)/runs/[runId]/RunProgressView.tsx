"use client";

import { useEffect, useState } from "react";
import {
  Button,
  ButtonLink,
  Card,
  PageHeader,
  ProgressBar,
  StepList,
  TwoColumns,
} from "@/components";
import { RUN_STEPS, getRunStatus, toRunProgress } from "@/lib/api";
import { USE_MOCK_DATA } from "@/lib/api/mode";
import type { RunProgress } from "@/lib/api";
import { formatStepLine } from "@/lib/format";
import styles from "./RunProgressView.module.css";

/*
  The processing card and the side panel, from Figma node 387:231.

  The wiring on that frame is:

    View results   ON_CLICK NAVIGATE_TO 387:288  V5 / 04 Results
    Back           ON_CLICK NAVIGATE_TO 387:175  V5 / 02 Import game

  Figma draws this screen in one state only: half way through, with View
  results already lit up. It has to, because a drawing cannot wait. Here the
  button is only a link once the run is actually done, and until then it is
  present but unavailable, with the reason written next to it. That is the
  one real difference from the frame and it is deliberate.

  There is no Cancel on this frame, so there is none here, even though the
  backend has an endpoint for it and lib/api already wraps it. The screen
  follows the design, and the unused function is noted rather than guessed at.

  How often to ask: every half second while the run is going, and not at all
  once it has stopped. Nothing polls forever in the background.
*/

const POLL_MS = 500;

interface RunProgressViewProps {
  runId: string;
}

export function RunProgressView({ runId }: RunProgressViewProps) {
  const [progress, setProgress] = useState<RunProgress | null>(null);
  /*
    Three things can go wrong, and they are not the same thing, so they are
    not one flag.

      "failed"  the request could not be made or did not come back
      "gone"    the request worked and the answer was: no such run

    The second is not an error. It happens if a run is cleared while this
    screen is open. Telling somebody "the run could not be read" when the
    truth is "that run is finished with" would send them off looking for a
    fault that is not there.
  */
  const [failed, setFailed] = useState(false);
  const [gone, setGone] = useState(false);

  useEffect(() => {
    /*
      active guards against the component being taken off the page while a
      request is still in flight. Without it React is handed state for a
      screen that is no longer there.
    */
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function poll() {
      try {
        const status = await getRunStatus(runId);
        if (!active) return;

        if (status === null) {
          setGone(true);
          return;
        }

        const next = toRunProgress(status);
        setProgress(next);

        if (next.state === "running" || next.state === "waiting") {
          timer = setTimeout(poll, POLL_MS);
        }
      } catch {
        if (active) setFailed(true);
      }
    }

    poll();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [runId]);

  return (
    <>
      <PageHeader
        title="Preparing the review"
        subtitle="This takes a moment. Nothing is sent anywhere."
      />

      <TwoColumns
        asideLabel="What happens next"
        aside={
          <StepList
            title="What happens next"
            steps={[...RUN_STEPS]}
            tone="progress"
            current={progress ? progress.stepIndex - 1 : 1}
          />
        }
      >
        <Card padding="md" radius="card" className={styles.card}>
          {gone ? (
            <>
              <h2 className={styles.heading}>This run is no longer here</h2>
              <p className={styles.note} role="status">
                The run was removed while this screen was open. Nothing is
                wrong. Start a new review when you are ready.
              </p>
              <div className={styles.actions}>
                <ButtonLink kind="primary" href="/import">
                  Import a game
                </ButtonLink>
                <ButtonLink kind="ghost" href="/saved-games">
                  Back to saved games
                </ButtonLink>
              </div>
            </>
          ) : failed ? (
            <>
              <h2 className={styles.heading}>The run could not be read</h2>
              <p className={styles.note} role="alert">
                Asking for the state of this run failed. Go back and start the
                review again.
              </p>
              <div className={styles.actions}>
                <ButtonLink kind="ghost" href="/import">
                  Back
                </ButtonLink>
              </div>
            </>
          ) : progress === null ? (
            <>
              <h2 className={styles.heading}>Reading the run</h2>
              <p className={styles.note}>One moment.</p>
            </>
          ) : (
            <>
              <h2 className={styles.heading}>{headingFor(progress)}</h2>

              {/*
                The same progress the bar shows, in words. A screen reader
                reads this out each time it changes, and it is what carries
                the meaning for anybody who cannot make out the bar.
              */}
              <p className={styles.step} role="status">
                {formatStepLine(
                  progress.stepIndex,
                  progress.stepCount,
                  progress.activity,
                )}
              </p>

              <ProgressBar
                fraction={progress.fraction}
                label="How far the review has got"
              />

              {progress.problem ? (
                <p className={styles.problem} role="alert">
                  {progress.problem}
                </p>
              ) : null}

              {/*
                Figma writes this line on the frame, and while the app runs on
                mock data it is simply true. It is tied to the flag rather
                than typed in, so step 12 takes it away by flipping one
                boolean instead of by somebody remembering to delete it.
              */}
              {USE_MOCK_DATA ? (
                <p className={styles.note}>
                  Simulated for the wireframe. No files are read and no
                  simulation runs.
                </p>
              ) : null}

              <div className={styles.actions}>
                {progress.canViewResults ? (
                  <ButtonLink kind="primary" href={`/runs/${runId}/results`}>
                    View results
                  </ButtonLink>
                ) : (
                  <Button kind="primary" aria-disabled>
                    View results
                  </Button>
                )}

                <ButtonLink kind="ghost" href="/import">
                  Back
                </ButtonLink>

                {progress.canViewResults ? null : (
                  <p className={styles.hint}>
                    Ready when the review has finished.
                  </p>
                )}
              </div>
            </>
          )}
        </Card>
      </TwoColumns>
    </>
  );
}

/*
  Figma only names this card for the state it draws. Leaving it on
  "Preparing results" after the run has finished would be a small lie told on
  every screenshot, so the heading follows the run.
*/
function headingFor(progress: RunProgress): string {
  if (progress.canViewResults) return "Results are ready";
  if (progress.problem) return "The review stopped";
  return "Preparing results";
}
