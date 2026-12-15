import { ResultCard, SessionChart } from "@/components";
import type { ChartGame } from "@/components";
import { USE_MOCK_DATA } from "@/lib/api/mode";
import { formatMinutes } from "@/lib/format";
import styles from "./views.module.css";

/*
  The overview view, from Figma node 455:258.

  One card holding the session time chart. The chart itself is a base
  component, because it is the one piece of this screen that could sensibly
  appear somewhere else later, and because it has enough going on inside it
  to be worth reading on its own.
*/

interface OverviewViewProps {
  games: ChartGame[];
  targetMin: number | null;
}

export function OverviewView({ games, targetMin }: OverviewViewProps) {
  return (
    <ResultCard
      title="How long a session takes"
      note={`target line at ${formatMinutes(targetMin)}`}
      headingLevel={2}
    >
      <SessionChart games={games} targetMin={targetMin} />

      <p className={styles.note}>
        Each bar is the typical session time for one game, read against the
        target line. Hover or click a bar for its values.
        {USE_MOCK_DATA ? " All values are placeholders." : ""}
      </p>
    </ResultCard>
  );
}
