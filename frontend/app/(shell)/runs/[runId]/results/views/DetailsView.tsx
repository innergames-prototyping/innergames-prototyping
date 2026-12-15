import { ResultCard } from "@/components";
import { formatClock, formatCount, formatOutOf, formatWhen } from "@/lib/format";
import styles from "./views.module.css";

/*
  The details view, from Figma node 455:359.

  Name and value, six times over, so it is a <dl>. That is the element for
  pairs where one side names the other, and it is read out as such.

  Two of the six have no backend field behind them yet and are marked below.
  They are left as placeholders rather than being quietly filled with
  something close enough, because a number on this screen is the whole point
  of the product and a wrong one is worse than a missing one.
*/

export interface DetailRow {
  label: string;
  value: string;
}

interface DetailsViewProps {
  sessionsSimulated: number | null;
  engineVersion: string;
  openQuestions: number;
  checksPassed: number | null;
  checksTotal: number | null;
  clock: string;
  lastRun: string | null;
}

export function DetailsView({
  sessionsSimulated,
  engineVersion,
  openQuestions,
  checksPassed,
  checksTotal,
  clock,
  lastRun,
}: DetailsViewProps) {
  const rows: DetailRow[] = [
    { label: "Sessions simulated", value: formatCount(sessionsSimulated) },
    { label: "Engine version", value: engineVersion || "XX" },
    { label: "Rules questions open", value: formatCount(openQuestions) },
    /* No field for this in the backend model yet. See lib/api/README.md. */
    { label: "Checks passed", value: formatOutOf(checksPassed, checksTotal) },
    { label: "Clock used", value: formatClock(clock) },
    { label: "Last run", value: formatWhen(lastRun) },
  ];

  return (
    <ResultCard title="Behind this result" headingLevel={2}>
      <dl className={styles.details}>
        {rows.map((row) => (
          <div className={styles.detailRow} key={row.label}>
            <dt className={styles.detailLabel}>{row.label}</dt>
            <dd className={styles.detailValue}>{row.value}</dd>
          </div>
        ))}
      </dl>
    </ResultCard>
  );
}
