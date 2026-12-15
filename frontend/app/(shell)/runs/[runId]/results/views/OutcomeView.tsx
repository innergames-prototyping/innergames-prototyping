import { ResultCard } from "@/components";
import { outcomeSlotApplies } from "@/lib/api";
import type { Outcome, RoleWinShare, SeatWinShare } from "@/lib/api";
import {
  NOT_APPLICABLE,
  formatCount,
  formatFairLine,
  formatShare,
} from "@/lib/format";
import styles from "./views.module.css";

/*
  The outcome view, from Figma node 482:348.

  Two cards. The first is how the game ends; the second is whether there are
  enough physical pieces to last a session.

  THE RULE THAT MATTERS HERE is the one Figma writes on the frame itself: a
  slot that does not apply to this game says so in words instead of showing
  a number. A cooperative game has no winning score and no tied games; a
  competitive one has no team result. Printing a zero in those boxes would
  read as a measurement, and it would be a measurement of nothing. Which
  slots apply is decided in lib/api/select.ts from the backend's own mode
  field, not guessed from whether a number happens to be missing.

  The seat and role lines name the one furthest from its fair share, because
  that is the one a designer would want to look at. When nothing has been
  measured there is no such seat, and the line stays a placeholder rather
  than picking the first one and presenting it as interesting.

  The second card has no backend field behind any of its numbers. There is
  no component supply model in the API yet, so the whole card is
  placeholders and lib/api/README.md says so.
*/

interface OutcomeViewProps {
  outcome: Outcome | null;
  topSeat: SeatWinShare | null;
  topRole: RoleWinShare | null;
}

export function OutcomeView({ outcome, topSeat, topRole }: OutcomeViewProps) {
  const mode = outcome?.mode ?? "";

  const slots = [
    {
      key: "team_finished" as const,
      label: "Team finished",
      value: formatShare(outcome?.team_success_share.share ?? null),
      source: "cooperative games only",
    },
    {
      key: "tied_games" as const,
      label: "Tied games",
      value: formatShare(outcome?.tie_share ?? null),
      source: "competitive games only",
    },
    {
      key: "winning_score" as const,
      label: "Winning score",
      value: formatCount(outcome?.winning_score_median ?? null),
      source: "competitive games only",
    },
  ];

  return (
    <div className={styles.panel}>
      <ResultCard title="How the game ends" headingLevel={2}>
        <div className={styles.outcomeSlots}>
          {slots.map((slot) => {
            const applies = outcomeSlotApplies(mode, slot.key);
            return (
              <div className={styles.outcomeSlot} key={slot.key}>
                <p className={styles.outcomeLabel}>{slot.label}</p>
                {applies ? (
                  <p className={styles.outcomeValue}>{slot.value}</p>
                ) : (
                  <p className={styles.outcomeMissing}>{NOT_APPLICABLE}</p>
                )}
                <p className={styles.outcomeSource}>{slot.source}</p>
              </div>
            );
          })}
        </div>

        <p className={styles.fairRow}>
          <span className={styles.marker} aria-hidden="true" />
          {formatFairLine(
            "Seat",
            topSeat === null ? null : String(topSeat.seat),
            topSeat?.share ?? null,
            topSeat?.fair ?? null,
          )}
        </p>

        <p className={styles.fairRow}>
          <span className={styles.marker} aria-hidden="true" />
          {formatFairLine(
            "Role",
            topRole?.role ?? null,
            topRole?.share ?? null,
            topRole?.fair ?? null,
          )}
        </p>

        <p className={styles.note}>
          Slots that do not apply to this game show
          {` "${NOT_APPLICABLE}" `}
          instead of a number.
        </p>
      </ResultCard>

      <ResultCard
        title="Do the physical pieces last the session"
        tone="accent"
        headingLevel={2}
      >
        <p className={styles.accentBody}>
          {formatCount(null)} of {formatCount(null)} piece types are enough for
          every session. {formatCount(null)} types run short in{" "}
          {formatShare(null)} of sessions. Needs confirming with the group.
        </p>
      </ResultCard>
    </div>
  );
}
