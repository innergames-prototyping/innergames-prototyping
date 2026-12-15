import { Callout, ResultCard } from "@/components";
import { formatCount, formatMinutes, formatOutOf } from "@/lib/format";
import styles from "./views.module.css";

/*
  The assumptions view, from Figma node 455:325.

  This is the most important view on the screen and the easiest to skip. The
  headline number is only worth as much as the things listed here, and the
  biggest of them is the last one: if no measured timings were supplied, then
  every duration in the model is somebody's guess and the playtime figures
  move with those guesses. The yellow box says so in as many words.

  It is a list, so it is a <ul>. The orange dot is drawn by CSS, so it is
  never read out as a stray bullet character.
*/

interface AssumptionsViewProps {
  playerCount: number;
  targetMin: number | null;
  tolerancePct: number | null;
  timingsWereMeasured: boolean;
  sessionsSimulated: number | null;
  openQuestions: number;
  totalQuestions: number | null;
}

export function AssumptionsView({
  playerCount,
  targetMin,
  tolerancePct,
  timingsWereMeasured,
  sessionsSimulated,
  openQuestions,
  totalQuestions,
}: AssumptionsViewProps) {
  const lines = [
    `Players: ${playerCount}`,
    `Target per session: ${formatMinutes(targetMin)}`,
    /*
      The backend gives the tolerance as a percentage already, not as a
      share from 0 to 1, so it does not go through formatShare.
    */
    `Goal: within ${formatCount(tolerancePct)}%`,
    `Timing source: ${
      timingsWereMeasured ? "measured" : "assumed, not measured"
    }`,
    `Sessions simulated: ${formatCount(sessionsSimulated)}`,
    `Rules questions still open: ${formatOutOf(openQuestions, totalQuestions)}`,
  ];

  return (
    <div className={styles.panel}>
      <ResultCard title="What this estimate rests on" headingLevel={2}>
        <ul className={styles.bullets}>
          {lines.map((line) => (
            <li className={styles.bullet} key={line}>
              {line}
            </li>
          ))}
        </ul>
      </ResultCard>

      {timingsWereMeasured ? null : (
        <Callout title="Every duration is assumed" tone="warning" headingLevel={3}>
          No measured session timings have been supplied yet, so the playtime
          figures move with those assumptions. Needs confirming with the group.
        </Callout>
      )}
    </div>
  );
}
